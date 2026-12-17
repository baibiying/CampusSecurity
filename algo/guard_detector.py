"""保安在岗 / 偷懒检测（固定机位值班室/门岗监控）。

对应前端 `guard`（安保异常）事件：`guard` 字段与前端一致，只有两种值 ——
- `absent` 不在岗：岗位区域（`post_roi`）内连续 `absent_sec` 秒没有人；
- `phone`  偷懒（玩手机 / 打瞌睡）：岗位内有人，
    * 持续低头且手举在胸前/脸前超过 `phone_sec` 秒 -> 玩手机；
    * 持续低头且身体几乎不动超过 `dozing_sec` 秒 -> 打瞌睡；
  两种都归到前端的 `phone`（前端 `guardLabel` 只认 不在岗 / 玩手机），具体原因写在 `behavior` / `data.reason`。

判定输出 0~1 置信度（随持续时间上升），再按 `confidence_thresholds` 分 轻/中/重；
事件 `type="guard"`，`data.guard` / result["guard"] 给出具体行为，供后端 /status 与前端地图预警使用。

用法（后端集成）：
    det = GuardDetector(cam_cfg, config)
    result, events = det.process(frame, frame_idx, timestamp)
    annotated = det.render(frame, result)
"""

from __future__ import annotations

import time
from typing import Callable

import cv2
import numpy as np

from .common import LEVEL_COLORS, Event, point_in_polygon, put_text, resolve_path
from .rules import DEFAULT_CONFIDENCE_THRESHOLDS, LEVEL_ORDER, level_from_confidence

# COCO 17 关键点
SKELETON = [
    (0, 1), (0, 2), (1, 3), (2, 4), (5, 6), (5, 7), (7, 9), (6, 8), (8, 10),
    (5, 11), (6, 12), (11, 12), (11, 13), (13, 15), (12, 14), (14, 16),
]
KP_NOSE = 0
KP_L_EYE, KP_R_EYE = 1, 2
KP_L_EAR, KP_R_EAR = 3, 4
KP_L_SHOULDER, KP_R_SHOULDER = 5, 6
KP_L_WRIST, KP_R_WRIST = 9, 10
KP_L_HIP, KP_R_HIP = 11, 12

GUARD_CN = {"normal": "在岗", "absent": "不在岗", "phone": "玩手机", "dozing": "打瞌睡"}
GUARD_FRONTEND = {"normal": "normal", "absent": "absent", "phone": "phone", "dozing": "phone"}
GUARD_PRIORITY = {"normal": 0, "absent": 1, "dozing": 2, "phone": 3}


def _polygon(roi) -> np.ndarray | None:
    """岗位区域：支持 4 点及以上多边形，或 [[x1,y1],[x2,y2]] 矩形。"""
    if not roi:
        return None
    pts = np.asarray(roi, dtype=np.float32)
    if pts.ndim == 2 and len(pts) == 2:
        (x1, y1), (x2, y2) = pts
        pts = np.array([[x1, y1], [x2, y1], [x2, y2], [x1, y2]], dtype=np.float32)
    return pts.reshape(-1, 2)


class GuardDetector:
    def __init__(self, cam_cfg: dict, config: dict, shared_models: dict | None = None,
                 threshold_provider: Callable[[str], dict | None] | None = None):
        self.cfg = cam_cfg
        self.id = cam_cfg["id"]
        self.name = cam_cfg.get("name", self.id)
        self.threshold_provider = threshold_provider
        models = shared_models if shared_models is not None else {}
        if "pose" not in models:
            from ultralytics import YOLO

            models["pose"] = YOLO(str(resolve_path(config["models"]["pose"])))
        self.pose_model = models["pose"]
        self._shared_models = models

        self.imgsz = int(cam_cfg.get("imgsz", 640))
        self.conf = float(cam_cfg.get("conf", 0.25))
        self.post_poly = _polygon(cam_cfg.get("post_roi"))
        self.absent_sec = float(cam_cfg.get("absent_sec", 10.0))
        self.phone_sec = float(cam_cfg.get("phone_sec", 6.0))
        self.dozing_sec = float(cam_cfg.get("dozing_sec", 12.0))
        self.cooldown_sec = float(cam_cfg.get("cooldown_sec", 5.0))
        self.reset_after_sec = float(cam_cfg.get("reset_after_sec", 2.0))
        self.head_down_ratio = float(cam_cfg.get("head_down_ratio", 0.05))
        self.hand_near_ratio = float(cam_cfg.get("hand_near_ratio", 0.35))
        self.motion_ratio = float(cam_cfg.get("motion_ratio", 0.02))

        base_conf = dict(DEFAULT_CONFIDENCE_THRESHOLDS)
        base_conf.update({k: float(v) for k, v in (config.get("confidence_thresholds") or {}).items()
                          if k in LEVEL_ORDER})
        base_conf.update({k: float(v) for k, v in (cam_cfg.get("confidence_thresholds") or {}).items()
                          if k in LEVEL_ORDER})
        self._base_thresholds = base_conf
        self.conf_thresholds = dict(base_conf)

        self._post_empty_since: float | None = None
        self._active_behavior = "normal"
        self._last_emit_ts = -1e9
        self._tracks: dict[int, dict] = {}

    # ------------------------------------------------------------------ 参数
    def _thresholds(self) -> dict:
        if self.threshold_provider is not None:
            try:
                ov = self.threshold_provider(self.id) or {}
            except Exception:  # noqa: BLE001
                ov = {}
            ct = {}
            if isinstance(ov.get("confidence_thresholds"), dict):
                ct.update(ov["confidence_thresholds"])
            for lv in LEVEL_ORDER:
                if lv in ov:
                    ct[lv] = ov[lv]
            if ct:
                out = dict(self._base_thresholds)
                out.update({k: float(v) for k, v in ct.items() if k in LEVEL_ORDER})
                return out
        return dict(self._base_thresholds)

    # ------------------------------------------------------------------ 推理
    def _infer(self, frame: np.ndarray) -> list[dict]:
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

    # ------------------------------------------------------------------ 姿态特征
    def _features(self, p: dict) -> dict:
        x1, y1, x2, y2 = p["box"]
        h = max(1.0, float(y2 - y1))
        w = max(1.0, float(x2 - x1))
        cx, cy = (x1 + x2) / 2.0, (y1 + y2) / 2.0
        kp = p.get("keypoints")

        def kpt(i: int):
            if kp is not None and i < len(kp):
                x, y = float(kp[i][0]), float(kp[i][1])
                if x > 0 and y > 0:
                    return (x, y)
            return None

        nose = kpt(KP_NOSE)
        sh = [q for q in (kpt(KP_L_SHOULDER), kpt(KP_R_SHOULDER)) if q is not None]
        hips = [q for q in (kpt(KP_L_HIP), kpt(KP_R_HIP)) if q is not None]
        wrists = [q for q in (kpt(KP_L_WRIST), kpt(KP_R_WRIST)) if q is not None]
        sh_y = sum(q[1] for q in sh) / len(sh) if sh else y1 + 0.3 * h
        sh_x = sum(q[0] for q in sh) / len(sh) if sh else cx
        # 低头：以双耳/双眼连线为头部水平基准，鼻尖落到基准线下方超过 head_down_ratio*身高。
        # 用耳朵/眼睛而不是肩线，是因为人侧身或单手抬起时两肩高低差很大，肩线会抖。
        ears = [q for q in (kpt(KP_L_EAR), kpt(KP_R_EAR)) if q is not None]
        eyes = [q for q in (kpt(KP_L_EYE), kpt(KP_R_EYE)) if q is not None]
        head_ref = ears or eyes
        if nose is not None and head_ref:
            ref_y = sum(q[1] for q in head_ref) / len(head_ref)
            head_down = bool(nose[1] - ref_y > self.head_down_ratio * h)
        else:
            # 兜底：关键点缺失时退回肩线（鼻子落到肩线附近或下方）
            head_down = bool(nose is not None and nose[1] > sh_y - self.head_down_ratio * h)

        # 玩手机：至少一只手举到胸口/脸前（肩线以下不远、离身体中线近）且低头
        hand_near = False
        for wx, wy in wrists:
            near_body = abs(wx - sh_x) <= w * 0.6
            in_front = (sh_y - 0.1 * h) <= wy <= (sh_y + self.hand_near_ratio * h)
            if near_body and in_front:
                hand_near = True
                break
        phone_pose = bool(head_down and hand_near)

        return {
            "height": h, "width": w, "center": (cx, cy),
            "head_down": head_down, "hand_near": hand_near, "phone_pose": phone_pose,
        }

    def _in_post(self, p: dict) -> bool:
        if self.post_poly is None:
            return True
        x1, y1, x2, y2 = p["box"]
        # 用人体框下沿中点 / 中心任一落在岗位区域内都算在岗
        foot = ((x1 + x2) / 2.0, y2)
        center = ((x1 + x2) / 2.0, (y1 + y2) / 2.0)
        return bool(point_in_polygon(foot, self.post_poly) or point_in_polygon(center, self.post_poly))

    # ------------------------------------------------------------------ 主流程
    def process(self, frame: np.ndarray, frame_idx: int = 0, timestamp: float | None = None):
        ts = time.time() if timestamp is None else float(timestamp)
        conf_th = self._thresholds()
        self.conf_thresholds = conf_th
        persons = self._infer(frame)
        events: list[Event] = []
        tracks: list[dict] = []

        present = [p for p in persons if self._in_post(p)]
        if present:
            self._post_empty_since = None
        elif self._post_empty_since is None:
            self._post_empty_since = ts

        # 更新每人在岗/玩手机/打瞌睡状态
        seen_ids = set()
        best_behavior = "normal"
        best_elapsed = 0.0
        best_track: dict | None = None
        for p in present:
            tid = p["track_id"]
            seen_ids.add(tid)
            feat = self._features(p)
            st = self._tracks.setdefault(tid, {
                "phone_since": None, "dozing_since": None, "normal_since": ts,
                "last_center": feat["center"], "last_move_ts": ts, "last_seen": ts,
                "emit_ts": {},
            })
            st["last_seen"] = ts
            # 身体几乎不动：中心位移小于身高 * motion_ratio 视为静止
            dx = feat["center"][0] - st["last_center"][0]
            dy = feat["center"][1] - st["last_center"][1]
            if (dx * dx + dy * dy) ** 0.5 > feat["height"] * self.motion_ratio:
                st["last_move_ts"] = ts
                st["last_center"] = feat["center"]
            still_for = ts - st["last_move_ts"]

            if feat["phone_pose"]:
                if st["phone_since"] is None:
                    st["phone_since"] = ts
                st["dozing_since"] = None
            elif feat["head_down"]:
                if st["dozing_since"] is None:
                    st["dozing_since"] = ts
                st["phone_since"] = None
            else:
                st["phone_since"] = None
                st["dozing_since"] = None

            behavior = "normal"
            elapsed = 0.0
            if st["phone_since"] is not None and ts - st["phone_since"] >= self.phone_sec:
                behavior, elapsed = "phone", ts - st["phone_since"]
            elif (st["dozing_since"] is not None and ts - st["dozing_since"] >= self.dozing_sec
                  and still_for >= self.dozing_sec):
                behavior, elapsed = "dozing", ts - st["dozing_since"]
            kp = p.get("keypoints")
            kp_list = [[float(x), float(y)] for x, y in kp] if kp is not None else None
            tracks.append({
                "track_id": tid,
                "box": [float(v) for v in p["box"]],
                "conf": float(p["conf"]),
                "keypoints": kp_list,
                "behavior": behavior,
                "head_down": feat["head_down"],
                "hand_near": feat["hand_near"],
                "elapsed": round(elapsed, 1),
            })
            if GUARD_PRIORITY[behavior] > GUARD_PRIORITY[best_behavior] or (
                behavior == best_behavior and behavior != "normal" and elapsed > best_elapsed
            ):
                best_behavior, best_elapsed, best_track = behavior, elapsed, tracks[-1]

        # 清理长时间未出现的 track
        for tid in list(self._tracks):
            if tid not in seen_ids and ts - self._tracks[tid]["last_seen"] > max(self.reset_after_sec, 5.0):
                self._tracks.pop(tid, None)

        # 不在岗：岗位区域连续无人达到 absent_sec
        behavior = best_behavior
        elapsed = best_elapsed
        confidence = 0.0
        if self._post_empty_since is not None:
            empty_for = ts - self._post_empty_since
            if empty_for >= self.absent_sec:
                behavior, elapsed = "absent", empty_for
                confidence = self._confidence(empty_for, self.absent_sec)
        if behavior in ("phone", "dozing"):
            target = self.phone_sec if behavior == "phone" else self.dozing_sec
            confidence = self._confidence(elapsed, target)
        elif behavior == "absent":
            confidence = self._confidence(elapsed, self.absent_sec)
        # 岗位有人时，不在岗计时清空（已在上面处理），避免抖动
        level = level_from_confidence(confidence, conf_th) if confidence > 0 else "none"

        # 事件：进入新行为立即报；同一行为持续按冷却时间重复报
        prev = self._active_behavior
        if behavior != "normal" and (behavior != prev or ts - self._last_emit_ts >= self.cooldown_sec):
            msg = {
                "absent": f"岗位区域连续 {elapsed:.0f} 秒无人，疑似不在岗",
                "phone": f"值班人员持续低头看手机/手举胸前 {elapsed:.0f} 秒",
                "dozing": f"值班人员持续低头且身体几乎不动 {elapsed:.0f} 秒，疑似打瞌睡",
            }[behavior]
            events.append(Event(
                camera_id=self.id,
                camera_name=self.name,
                type="guard",
                level=level,
                message=msg,
                timestamp=ts,
                frame_idx=frame_idx,
                score=round(confidence, 3),
                data={
                    "guard": GUARD_FRONTEND.get(behavior, behavior),
                    "reason": behavior,
                    "duration_sec": round(elapsed, 1),
                    "confidence": round(confidence, 3),
                    "present": len(present),
                    "tracks": [{"track_id": t["track_id"], "behavior": t["behavior"],
                                "head_down": t["head_down"], "hand_near": t["hand_near"]}
                               for t in tracks],
                },
            ))
            self._last_emit_ts = ts
        self._active_behavior = behavior

        result = {
            "type": "guard",
            "camera_id": self.id,
            "guard": GUARD_FRONTEND.get(behavior) if behavior != "normal" else None,
            "behavior": behavior,
            "guard_label": GUARD_CN.get(behavior, behavior),
            "confidence": round(confidence, 3),
            "level": level,
            "raw_level": level,
            "raw_confidence": round(confidence, 3),
            "thresholds": conf_th,
            "count": len(present),
            "people": len(present),
            "present": len(present),
            "duration_sec": round(elapsed, 1),
            "dwell": 1,
            "post_roi": self.post_poly.astype(int).tolist() if self.post_poly is not None else None,
            "tracks": tracks,
        }
        return result, events

    @staticmethod
    def _confidence(elapsed: float, target: float) -> float:
        """置信度随持续时间上升：刚到门槛时约 0.40，持续约 2 倍门槛以上接近 0.9。"""
        t = max(0.0, target)
        over = max(0.0, elapsed - t)
        ratio = over / max(t, 1.0)
        val = 0.40 + 0.50 * min(1.0, ratio)
        return round(min(0.95, max(0.20, val)), 3)

    # ------------------------------------------------------------------ 渲染
    def render(self, frame: np.ndarray, result: dict) -> np.ndarray:
        """在监控画面上叠加岗位区域、人体框/骨架与行为标签 + 顶部信息条。"""
        canvas = frame.copy()
        h, w = canvas.shape[:2]
        level = result.get("level", "none")
        behavior = result.get("behavior", "normal")
        color = LEVEL_COLORS.get(level, LEVEL_COLORS["none"])

        if self.post_poly is not None:
            cv2.polylines(canvas, [self.post_poly.astype(np.int32)], True, (0, 215, 255), 2, cv2.LINE_AA)
            canvas = put_text(canvas, "岗位区域", (int(self.post_poly[0][0]) + 4, int(self.post_poly[0][1]) + 4),
                              (0, 215, 255), 18)

        labels = {t["track_id"]: t["behavior"] for t in result.get("tracks", [])}
        for t in result.get("tracks", []):
            x1, y1, x2, y2 = [int(v) for v in t["box"]]
            tcolor = LEVEL_COLORS.get("medium", (0, 140, 255)) if t["behavior"] != "normal" else LEVEL_COLORS["none"]
            cv2.rectangle(canvas, (x1, y1), (x2, y2), tcolor, 2 if t["behavior"] != "normal" else 1)
            kp = t.get("keypoints")
            if kp is not None and len(kp) == 17:
                for a, b in SKELETON:
                    if kp[a][0] > 0 and kp[a][1] > 0 and kp[b][0] > 0 and kp[b][1] > 0:
                        cv2.line(canvas, (int(kp[a][0]), int(kp[a][1])),
                                 (int(kp[b][0]), int(kp[b][1])), (0, 255, 180), 2, cv2.LINE_AA)
                for x, y in kp:
                    if x > 0 and y > 0:
                        cv2.circle(canvas, (int(x), int(y)), 3, (255, 255, 255), -1)
            canvas = put_text(canvas, f"ID{t['track_id']} {GUARD_CN.get(t['behavior'], t['behavior'])}",
                              (x1, max(20, y1 - 6)), tcolor, 18)

        info = (f"{self.name}   行为: {GUARD_CN.get(behavior, behavior)}   "
                f"置信度: {result.get('confidence', 0):.2f}   持续: {result.get('duration_sec', 0):.0f}s   "
                f"在岗人数: {result.get('present', 0)}")
        canvas = put_text(canvas, info, (12, 10), color, 22)
        if behavior != "normal":
            shape = (w - 5, h - 5)
            cv2.rectangle(canvas, (4, 4), shape, color, 3)
        return canvas

    def render_overlay(self, frame: np.ndarray, result: dict) -> np.ndarray:
        return self.render(frame, result)
