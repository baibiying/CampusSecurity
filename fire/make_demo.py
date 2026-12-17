"""造演示用的视频，放进 demo/（不进 Git）。第一次运行 server.py 时自动造。

火苗取自 public/footage/lobby-fire.gif 这段公开的起火监控，贴到画的走廊里，从小变大；干扰都是画的。
"""
import sys
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent
CLIP = ROOT.parent / "public" / "footage" / "lobby-fire.gif"
sys.path.insert(0, str(ROOT.parent / "livestream" / "test"))
W, H, FPS = 704, 576, 10


def room(dark=False):
    img = np.full((H, W, 3), (196, 202, 205), np.uint8)
    img[340:] = (140, 150, 155)
    cv2.rectangle(img, (80, 120), (230, 400), (120, 110, 100), -1)
    cv2.rectangle(img, (520, 90), (650, 230), (225, 228, 230), -1)
    return (img * .25).astype(np.uint8) if dark else img


def clip():
    cap, out = cv2.VideoCapture(str(CLIP)), []
    while (got := cap.read())[0]:
        out.append(got[1][95:215, 190:330])
    return out


def burn(img, flame, size):
    w = max(8, int(W * size)); f = cv2.resize(flame, (w, int(w * 6 / 7))).astype(np.float32); h = f.shape[0]
    yy, xx = np.mgrid[0:h, 0:w]
    f = np.clip((f - 60) * 1.3, 0, 255) * np.clip(1.6 - 1.6 * np.hypot((xx - w / 2) / (w / 2), (yy - h / 2) / (h / 2)), 0, 1)[..., None]
    x, y = 400 - w // 2, 500 - h
    part = img[y:y + h, x:x + w].astype(np.float32)
    img[y:y + h, x:x + w] = 255 - (255 - part) * (255 - f) / 255
    return img


def grow(t, flames):
    """前 6 秒没有火，之后 24 秒从占画面 3% 长到 32%。"""
    img = room()
    return img if t < 6 else burn(img, flames[int(t * 10) % len(flames)], .03 + min(1, (t - 6) / 24) * .29)


def day(t, _):
    from fake_camera import person
    img = room()
    for x in range(0, 200, 4):
        z = int(16 * np.sin(t * 8 - x * .05))
        cv2.rectangle(img, (290 + x, 100 + z), (294 + x, 220 + z), (30, 30, 215 - z), -1)
    person(img, int(60 + t * 70) % 640, 540, 330, (30, 110, 245), swing=.3 * np.sin(t * 6))
    return img


def lamp(t, _):
    """夜里：第 8 秒红灯亮起，第 18 秒开始一闪一闪，第 28 秒车灯扫过。灯照到哪，哪里就变红。"""
    img, yy, xx = room().astype(np.float32), *np.mgrid[0:H, 0:W]
    light = np.full((H, W, 3), .25, np.float32)
    if 8 <= t < 18 or 18 <= t < 28 and int(t * 2) % 2 == 0:
        far = ((xx - 360) ** 2 + (yy - 60) ** 2) / W ** 2
        light += (.12 / (far + .12))[..., None] * np.array([.08, .12, 1.0]) * 1.1
    if 28 <= t < 34:
        far = ((xx - (t - 28) / 6 * W) ** 2 + (yy - 430) ** 2) / W ** 2
        light += (.006 / (far + .006))[..., None] * np.array([.9, .97, 1.0]) * 2
    return np.clip(img * light, 0, 255).astype(np.uint8)


def build():
    (ROOT / "demo").mkdir(exist_ok=True)
    flames, rng = clip(), np.random.default_rng(2)
    for name, draw, seconds in (("grow", grow, 45), ("day", day, 20), ("lamp", lamp, 40)):
        path = ROOT / "demo" / f"{name}.mp4"
        if path.exists():
            continue
        out = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), FPS, (W, H))
        for k in range(seconds * FPS):
            img = draw(k / FPS, flames)
            grain = rng.integers(-4, 5, (H // 2, W // 2, 1), np.int16).repeat(2, 0).repeat(2, 1)
            out.write(np.clip(img.astype(np.int16) + grain, 0, 255).astype(np.uint8))
        out.release()


if __name__ == "__main__":
    build()
