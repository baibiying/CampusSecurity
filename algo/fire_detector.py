"""Visible-light fire detection from hot-core brightness / temperature and
centre-anchored spread movement.

A candidate is a saturated warm-coloured blob (flame hue) whose central core is
bright and "hot" (red channel).  A window of recent frames then checks that:

1. core brightness AND core temperature both reach their thresholds;
2. the blob's core flickers (temporal luminance change inside the core);
3. the flame area oscillates (spread grows/shrinks) while the centroid stays
   anchored around its median position.

Only when all of these hold together is the confidence high.  A static bright
lamp, a red hat or a bright object that merely translates fails the centre
anchor / flicker / area-oscillation gates.
"""
from __future__ import annotations

import math
import time
from collections import deque

import cv2
import numpy as np

from .common import Event
from .crowding import LEVEL_BRIEF, LEVEL_SHORT, resolve_params

FIRE_LEVEL_TEXT = {"none": "正常", "light": "轻度火情", "medium": "中度火情", "heavy": "重度火情"}

# Frames are analysed at this width (kept consistent for temporal features).
ANALYSIS_WIDTH = 960
# Temporal window (consecutive source frames).
WINDOW = 15
MIN_VALID_RATIO = 0.7


def _clamp(v: float) -> float:
    return max(0.0, min(1.0, float(v)))


def _ramp(v: float, lo: float, hi: float) -> float:
    if hi <= lo:
        return 1.0 if v >= hi else 0.0
    return _clamp((v - lo) / (hi - lo))


class FireDetector:
    def __init__(self, cam_cfg: dict, config: dict, threshold_provider=None):
        self.cfg, self.id = cam_cfg, cam_cfg["id"]
        self.threshold_provider = threshold_provider
        self.config = config
        self.window: deque[dict | None] = deque(maxlen=WINDOW)
        self.prev: dict | None = None
        self.ema = 0.0
        self.frame_idx = 0
        self.window_w = 0
        self.window_h = 0
        # Last box in original frame coordinates (for overlay / status).
        self.last_box: list[int] | None = None

    # ---- per-frame candidate extraction (analysis resolution) ----
    def _candidate(self, frame: np.ndarray) -> dict | None:
        h, w = frame.shape[:2]
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        h_ch, s_ch, v_ch = hsv[:, :, 0], hsv[:, :, 1], hsv[:, :, 2]
        b, g, r = cv2.split(frame)
        r16, g16, b16 = r.astype(np.int16), g.astype(np.int16), b.astype(np.int16)
        # Saturated warm flame colours (red / orange / yellow), rejecting pale
        # skin, white lamps and most reddish-brown backgrounds.
        warm = (((h_ch <= 30) | (h_ch >= 172)) & (s_ch >= 110) & (v_ch >= 140) &
                (r16 > g16 + 15) & (r16 > b16 + 35))
        warm_u8 = cv2.morphologyEx(warm.astype(np.uint8) * 255, cv2.MORPH_OPEN,
                                   np.ones((3, 3), np.uint8))
        warm_u8 = cv2.morphologyEx(warm_u8, cv2.MORPH_CLOSE,
                                   np.ones((9, 9), np.uint8))
        n, labels, stats, cents = cv2.connectedComponentsWithStats(warm_u8)
        min_area = max(24, int(h * w * 0.00008))
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        best: dict | None = None
        best_score = -1.0
        for i in range(1, n):
            x, y, bw, bh, area = (int(v) for v in stats[i])
            if area < min_area:
                continue
            cy0, cy1 = max(0, bh * 3 // 10), max(1, 7 * bh // 10)
            cx0, cx1 = max(0, bw * 3 // 10), max(1, 7 * bw // 10)
            core_gray = gray[y + cy0:y + cy1, x + cx0:x + cx1]
            if core_gray.size == 0:
                continue
            core_r = r16[y + cy0:y + cy1, x + cx0:x + cx1]
            core_g = g16[y + cy0:y + cy1, x + cx0:x + cx1]
            core_s = s_ch[y + cy0:y + cy1, x + cx0:x + cx1]
            mask = labels[y + cy0:y + cy1, x + cx0:x + cx1] == i
            # hot-core brightness & "temperature" (red channel) thresholds
            cb = float(core_gray.mean()) / 255.0
            temp = float(core_r[mask].mean()) / 255.0 if mask.any() else float(core_r.mean()) / 255.0
            rg = float(core_r.mean() - core_g.mean()) / 255.0
            sat = float(core_s.mean()) / 255.0
            patch = cv2.resize(core_gray, (16, 16), interpolation=cv2.INTER_AREA).astype(np.float32) / 255.0
            cx, cy = float(cents[i][0]), float(cents[i][1])
            score = 0.40 * cb + 0.35 * temp + 0.25 * min(1.0, area / max(min_area * 4, h * w * 0.002))
            if self.prev is not None:
                d = math.hypot(cx - self.prev["cx"], cy - self.prev["cy"]) / (
                    math.sqrt(max(self.prev["area"], 1)) + 1.0)
                if d < 2.5:
                    score += 0.35 * (1.0 - d / 2.5)
            if score > best_score:
                best_score = score
                best = {"x": x, "y": y, "bw": bw, "bh": bh, "area": area, "cx": cx, "cy": cy,
                        "cb": cb, "temp": temp, "rg": rg, "sat": sat, "patch": patch}
        return best

    # ---- temporal window scoring ----
    def _window_confidence(self) -> tuple[float, dict]:
        valid = [c for c in self.window if c is not None]
        if len(valid) < max(1, int(round(self.window.maxlen * MIN_VALID_RATIO))):
            return 0.0, {}
        areas = np.array([c["area"] for c in valid], dtype=float)
        mean_area = float(areas.mean())
        area_cv = float(areas.std() / (mean_area + 1e-6))
        cxs = np.array([c["cx"] for c in valid])
        cys = np.array([c["cy"] for c in valid])
        scale = math.sqrt(mean_area) + 1e-6
        drift = float(np.hypot(cxs - np.median(cxs), cys - np.median(cys)).mean() / scale)
        if len(valid) > 1:
            flick = float(np.mean([np.abs(a["patch"] - b["patch"]).mean()
                                   for a, b in zip(valid[:-1], valid[1:])]))
        else:
            flick = 0.0
        cb = float(np.mean([c["cb"] for c in valid]))
        temp = float(np.mean([c["temp"] for c in valid]))
        rg = float(np.mean([c["rg"] for c in valid]))
        sat = float(np.mean([c["sat"] for c in valid]))
        s_bright = _ramp(cb, 0.47, 0.58) * _ramp(temp, 0.70, 0.82)
        s_flame = _ramp(rg, 0.11, 0.18)
        # 红色物体/暖色墙面饱和度通常低于 0.45，高饱和火焰色才计分
        s_sat = _ramp(sat, 0.40, 0.58)
        s_center = 1.0 - _ramp(drift, 0.08, 0.32)
        s_flick = _ramp(flick, 0.012, 0.024)
        s_osc = _ramp(area_cv, 0.015, 0.040)
        motion = math.sqrt(max(0.0, s_flick * s_osc)) * s_center
        conf = _clamp(s_bright * s_flame * s_sat * motion)
        # 紧贴画面边缘的暖色块多是窗框/衣物等杂物，降低权重
        if valid:
            c = valid[-1]
            if c["y"] + c["bh"] >= self.window_h - 2 or c["x"] <= 2 or c["x"] + c["bw"] >= self.window_w - 2 or c["y"] <= 2:
                conf *= 0.55
        spread_ratio = mean_area / float(self.window_w * self.window_h) if self.window_w and self.window_h else 0.0
        metrics = {"center_brightness": cb, "temperature": temp, "red_green": rg, "saturation": sat,
                   "flicker": flick, "area_oscillation": area_cv, "centroid_drift": drift,
                   "spread_ratio": spread_ratio,
                   "scores": (s_bright, s_flame, s_sat, s_center, s_flick, s_osc)}
        return conf, metrics

    def process(self, frame, frame_idx=None, timestamp=None):
        orig_h, orig_w = frame.shape[:2]
        # Analyse at working resolution to keep temporal features stable.
        if orig_w > ANALYSIS_WIDTH:
            scale = ANALYSIS_WIDTH / float(orig_w)
            small = cv2.resize(frame, (ANALYSIS_WIDTH, int(round(orig_h * scale))),
                               interpolation=cv2.INTER_AREA)
        else:
            small = frame
        self.window_w, self.window_h = small.shape[1], small.shape[0]
        cand = self._candidate(small)
        self.prev = cand
        self.window.append(cand)
        confidence_raw, metrics = self._window_confidence()
        # Light smoothing avoids a single-frame dropout resetting the alert.
        self.ema = 0.62 * self.ema + 0.38 * confidence_raw
        conf = self.ema
        box = None
        if cand is not None:
            sx = orig_w / float(small.shape[1])
            sy = orig_h / float(small.shape[0])
            x, y, bw, bh = cand["x"], cand["y"], cand["bw"], cand["bh"]
            box = [int(round(x * sx)), int(round(y * sy)),
                   int(round((x + bw) * sx)), int(round((y + bh) * sy))]
        elif self.last_box is not None:
            box = self.last_box
        self.last_box = box
        defaults = dict(self.config.get("confidence_thresholds") or {})
        defaults.update(self.cfg.get("confidence_thresholds") or {})
        overrides = (self.threshold_provider(self.id) or {}) if self.threshold_provider else {}
        _, thresholds = resolve_params(self.config.get("crowding_defaults"), defaults,
                                       {"confidence_thresholds": overrides.get("confidence_thresholds", {})})
        levels = [("heavy", thresholds["heavy"]), ("medium", thresholds["medium"]),
                  ("light", thresholds["light"])]
        level = next((lv for lv, th in levels if conf >= th), "none")
        ts = time.time() if timestamp is None else timestamp
        center_brightness = float(metrics.get("center_brightness", 0.0))
        temperature = float(metrics.get("temperature", 0.0))
        spread_ratio = float(metrics.get("spread_ratio", 0.0))
        flicker = float(metrics.get("flicker", 0.0))
        events = []
        if level != "none":
            events.append(Event(self.id, self.cfg.get("name", self.id), "fire", level,
                                "检测到疑似火源", ts, int(frame_idx or self.frame_idx), conf,
                                {"box": box, "center_brightness": round(center_brightness, 3),
                                 "temperature": round(temperature, 3),
                                 "flicker": round(flicker, 4),
                                 "spread_ratio": round(spread_ratio, 5)}))
        self.frame_idx += 1
        result = {"camera_id": self.id, "type": "fire", "level": level,
                  "raw_level": level, "level_text": FIRE_LEVEL_TEXT[level],
                  "level_brief": LEVEL_BRIEF[level], "level_short": LEVEL_SHORT[level],
                  "confidence": round(conf, 3), "raw_confidence": round(confidence_raw, 3),
                  "center_brightness": round(center_brightness, 3),
                  "temperature": round(temperature, 3),
                  "flicker": round(flicker, 4),
                  "area_oscillation": round(float(metrics.get("area_oscillation", 0.0)), 4),
                  "centroid_drift": round(float(metrics.get("centroid_drift", 0.0)), 4),
                  "spread_ratio": round(spread_ratio, 5), "box": box,
                  "thresholds": thresholds, "frames": 1}
        return result, events

    def render_overlay(self, frame, result):
        out = frame.copy()
        box = result.get("box")
        if box:
            x1, y1, x2, y2 = [int(v) for v in box]
            color = (0, 0, 255) if result["level"] in ("medium", "heavy") else (0, 180, 255)
            thickness = max(2, out.shape[1] // 500)
            cv2.rectangle(out, (x1, y1), (x2, y2), color, thickness)
            cv2.putText(out, f"FIRE {result['confidence']:.0%}", (x1, max(24, y1 - 8)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2, cv2.LINE_AA)
            detail = (f"brt {result.get('center_brightness', 0):.2f} "
                      f"tmp {result.get('temperature', 0):.2f} "
                      f"flk {result.get('flicker', 0):.3f}")
            cv2.putText(out, detail, (x1, min(out.shape[0] - 8, y2 + 24)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.55, color, 1, cv2.LINE_AA)
        return out

    def render(self, frame, result):
        return self.render_overlay(frame, result)
