"""公共工具：配置加载、事件结构、中文绘制、几何计算。"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import cv2
import numpy as np
import yaml

ALGO_DIR = Path(__file__).resolve().parent

# 分级配色（BGR）
LEVEL_COLORS = {
    "none": (0, 200, 0),
    "light": (0, 215, 255),
    "medium": (0, 140, 255),
    "heavy": (0, 0, 255),
}
LEVEL_CN = {"none": "正常", "light": "轻", "medium": "中", "heavy": "重"}

_FONT_CACHE: dict[int, Any] = {}
_FONT_PATH = None


def _find_font() -> str | None:
    global _FONT_PATH
    if _FONT_PATH is not None:
        return _FONT_PATH or None
    candidates = [
        "C:/Windows/Fonts/msyh.ttc",
        "C:/Windows/Fonts/simhei.ttf",
        "C:/Windows/Fonts/simsun.ttc",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    ]
    for c in candidates:
        if Path(c).exists():
            _FONT_PATH = c
            return c
    _FONT_PATH = ""
    return None


def _font(size: int):
    if size not in _FONT_CACHE:
        from PIL import ImageFont

        path = _find_font()
        try:
            _FONT_CACHE[size] = ImageFont.truetype(path, size) if path else ImageFont.load_default()
        except Exception:
            _FONT_CACHE[size] = ImageFont.load_default()
    return _FONT_CACHE[size]


def put_text(img: np.ndarray, text: str, org: tuple[int, int], color=(255, 255, 255), size: int = 20) -> np.ndarray:
    """在 BGR 图上写中文文字（用 PIL，找不到中文字体时退回 cv2 英文）。"""
    try:
        from PIL import Image, ImageDraw

        pil = Image.fromarray(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))
        draw = ImageDraw.Draw(pil)
        rgb = (int(color[2]), int(color[1]), int(color[0]))
        draw.text(org, text, font=_font(size), fill=rgb, stroke_width=2, stroke_fill=(0, 0, 0))
        return cv2.cvtColor(np.array(pil), cv2.COLOR_RGB2BGR)
    except Exception:
        cv2.putText(img, text.encode("ascii", "replace").decode(), org, cv2.FONT_HERSHEY_SIMPLEX,
                    size / 30.0, color, 2, cv2.LINE_AA)
        return img


def load_config(path: str | Path | None = None) -> dict:
    p = Path(path) if path else ALGO_DIR / "config.yaml"
    with open(p, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def resolve_path(p: str | Path) -> Path:
    p = Path(p)
    return p if p.is_absolute() else (ALGO_DIR / p)


@dataclass
class Event:
    """算法事件（后续后端直接消费/推 WebSocket）。"""

    camera_id: str
    camera_name: str
    type: str            # crowd / climb / fire
    level: str           # light / medium / heavy
    message: str
    timestamp: float = 0.0
    frame_idx: int = 0
    score: float = 0.0
    data: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return asdict(self)


# ----------------------------- 几何 -----------------------------

def point_in_polygon(pt: tuple[float, float], poly: np.ndarray | list | None) -> bool:
    if poly is None or len(poly) == 0:
        return True
    p = np.asarray(poly, dtype=np.float32).reshape(-1, 1, 2)
    return cv2.pointPolygonTest(p, (float(pt[0]), float(pt[1])), False) >= 0


def polygon_area(poly: np.ndarray | list) -> float:
    pts = np.asarray(poly, dtype=np.float32).reshape(-1, 2)
    if len(pts) < 3:
        return 0.0
    x, y = pts[:, 0], pts[:, 1]
    return float(abs(np.dot(x, np.roll(y, 1)) - np.dot(y, np.roll(x, 1))) / 2.0)


class WallGeometry:
    """墙顶线几何。约定：线的“上方”（y 更小的一侧）为墙外/翻越后区域，标注为正值。"""

    def __init__(self, line: list):
        a = np.asarray(line[0], dtype=np.float32)
        b = np.asarray(line[1], dtype=np.float32)
        self.a, self.b = a, b
        d = b - a
        self.length = float(np.linalg.norm(d)) or 1.0
        self.tangent = d / self.length
        # 法向量，指向“上方”（屏幕 y 更小方向）
        n = np.array([-self.tangent[1], self.tangent[0]], dtype=np.float32)
        if n[1] > 0:
            n = -n
        self.normal = n

    def signed_height(self, pt: tuple[float, float] | np.ndarray) -> float:
        """点到墙顶线的有符号像素距离：墙外一侧(上)为正，监控侧(下)为负。"""
        p = np.asarray(pt[:2], dtype=np.float32)
        return float(np.dot(p - self.a, self.normal))

    def inside_segment_x(self, pt, margin: float | None = None) -> bool:
        """点是否落在墙段范围内（沿墙方向投影在 [0, len] 之间，可外扩 margin）。"""
        if margin is None:
            margin = self.length * 0.15
        p = np.asarray(pt[:2], dtype=np.float32)
        t = float(np.dot(p - self.a, self.tangent))
        return -margin <= t <= self.length + margin


def dist(a, b) -> float:
    return float(math.hypot(a[0] - b[0], a[1] - b[1]))


def safe_mean(points: list[np.ndarray]) -> np.ndarray | None:
    if not points:
        return None
    return np.mean(np.stack(points, axis=0), axis=0)
