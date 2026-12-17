"""Frame based fire risk estimation from hot-core brightness and spread.

This is a transparent heuristic for the available visible-light clips, not a
validated fire alarm model. Confidence is calibrated as a risk-like score.
"""
from __future__ import annotations

import time

import cv2
import numpy as np

from .common import Event, put_text
from .crowding import LEVEL_BRIEF, LEVEL_SHORT, resolve_params

FIRE_LEVEL_TEXT = {"none": "正常", "light": "轻度火情", "medium": "中度火情", "heavy": "重度火情"}


class FireDetector:
    def __init__(self, cam_cfg: dict, config: dict, threshold_provider=None):
        self.cfg, self.id = cam_cfg, cam_cfg["id"]
        self.threshold_provider = threshold_provider
        self.config = config
        self.prev_area = 0.0
        self.ema = 0.0
        self.frame_idx = 0

    def process(self, frame, frame_idx=None, timestamp=None):
        h, w = frame.shape[:2]
        # Saturated warm colors model flame hue; bright achromatic pixels inside
        # the warm region approximate the hottest, central part of a flame.
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
        b, g, r = [c.astype(np.int16) for c in cv2.split(frame)]
        warm = (((hsv[:, :, 0] <= 35) | (hsv[:, :, 0] >= 170)) &
                (hsv[:, :, 1] >= 75) & (hsv[:, :, 2] >= 150) &
                (r > g) & (g >= b - 15))
        warm_u8 = cv2.morphologyEx(warm.astype(np.uint8) * 255, cv2.MORPH_OPEN,
                                   np.ones((3, 3), np.uint8))
        warm_u8 = cv2.morphologyEx(warm_u8, cv2.MORPH_CLOSE,
                                   np.ones((9, 9), np.uint8))
        n, labels, stats, _ = cv2.connectedComponentsWithStats(warm_u8)
        min_area = max(24, int(h * w * 0.00008))
        candidates = []
        for i in range(1, n):
            x, y, bw, bh, area = (int(v) for v in stats[i])
            if area >= min_area:
                candidates.append((area, x, y, bw, bh, i))
        box = None
        confidence_raw = 0.0
        center_brightness = 0.0
        spread = 0.0
        if candidates:
            # Ignore large static warm background surfaces (sunset, wood, lamps)
            # by preferring the warm component with the brightest center.
            ranked = []
            for area0, x0, y0, bw0, bh0, label0 in candidates:
                roi0 = frame[y0:y0+bh0, x0:x0+bw0]
                gray0 = cv2.cvtColor(roi0, cv2.COLOR_BGR2GRAY)
                center0 = gray0[max(0,bh0//4):max(1,3*bh0//4), max(0,bw0//4):max(1,3*bw0//4)]
                brightness0 = float(np.mean(center0)) / 255.0 if center0.size else 0.0
                ranked.append((brightness0 * min(1.0, area0 / max(min_area * 4, h*w*.002)), area0, x0,y0,bw0,bh0,label0,brightness0))
            _, area, x, y, bw, bh, label, center_brightness = max(ranked)
            region = labels[y:y+bh, x:x+bw] == label
            spread = float(area) / float(h * w)
            growth = max(0.0, min(1.0, (spread - self.prev_area) * 500.0))
            self.prev_area = spread
            size_score = min(1.0, spread / 0.035)
            confidence_raw = min(1.0, 0.48 * center_brightness + 0.37 * size_score + 0.15 * growth)
            box = [x, y, x + bw, y + bh]
        else:
            self.prev_area = 0.0
        # Smooth temporal flicker without allowing a single frame to alert.
        self.ema = 0.62 * self.ema + 0.38 * confidence_raw
        conf = self.ema
        defaults = dict(self.config.get("confidence_thresholds") or {})
        overrides = (self.threshold_provider(self.id) or {}) if self.threshold_provider else {}
        _, thresholds = resolve_params(self.config.get("crowding_defaults"), defaults,
                                       {"confidence_thresholds": overrides.get("confidence_thresholds", {})})
        levels = [("heavy", thresholds["heavy"]), ("medium", thresholds["medium"]),
                  ("light", thresholds["light"])]
        level = next((lv for lv, th in levels if conf >= th), "none")
        ts = time.time() if timestamp is None else timestamp
        events = []
        if level != "none":
            events.append(Event(self.id, self.cfg.get("name", self.id), "fire", level,
                                "检测到疑似火源", ts, int(frame_idx or self.frame_idx), conf,
                                {"box": box, "center_brightness": round(center_brightness, 3),
                                 "spread_ratio": round(spread, 5)}))
        self.frame_idx += 1
        result = {"camera_id": self.id, "type": "fire", "level": level,
                  "raw_level": level, "level_text": FIRE_LEVEL_TEXT[level],
                  "level_brief": LEVEL_BRIEF[level], "level_short": LEVEL_SHORT[level],
                  "confidence": round(conf, 3), "raw_confidence": round(confidence_raw, 3),
                  "center_brightness": round(center_brightness, 3),
                  "spread_ratio": round(spread, 5), "box": box,
                  "thresholds": thresholds, "frames": 1}
        return result, events

    def render_overlay(self, frame, result):
        out = frame.copy()
        box = result.get("box")
        if box:
            x1,y1,x2,y2 = box
            color = (0, 0, 255) if result["level"] in ("medium", "heavy") else (0, 180, 255)
            cv2.rectangle(out, (x1,y1), (x2,y2), color, max(2, out.shape[1]//500))
            cv2.putText(out, f"FIRE {result['confidence']:.0%}", (x1, max(24,y1-8)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.7, color, 2, cv2.LINE_AA)
        return out

    def render(self, frame, result):
        return self.render_overlay(frame, result)
