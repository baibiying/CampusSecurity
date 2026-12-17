"""人员密集 / 踩踏风险检测（固定机位上方/斜上方监控，实时视频流）。

判定依据是「人与人之间的距离」而不是「画面内总人数」：
1. YOLO11n 行人检测 -> 落脚点落在 ROI 内才计数（固定点位固定区域）；
2. 落脚点换算到地面米制坐标（homography 标定，或按检测框宽≈肩宽估算）；
3. 两两距离 <= close_distance_m 记为“过近”：统计过近人数、过近占比、
   最大连片聚集（并查集）、峰值局部密度（人/m²）；
4. 得到 0~1 的踩踏风险置信度；置信度阈值从阈值源（后端缓存）实时读取，
   按 light / medium / heavy 返回 轻度/中度/重度人员密集；
5. dwell_frames 防抖 + 5s 冷却；输出“火柴人”脱敏渲染（黑底骨架，无真实画面）。

阈值来源：
- 默认取 camera_cfg 里的 crowding / confidence_thresholds；
- 若传入 threshold_provider（后端缓存），每帧 process 时读取最新覆盖值，
  前端滑块改完后端缓存后立即生效。
"""

from __future__ import annotations

import time
from typing import Callable

import cv2
import numpy as np

from .common import (LEVEL_CN, LEVEL_COLORS, Event, point_in_polygon, put_text,
                     resolve_path)
from .crowding import (LEVEL_BRIEF, LEVEL_SHORT, LEVEL_TEXT, compute_crowding, resolve_params)

# COCO 17 关键点骨架连线
SKELETON = [
    (0, 1), (0, 2), (1, 3), (2, 4), (5, 6), (5, 7), (7, 9), (6, 8), (8, 10),
    (5, 11), (6, 12), (11, 12), (11, 13), (13, 15), (12, 14), (14, 16),
]


class CrowdDetector:
    def __init__(self, cam_cfg: dict, config: dict, shared_models: dict | None = None,
                 threshold_provider: Callable[[str], dict | None] | None = None):
        self.cfg = cam_cfg
        self.id = cam_cfg["id"]
        self.name = cam_cfg.get("name", self.id)
        # 后端阈值缓存读取函数：threshold_provider(camera_id) -> overrides dict | None
        self.threshold_provider = threshold_provider
        models = shared_models or {}
        if "det" not in models:
            from ultralytics import YOLO

            models["det"] = YOLO(str(resolve_path(config["models"]["det"])))
        if "pose" not in models:
            from ultralytics import YOLO

            models["pose"] = YOLO(str(resolve_path(config["models"]["pose"])))
        self.det_model = models["det"]
        self.pose_model = models["pose"]

        self.imgsz = int(cam_cfg.get("imgsz", 1280))
        self.conf = float(cam_cfg.get("conf", 0.2))
        self.pose_conf = float(cam_cfg.get("pose_conf", 0.2))
        self.roi = np.asarray(cam_cfg["roi"], dtype=np.float32) if cam_cfg.get("roi") else None
        self.area_m2 = float(cam_cfg.get("area_m2", 100.0))
        self.dwell_frames = max(1, int(cam_cfg.get("dwell_frames", 1)))
        self.cooldown_sec = float(cam_cfg.get("cooldown_sec", 5.0))

        # 相机基础参数（crowding + confidence_thresholds）；每帧可被 threshold_provider 覆盖
        # 全局默认值（config 的 crowding_defaults / confidence_thresholds）< 单点位配置
        from .crowding import merge_crowding

        base_crowd = merge_crowding(config.get("crowding_defaults"), cam_cfg.get("crowding"))
        base_conf = dict(config.get("confidence_thresholds") or {})
        base_conf.update(cam_cfg.get("confidence_thresholds") or {})
        self._base_crowd = resolve_params(base_crowd, base_conf, None)
        self.crowding, self.conf_thresholds = self._base_crowd

        self._dwell = 0
        self._pending_level = "none"
        self._active_level = "none"
        self._last_emit_ts = -1e9

    # ------------------------------------------------------------------
    def _current_params(self) -> tuple[dict, dict]:
        """每帧读取最新阈值：后端缓存（前端滑块） > config 默认值。"""
        if self.threshold_provider is not None:
            try:
                overrides = self.threshold_provider(self.id)
            except Exception:  # noqa: BLE001 缓存异常时回退到默认值
                overrides = None
            if overrides:
                try:
                    return resolve_params(self._base_crowd[0], self._base_crowd[1], overrides)
                except ValueError:
                    pass
        return self._base_crowd

    def _detect_persons(self, frame: np.ndarray) -> list[dict]:
        r = self.det_model.predict(frame, verbose=False, conf=self.conf,
                                   classes=[0], imgsz=self.imgsz)[0]
        persons = []
        if r.boxes is None or len(r.boxes) == 0:
            return persons
        xyxy = r.boxes.xyxy.cpu().numpy()
        confs = r.boxes.conf.cpu().numpy()
        for (x1, y1, x2, y2), c in zip(xyxy, confs):
            foot = ((x1 + x2) / 2.0, y2)  # 落脚点
            if not point_in_polygon(foot, self.roi):
                continue
            persons.append({
                "box": [float(x1), float(y1), float(x2), float(y2)],
                "foot": [float(foot[0]), float(foot[1])],
                "head": [float((x1 + x2) / 2.0), float(y1)],
                "conf": float(c),
                "height": float(y2 - y1),
                "keypoints": None,
            })
        return persons

    def _pose_keypoints(self, frame: np.ndarray) -> list[np.ndarray]:
        r = self.pose_model.predict(frame, verbose=False, conf=self.pose_conf,
                                    classes=[0], imgsz=self.imgsz)[0]
        if r.keypoints is None or r.keypoints.xy is None or len(r.keypoints.xy) == 0:
            return []
        xy = r.keypoints.xy.cpu().numpy()
        return [np.asarray(k, dtype=np.float32) for k in xy]

    @staticmethod
    def _attach_keypoints(persons: list[dict], kps: list[np.ndarray]) -> None:
        """把姿态骨架按中心点就近匹配到检测框（同一人）。"""
        used = set()
        for p in persons:
            x1, y1, x2, y2 = p["box"]
            cx, cy = (x1 + x2) / 2.0, (y1 + y2) / 2.0
            best, best_d = None, 1e18
            for i, k in enumerate(kps):
                if i in used:
                    continue
                valid = k[k[:, 0] > 0]
                if len(valid) == 0:
                    continue
                kcx, kcy = float(valid[:, 0].mean()), float(valid[:, 1].mean())
                # 骨架中心一般落在检测框上半部
                d = abs(kcx - cx) + abs(kcy - (y1 + (y2 - y1) * 0.45))
                if d < best_d:
                    best, best_d = i, d
            if best is not None and best_d < max(x2 - x1, y2 - y1) * 0.9:
                p["keypoints"] = kps[best]
                used.add(best)

    # ------------------------------------------------------------------
    def process(self, frame: np.ndarray, frame_idx: int = 0, timestamp: float | None = None):
        crowd_cfg, conf_thresholds = self._current_params()
        self.crowding, self.conf_thresholds = crowd_cfg, conf_thresholds

        persons = self._detect_persons(frame)
        kps = self._pose_keypoints(frame)
        self._attach_keypoints(persons, kps)

        crowding = compute_crowding(persons, crowd_cfg, conf_thresholds)
        count = int(crowding["count"])
        level = str(crowding["level"])
        confidence = float(crowding["confidence"])
        density = count / self.area_m2 if self.area_m2 > 0 else 0.0  # 整幅平均密度（仅参考）

        # 持续时间防抖：同一等级需连续 dwell_frames 次才确认，等级变化时重新计数
        if level != "none" and level == self._pending_level:
            self._dwell += 1
        else:
            self._pending_level = level
            self._dwell = 1 if level != "none" else 0
        confirmed = level if self._dwell >= self.dwell_frames else "none"

        events: list[Event] = []
        # 等级变化立即上报；同一等级持续时按冷却时间重复上报
        now = time.time() if timestamp is None else float(timestamp)
        if confirmed != "none" and (confirmed != self._active_level or now - self._last_emit_ts >= self.cooldown_sec):
            lv_text = LEVEL_TEXT.get(confirmed, confirmed)
            ev = Event(
                camera_id=self.id,
                camera_name=self.name,
                type="crowd",
                level=confirmed,
                message=(f"检测到{lv_text}（踩踏风险置信度 {confidence:.2f}）："
                         f"过近距离（≤{crowding['params']['close_distance_m']:.1f}m）人数 "
                         f"{crowding['close_persons']}/{count} 人，最大连片 {crowding['max_cluster']} 人，"
                         f"峰值局部密度 {crowding['peak_local_density']:.1f} 人/m²"),
                timestamp=now,
                frame_idx=frame_idx,
                score=confidence,
                data={
                    "count": count,
                    "confidence": confidence,
                    "close_persons": crowding["close_persons"],
                    "close_pairs": crowding["close_pairs"],
                    "close_ratio": crowding["close_ratio"],
                    "max_cluster": crowding["max_cluster"],
                    "clusters": crowding["clusters"],
                    "peak_local_density": crowding["peak_local_density"],
                    "mean_local_density": crowding["mean_local_density"],
                    "median_nn_m": crowding["median_nn_m"],
                    "min_nn_m": crowding["min_nn_m"],
                    "scores": crowding["scores"],
                    "params": crowding["params"],
                    "density": round(density, 3),
                    "area_m2": self.area_m2,
                    "persons": [{"box": p["box"], "conf": p["conf"]} for p in persons],
                },
            )
            events.append(ev)
            self._last_emit_ts = now
        self._active_level = confirmed if confirmed != "none" else ("none" if level == "none" else self._active_level)

        result = {
            "type": "crowd",
            "camera_id": self.id,
            "count": count,
            "density": round(density, 3),
            "area_m2": self.area_m2,
            "confidence": confidence,
            "thresholds": conf_thresholds,
            "level": confirmed,
            "raw_level": level,
            "raw_confidence": confidence,
            "level_text": LEVEL_TEXT.get(confirmed, confirmed),
            "level_brief": LEVEL_BRIEF.get(confirmed, confirmed),
            "dwell": self._dwell,
            "close_persons": crowding["close_persons"],
            "close_pairs": crowding["close_pairs"],
            "nn_pairs": crowding.get("nn_pairs", []),
            "close_ratio": crowding["close_ratio"],
            "max_cluster": crowding["max_cluster"],
            "clusters": crowding["clusters"],
            "cluster_members": crowding.get("cluster_members", []),
            "peak_local_density": crowding["peak_local_density"],
            "mean_local_density": crowding["mean_local_density"],
            "peak_person_index": crowding.get("peak_person_index", -1),
            "spread_m": crowding.get("spread_m", 0.0),
            "median_nn_m": crowding["median_nn_m"],
            "min_nn_m": crowding["min_nn_m"],
            "scores": crowding["scores"],
            "params": crowding["params"],
            "persons": persons,
        }
        return result, events

    # ------------------------------------------------------------------
    def render(self, frame: np.ndarray, result: dict) -> np.ndarray:
        """渲染脱敏火柴人画面：黑底，只保留骨架与匿名轮廓，不输出原始监控画面。

        过近连线（红）、连片聚集（高亮）、峰值局部密度位置（十字）用于说明
        “是哪些人离得太近”导致了人员密集判定。
        """
        h, w = frame.shape[:2]
        canvas = np.zeros((h, w, 3), dtype=np.uint8)
        canvas[:] = (18, 18, 18)

        level = result.get("level", "none")
        rank_color = {"none": LEVEL_COLORS["none"], "light": LEVEL_COLORS["light"],
                      "medium": LEVEL_COLORS["medium"], "heavy": LEVEL_COLORS["heavy"]}
        # 用 raw_level 上色更直观（未确认的待确认状态也显示）
        color = rank_color.get(result.get("raw_level", level), LEVEL_COLORS["none"])

        # ROI 区域
        if self.roi is not None:
            cv2.polylines(canvas, [self.roi.astype(np.int32)], True, (70, 70, 70), 2)
            cv2.putText(canvas, "ROI", tuple(self.roi[0].astype(int) + 8),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.7, (120, 120, 120), 2)

        persons = result.get("persons", [])
        # 1) 过近关系连线
        for pair in result.get("close_pairs", []) or []:
            i, j = int(pair[0]), int(pair[1])
            if 0 <= i < len(persons) and 0 <= j < len(persons):
                a = persons[i].get("foot") or [(persons[i]["box"][0] + persons[i]["box"][2]) / 2, persons[i]["box"][3]]
                b = persons[j].get("foot") or [(persons[j]["box"][0] + persons[j]["box"][2]) / 2, persons[j]["box"][3]]
                cv2.line(canvas, (int(a[0]), int(a[1])), (int(b[0]), int(b[1])), (60, 60, 255), 1, cv2.LINE_AA)

        # 2) 火柴人
        for i, p in enumerate(persons, 1):
            x1, y1, x2, y2 = [int(v) for v in p["box"]]
            kp = p.get("keypoints")
            if kp is not None and len(kp) == 17:
                for j, (x, y) in enumerate(kp):
                    if x > 0 and y > 0:
                        cv2.circle(canvas, (int(x), int(y)), 4, (255, 255, 255), -1)
                        if j == 0:
                            cv2.circle(canvas, (int(x), int(y)), 10, (255, 255, 255), 2)
                for a, b in SKELETON:
                    if kp[a][0] > 0 and kp[b][0] > 0 and kp[a][1] > 0 and kp[b][1] > 0:
                        cv2.line(canvas, (int(kp[a][0]), int(kp[a][1])),
                                 (int(kp[b][0]), int(kp[b][1])), (200, 255, 200), 2, cv2.LINE_AA)
            else:
                cx = (x1 + x2) // 2
                bh = max(20, y2 - y1)
                r = max(4, int(bh * 0.12))
                cv2.circle(canvas, (cx, y1 + r), r, (230, 230, 230), 2)
                cv2.line(canvas, (cx, y1 + 2 * r), (cx, y2 - int(bh * 0.15)), (200, 255, 200), 3, cv2.LINE_AA)
                cv2.line(canvas, (cx, y1 + int(bh * 0.4)), (cx - int(bh * 0.15), y1 + int(bh * 0.65)),
                         (200, 255, 200), 2, cv2.LINE_AA)
                cv2.line(canvas, (cx, y1 + int(bh * 0.4)), (cx + int(bh * 0.15), y1 + int(bh * 0.65)),
                         (200, 255, 200), 2, cv2.LINE_AA)
                cv2.line(canvas, (cx, y2 - int(bh * 0.15)), (cx - int(bh * 0.1), y2),
                         (200, 255, 200), 2, cv2.LINE_AA)
                cv2.line(canvas, (cx, y2 - int(bh * 0.15)), (cx + int(bh * 0.1), y2),
                         (200, 255, 200), 2, cv2.LINE_AA)
            # 过近的人编号标红
            close_ids = set()
            for pair in result.get("close_pairs", []) or []:
                close_ids.add(int(pair[0]))
                close_ids.add(int(pair[1]))
            num_color = (60, 60, 255) if (i - 1) in close_ids else (0, 220, 255)
            cv2.putText(canvas, str(i), (x1, max(15, y1 - 4)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.55, num_color, 2)

        # 3) 峰值局部密度位置标记
        pk_idx = result.get("peak_person_index", -1)
        peak_d = float(result.get("peak_local_density", 0.0) or 0.0)
        if 0 <= pk_idx < len(persons) and peak_d > 0:
            p = persons[pk_idx]
            fx, fy = p.get("foot") or [(p["box"][0] + p["box"][2]) / 2, p["box"][3]]
            rad = float(result.get("params", {}).get("local_radius_m", 1.2))
            cv2.circle(canvas, (int(fx), int(fy)), 12, (0, 165, 255), 2)
            cv2.drawMarker(canvas, (int(fx), int(fy)), (0, 165, 255), cv2.MARKER_CROSS, 14, 2)

        # 4) 顶部信息条
        canvas = put_text(canvas, f"{self.name}  [脱敏火柴人视图]", (12, 10), (255, 255, 255), 22)
        lv_raw = result.get("raw_level", level)
        info = (f"人数: {result.get('count', 0)}   置信度: {result.get('confidence', 0):.2f}   "
                f"等级: {LEVEL_TEXT.get(lv_raw, lv_raw)}   过近人数: {result.get('close_persons', 0)} "
                f"(≤{result.get('params', {}).get('close_distance_m', 0):.1f}m)   最大连片: {result.get('max_cluster', 0)}   "
                f"峰值局部密度: {peak_d:.1f} 人/m²")
        canvas = put_text(canvas, info, (12, 42), color, 22)
        # 5) 置信度条
        conf = float(result.get("confidence", 0.0) or 0.0)
        bar_x, bar_y, bar_w, bar_h = 12, 78, min(w - 24, 520), 14
        cv2.rectangle(canvas, (bar_x, bar_y), (bar_x + bar_w, bar_y + bar_h), (80, 80, 80), 1)
        cv2.rectangle(canvas, (bar_x + 1, bar_y + 1),
                      (bar_x + 1 + int((bar_w - 2) * max(0.0, min(1.0, conf))), bar_y + bar_h - 1), color, -1)
        th = result.get("thresholds", {}) or {}
        for lv, tx in (("light", 0.35), ("medium", 0.55), ("heavy", 0.80)):
            val = float(th.get(lv, tx))
            x = bar_x + int(bar_w * max(0.0, min(1.0, val)))
            cv2.line(canvas, (x, bar_y - 3), (x, bar_y + bar_h + 3), (200, 200, 200), 1)
        if lv_raw != "none":
            cv2.rectangle(canvas, (4, 4), (w - 5, 100), color, 3)
        return canvas

    # ------------------------------------------------------------------
    def render_overlay(self, frame: np.ndarray, result: dict) -> np.ndarray:
        """在原始视频帧上实时标注（非脱敏视图，供本地视频演示/前端画面）：

        - 人身：检测框（过近的人红框，其余绿框）+ 姿态骨架（有 keypoints 时）
        - 人头：检测框顶部的人头圆标 + 编号
        - 人与人间距：每条连线标注米制距离；<= close_distance_m 的过近对用粗红线，
          其余用细青线（每个人连向最近邻，画面不糊）
        - 顶部面板：人数 / 置信度 / 等级(轻/中/重) / 过近人数 / 连片 / 局部密度 + 置信度条
        """
        h, w = frame.shape[:2]
        canvas = frame.copy()
        level = result.get("level", "none")
        lv_raw = result.get("raw_level", level)
        color = LEVEL_COLORS.get(lv_raw, LEVEL_COLORS["none"])

        # ROI
        if self.roi is not None:
            cv2.polylines(canvas, [self.roi.astype(np.int32)], True, (120, 120, 120), 1, cv2.LINE_AA)

        persons = result.get("persons", []) or []
        close_pairs = result.get("close_pairs", []) or []
        close_ids: set[int] = set()
        for pair in close_pairs:
            close_ids.add(int(pair[0]))
            close_ids.add(int(pair[1]))
        close_set = {(min(int(a), int(b)), max(int(a), int(b))) for a, b, _ in close_pairs}

        def _foot(p):
            return p.get("foot") or [(p["box"][0] + p["box"][2]) / 2.0, p["box"][3]]

        # 1) 人与人间距连线：先画非过近的最近邻线（细青线），再画过近线（粗红线）
        nn_pairs = result.get("nn_pairs", []) or []
        for a_i, b_i, d_m in nn_pairs:
            if (int(a_i), int(b_i)) in close_set:
                continue
            if 0 <= a_i < len(persons) and 0 <= b_i < len(persons):
                a, b = _foot(persons[a_i]), _foot(persons[b_i])
                pa, pb = (int(a[0]), int(a[1])), (int(b[0]), int(b[1]))
                cv2.line(canvas, pa, pb, (255, 200, 120), 1, cv2.LINE_AA)
                mx, my = (pa[0] + pb[0]) // 2, (pa[1] + pb[1]) // 2
                cv2.putText(canvas, f"{d_m:.1f}m", (mx, my), cv2.FONT_HERSHEY_SIMPLEX,
                            0.42, (255, 230, 160), 1, cv2.LINE_AA)
        for pair in close_pairs:
            i, j = int(pair[0]), int(pair[1])
            d_m = float(pair[2]) if len(pair) > 2 else 0.0
            if 0 <= i < len(persons) and 0 <= j < len(persons):
                a, b = _foot(persons[i]), _foot(persons[j])
                pa, pb = (int(a[0]), int(a[1])), (int(b[0]), int(b[1]))
                cv2.line(canvas, pa, pb, (40, 40, 255), 2, cv2.LINE_AA)
                mx, my = (pa[0] + pb[0]) // 2, (pa[1] + pb[1]) // 2
                cv2.putText(canvas, f"{d_m:.2f}m", (mx + 2, my - 2), cv2.FONT_HERSHEY_SIMPLEX,
                            0.48, (40, 40, 255), 2, cv2.LINE_AA)

        # 2) 人头 + 人身 + 骨架
        for i, p in enumerate(persons):
            x1, y1, x2, y2 = [int(v) for v in p["box"]]
            is_close = i in close_ids
            box_color = (40, 40, 255) if is_close else (60, 220, 60)
            cv2.rectangle(canvas, (x1, y1), (x2, y2), box_color, 2 if is_close else 1)
            # 人头：头顶中心画圆（用姿态关键点 0/1/2 若有效，否则用检测框顶部）
            head = p.get("head") or [(x1 + x2) / 2.0, float(y1)]
            bw, bh = max(8, x2 - x1), max(8, y2 - y1)
            hr = max(4, min(bw, bh) // 4)
            hx, hy = int(head[0]), int(head[1]) + hr
            kp = p.get("keypoints")
            if kp is not None and len(kp) == 17 and kp[0][0] > 0 and kp[0][1] > 0:
                hx, hy = int(kp[0][0]), int(kp[0][1])
            cv2.circle(canvas, (hx, hy), hr, (0, 220, 255), 2, cv2.LINE_AA)
            cv2.circle(canvas, (hx, hy), 2, (0, 220, 255), -1)
            # 骨架（火柴人叠加在真人身上）
            if kp is not None and len(kp) == 17:
                for a, b in SKELETON:
                    if kp[a][0] > 0 and kp[b][0] > 0 and kp[a][1] > 0 and kp[b][1] > 0:
                        cv2.line(canvas, (int(kp[a][0]), int(kp[a][1])),
                                 (int(kp[b][0]), int(kp[b][1])), (220, 255, 220), 1, cv2.LINE_AA)
                for x, y in kp:
                    if x > 0 and y > 0:
                        cv2.circle(canvas, (int(x), int(y)), 2, (220, 255, 220), -1)
            # 落脚点
            fx, fy = _foot(p)
            cv2.circle(canvas, (int(fx), int(fy)), 3, box_color, -1)
            # 编号
            label = f"#{i + 1}"
            cv2.putText(canvas, label, (x1, max(14, y1 - 4)), cv2.FONT_HERSHEY_SIMPLEX,
                        0.45, (40, 40, 255) if is_close else (60, 220, 60), 1, cv2.LINE_AA)

        # 3) 峰值局部密度标记
        pk_idx = result.get("peak_person_index", -1)
        peak_d = float(result.get("peak_local_density", 0.0) or 0.0)
        if 0 <= pk_idx < len(persons) and peak_d > 0:
            fx, fy = _foot(persons[pk_idx])
            cv2.drawMarker(canvas, (int(fx), int(fy)), (0, 165, 255), cv2.MARKER_CROSS, 16, 2)
            cv2.circle(canvas, (int(fx), int(fy)), 14, (0, 165, 255), 2, cv2.LINE_AA)

        # 4) 顶部半透明信息面板
        panel_h = 112
        overlay = canvas.copy()
        cv2.rectangle(overlay, (0, 0), (w, panel_h), (20, 20, 20), -1)
        cv2.addWeighted(overlay, 0.65, canvas, 0.35, 0, canvas)
        canvas = put_text(canvas, f"{self.name}  [实时人群距离监控]", (12, 8), (255, 255, 255), 20)
        lv_short = LEVEL_SHORT.get(lv_raw, lv_raw)
        info = (f"人数: {result.get('count', 0)}   置信度: {result.get('confidence', 0):.2f}   "
                f"等级: {LEVEL_BRIEF.get(lv_raw, lv_raw)}({lv_short})   过近: {result.get('close_persons', 0)} "
                f"(<= {result.get('params', {}).get('close_distance_m', 0):.1f}m)   连片: {result.get('max_cluster', 0)}   "
                f"局部密度: {peak_d:.1f} 人/m²")
        canvas = put_text(canvas, info, (12, 38), color, 20)
        conf = float(result.get("confidence", 0.0) or 0.0)
        bar_x, bar_y, bar_w, bar_h = 12, 78, min(w - 24, 520), 14
        cv2.rectangle(canvas, (bar_x, bar_y), (bar_x + bar_w, bar_y + bar_h), (100, 100, 100), 1)
        cv2.rectangle(canvas, (bar_x + 1, bar_y + 1),
                      (bar_x + 1 + int((bar_w - 2) * max(0.0, min(1.0, conf))), bar_y + bar_h - 1), color, -1)
        th = result.get("thresholds", {}) or {}
        for lv, tx in (("light", 0.35), ("medium", 0.55), ("heavy", 0.80)):
            val = float(th.get(lv, tx))
            x = bar_x + int(bar_w * max(0.0, min(1.0, val)))
            cv2.line(canvas, (x, bar_y - 3), (x, bar_y + bar_h + 3), (210, 210, 210), 1)
        if lv_raw != "none":
            cv2.rectangle(canvas, (3, 3), (w - 4, panel_h - 2), color, 4)
        return canvas
