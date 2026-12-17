"""翻墙 / 翻越围栏检测（第三视角监控）。

能力：
1. 姿态估计 + 多目标跟踪（YOLO11n-pose + ByteTrack），拿到每个 track 的检测框和 17 个关键点
2. 墙顶线几何：`wall_line` 把画面分成“监控侧(下)”和“墙外(上)”，所有距离按人体身高归一化，自适应远近
3. 状态机：normal -> approach(靠近/徘徊, 轻) -> climb(疑似翻越, 中) -> vaulted(已翻过墙顶线, 重)，
   带停留时间、连续帧确认、离开重置、重复报警冷却
4. 事件可直接交给后端做分级通知（保安 / 校领导 / 120，见 rules.py）

用法（后端集成）：
    det = ClimbDetector(cam_cfg, config)
    result, events = det.process(frame, frame_idx, timestamp)
    annotated = det.render(frame, result)
"""

from __future__ import annotations

from collections import deque

import cv2
import numpy as np

from .common import (LEVEL_CN, LEVEL_COLORS, Event, WallGeometry, put_text,
                     resolve_path)

# COCO 17 关键点骨架连线（与 crowd_detector 保持一致）
SKELETON = [
    (0, 1), (0, 2), (1, 3), (2, 4), (5, 6), (5, 7), (7, 9), (6, 8), (8, 10),
    (5, 11), (6, 12), (11, 12), (11, 13), (13, 15), (12, 14), (14, 16),
]
KP_L_WRIST, KP_R_WRIST = 9, 10
KP_L_HIP, KP_R_HIP = 11, 12
KP_L_ANKLE, KP_R_ANKLE = 15, 16

STATE_LEVEL = {
    "normal": "none",
    "approach": "light",   # 靠近围墙 / 徘徊
    "climb": "medium",     # 疑似正在翻越
    "vaulted": "heavy",    # 已翻过墙顶线
}
STATE_CN = {
    "normal": "正常",
    "approach": "靠近围墙",
    "climb": "疑似翻越",
    "vaulted": "翻越围墙",
}
LEVEL_RANK = {"none": 0, "light": 1, "medium": 2, "heavy": 3}


class ClimbDetector:
    def __init__(self, cam_cfg: dict, config: dict, shared_models: dict | None = None):
        self.cfg = cam_cfg
        self.id = cam_cfg["id"]
        self.name = cam_cfg.get("name", self.id)

        models = shared_models if shared_models is not None else {}
        if "pose" not in models:
            from ultralytics import YOLO

            models["pose"] = YOLO(str(resolve_path(config["models"]["pose"])))
        self.pose_model = models["pose"]
        # 允许外部把已加载的 YOLO 模型字典传回，避免每个相机重复加载
        self._shared_models = models

        self.imgsz = int(cam_cfg.get("imgsz", 640))
        self.conf = float(cam_cfg.get("conf", 0.25))
        self.wall = WallGeometry(cam_cfg["wall_line"])
        self.near_band = float(cam_cfg.get("near_band", 1.5))
        self.loiter_sec = float(cam_cfg.get("loiter_sec", 0.8))
        self.hands_over_ratio = float(cam_cfg.get("hands_over_ratio", 0.05))
        self.confirm_frames = max(1, int(cam_cfg.get("confirm_frames", 2)))
        self.reset_after_sec = float(cam_cfg.get("reset_after_sec", 1.5))
        self.velocity_window = max(2, int(cam_cfg.get("velocity_window", 8)))
        self.cooldown_sec = float(cam_cfg.get("cooldown_sec", 3.0))
        self.stride = max(1, int(cam_cfg.get("stride", 1)))

        # 每个 track 的状态机
        self._tracks: dict[int, dict] = {}

    # ------------------------------------------------------------------ 推理
    def _infer(self, frame: np.ndarray) -> list[dict]:
        """姿态估计 + 跟踪，返回 [{track_id, box, conf, keypoints}]。单元测试可替换此方法。"""
        r = self.pose_model.track(
            frame, persist=True, verbose=False, conf=self.conf,
            classes=[0], imgsz=self.imgsz,
        )[0]
        persons: list[dict] = []
        if r.boxes is None or len(r.boxes) == 0:
            return persons
        xyxy = r.boxes.xyxy.cpu().numpy()
        confs = r.boxes.conf.cpu().numpy()
        ids = r.boxes.id.cpu().numpy().astype(int) if r.boxes.id is not None else None
        kps = None
        if r.keypoints is not None and r.keypoints.xy is not None and len(r.keypoints.xy) > 0:
            kps = r.keypoints.xy.cpu().numpy()
        for i, ((x1, y1, x2, y2), c) in enumerate(zip(xyxy, confs)):
            tid = int(ids[i]) if ids is not None and i < len(ids) else -(i + 1)
            kp = np.asarray(kps[i], dtype=np.float32) if kps is not None and i < len(kps) else None
            persons.append({
                "track_id": tid,
                "box": [float(x1), float(y1), float(x2), float(y2)],
                "conf": float(c),
                "keypoints": kp,
            })
        return persons

    # ------------------------------------------------------------------ 特征
    def _features(self, p: dict) -> dict:
        x1, y1, x2, y2 = p["box"]
        h = max(1.0, float(y2 - y1))
        cx = (x1 + x2) / 2.0
        kp = p.get("keypoints")

        def kpt(i: int):
            if kp is not None and i < len(kp):
                x, y = float(kp[i][0]), float(kp[i][1])
                if x > 0 and y > 0:
                    return (x, y)
            return None

        # 人体中心：优先髋部中点，其次检测框中心
        hips = [q for q in (kpt(KP_L_HIP), kpt(KP_R_HIP)) if q is not None]
        if hips:
            body_pt = (sum(q[0] for q in hips) / len(hips), sum(q[1] for q in hips) / len(hips))
        else:
            body_pt = (cx, (y1 + y2) / 2.0)

        foot = (cx, y2)
        d_hip = self.wall.signed_height(body_pt)      # 正 = 墙外/墙顶上方，负 = 监控侧
        d_foot = self.wall.signed_height(foot)

        wrists = [q for q in (kpt(KP_L_WRIST), kpt(KP_R_WRIST)) if q is not None]
        wrist_heights = [self.wall.signed_height(q) for q in wrists
                         if self.wall.inside_segment_x(q)]
        hands_above = max(wrist_heights) if wrist_heights else -1e9
        hands_over = bool(wrist_heights) and hands_above > self.hands_over_ratio * h

        ankles = [q for q in (kpt(KP_L_ANKLE), kpt(KP_R_ANKLE)) if q is not None]
        ankle_heights = [self.wall.signed_height(q) for q in ankles]
        ankles_above = bool(ankle_heights) and max(ankle_heights) > 0.0

        in_seg = self.wall.inside_segment_x(body_pt)
        near = bool(in_seg and abs(d_hip) <= self.near_band * h)
        # 已翻过墙顶：髋部明显高于墙顶线（或双脚都已到墙顶以上）
        vaulted = bool(self.wall.inside_segment_x(foot) and
                       (d_hip > 0.10 * h or d_foot > 0.05 * h))
        return {
            "height": h,
            "body_pt": body_pt,
            "d_hip": d_hip,
            "d_foot": d_foot,
            "hands_over": hands_over,
            "hands_above": hands_above,
            "ankles_above": ankles_above,
            "near": near,
            "vaulted": vaulted,
            "in_segment": in_seg,
        }

    # ------------------------------------------------------------------ 状态机
    @staticmethod
    def _new_track(ts: float) -> dict:
        return {
            "state": "normal",
            "near_since": None,
            "hands_streak": 0,
            "vault_streak": 0,
            "last_active": ts,
            "last_seen": ts,
            "history": deque(maxlen=64),
            "emit_ts": {},
        }

    def _velocity(self, st: dict, ts: float, d_hip: float, h: float) -> float:
        """沿墙法线方向的速度（身高/秒），正 = 朝墙顶/墙外移动。"""
        hist: deque = st["history"]
        hist.append((ts, d_hip, h))
        if len(hist) > self.velocity_window:
            hist.popleft()
        if len(hist) < 2:
            return 0.0
        t0, d0, _ = hist[0]
        t1, d1, h1 = hist[-1]
        dt = t1 - t0
        if dt <= 1e-6:
            return 0.0
        return float((d1 - d0) / (dt * max(h1, 1.0)))

    def _update(self, p: dict, feat: dict, ts: float, frame_idx: int,
                emit) -> dict:
        tid = p["track_id"]
        st = self._tracks.setdefault(tid, self._new_track(ts))
        st["last_seen"] = ts
        h = feat["height"]

        # 接近时间 / 连续帧计数
        if feat["near"]:
            if st["near_since"] is None:
                st["near_since"] = ts
            st["last_active"] = ts
        else:
            st["near_since"] = None

        if feat["hands_over"] and feat["near"]:
            st["hands_streak"] += 1
            st["last_active"] = ts
        else:
            st["hands_streak"] = 0

        if feat["vaulted"]:
            st["vault_streak"] += 1
            st["last_active"] = ts
        else:
            st["vault_streak"] = 0

        prev_state = st["state"]
        # 离开墙线附近超过 reset_after_sec 后复位
        if not feat["near"] and not feat["vaulted"] and ts - st["last_active"] >= self.reset_after_sec:
            st["state"] = "normal"
            st["near_since"] = None
            st["hands_streak"] = 0
            st["vault_streak"] = 0

        if st["vault_streak"] >= self.confirm_frames:
            st["state"] = "vaulted"
        elif st["hands_streak"] >= self.confirm_frames:
            if st["state"] != "vaulted":
                st["state"] = "climb"
        elif (st["state"] in ("normal", "approach") and feat["near"]
              and st["near_since"] is not None
              and ts - st["near_since"] >= self.loiter_sec
              and feat["d_hip"] <= 0):
            st["state"] = "approach"

        velocity = self._velocity(st, ts, feat["d_hip"], h)
        state = st["state"]
        level = STATE_LEVEL[state]

        # 事件：进入新状态立即报；同状态持续则按冷却时间重复报
        if state != "normal":
            last_emit = st["emit_ts"].get(state, -1e9)
            if state != prev_state or ts - last_emit >= self.cooldown_sec:
                msg = {
                    "approach": f"人员靠近围墙（停留 {ts - (st['near_since'] or ts):.1f}s，"
                                f"靠近速度 {velocity:+.2f} 身高/s）",
                    "climb": f"疑似正在翻越围墙（手部越过墙顶线 {st['hands_streak']} 帧）",
                    "vaulted": "检测到人员翻越围墙（身体已越过墙顶线）",
                }[state]
                emit(Event(
                    camera_id=self.id,
                    camera_name=self.name,
                    type="climb",
                    level=level,
                    message=msg,
                    timestamp=ts,
                    frame_idx=frame_idx,
                    score=float(max(0.0, feat["d_hip"] / h)),
                    data={
                        "track_id": tid,
                        "state": state,
                        "d_hip_ratio": round(feat["d_hip"] / h, 3),
                        "d_foot_ratio": round(feat["d_foot"] / h, 3),
                        "hands_over": feat["hands_over"],
                        "hands_over_ratio": self.hands_over_ratio,
                        "near_band": self.near_band,
                        "velocity": round(velocity, 3),
                        "height_px": round(h, 1),
                        "box": [round(v, 1) for v in p["box"]],
                        "conf": round(p["conf"], 3),
                    },
                ))
                st["emit_ts"][state] = ts

        return {
            "track_id": tid,
            "state": state,
            "level": level,
            "d_hip_ratio": round(feat["d_hip"] / h, 3),
            "velocity": round(velocity, 3),
            "near": feat["near"],
            "hands_over": feat["hands_over"],
            "vaulted": feat["vaulted"],
            "box": p["box"],
            "conf": p["conf"],
            "keypoints": p.get("keypoints"),
            "body_pt": feat["body_pt"],
            "height": feat["height"],
        }

    def _prune_tracks(self, ts: float) -> None:
        stale = [tid for tid, st in self._tracks.items()
                 if ts - st["last_seen"] > max(self.reset_after_sec, 5.0)]
        for tid in stale:
            self._tracks.pop(tid, None)

    # ------------------------------------------------------------------ 主流程
    def process(self, frame: np.ndarray, frame_idx: int = 0, timestamp: float = 0.0):
        persons = self._infer(frame)
        events: list[Event] = []
        tracks: list[dict] = []
        ts = float(timestamp)

        for p in persons:
            feat = self._features(p)
            tracks.append(self._update(p, feat, ts, frame_idx, events.append))

        self._prune_tracks(ts)

        level = "none"
        for t in tracks:
            if LEVEL_RANK[t["level"]] > LEVEL_RANK[level]:
                level = t["level"]

        result = {
            "type": "climb",
            "camera_id": self.id,
            "wall_line": [list(map(float, self.wall.a)), list(map(float, self.wall.b))],
            "level": level,
            "person_count": len(tracks),
            "tracks": tracks,
            "states": {str(k): v["state"] for k, v in self._tracks.items()},
        }
        return result, events

    # ------------------------------------------------------------------ 渲染
    def render(self, frame: np.ndarray, result: dict) -> np.ndarray:
        """在监控画面上叠加墙顶线、骨架、跟踪 ID 与状态。"""
        canvas = frame.copy()
        h, w = canvas.shape[:2]
        level = result.get("level", "none")
        color = LEVEL_COLORS.get(level, LEVEL_COLORS["none"])

        # 墙顶线
        a = tuple(int(v) for v in self.wall.a)
        b = tuple(int(v) for v in self.wall.b)
        cv2.line(canvas, a, b, (0, 215, 255), 3, cv2.LINE_AA)
        canvas = put_text(canvas, "墙顶线(线上=墙外)", (max(4, a[0] + 6), max(18, a[1] - 10)),
                          (0, 215, 255), 18)

        for t in result.get("tracks", []):
            x1, y1, x2, y2 = [int(v) for v in t["box"]]
            tlevel = t["level"]
            tcolor = LEVEL_COLORS.get(tlevel, LEVEL_COLORS["none"])
            if tlevel != "none":
                cv2.rectangle(canvas, (x1, y1), (x2, y2), tcolor, 2)
            kp = t.get("keypoints")
            if kp is not None and len(kp) == 17:
                for x, y in kp:
                    if x > 0 and y > 0:
                        cv2.circle(canvas, (int(x), int(y)), 3, (255, 255, 255), -1)
                for i, j in SKELETON:
                    if kp[i][0] > 0 and kp[i][1] > 0 and kp[j][0] > 0 and kp[j][1] > 0:
                        cv2.line(canvas, (int(kp[i][0]), int(kp[i][1])),
                                 (int(kp[j][0]), int(kp[j][1])), (0, 255, 180), 2, cv2.LINE_AA)
            label = f"ID{t['track_id']} {STATE_CN.get(t['state'], t['state'])}"
            canvas = put_text(canvas, label, (x1, max(20, y1 - 6)), tcolor, 18)

        bar = f"{self.name}  人数: {result.get('person_count', 0)}  最高等级: {LEVEL_CN.get(level, level)}"
        canvas = put_text(canvas, bar, (12, 10), color, 22)
        if level != "none":
            cv2.rectangle(canvas, (4, 4), (w - 5, 40), color, 3)
        return canvas
