"""网关一：一天 24 小时的画面，大多数时候什么都没发生，没变化的就停在这里，不往后送。

每秒只拿一张，缩小，和前面十来秒比：
  still  没变化                 → 停，后面两个模型都不跑
  moved  有东西在动             → 火情模型认一下；看图模型隔一阵看一眼
  light  亮了，但稳住了、整块在闪、整块在移 → 当成灯光
  wild   冒出亮光，形状一直乱变 → 可能是火，马上叫看图模型比一比前后

灯亮了就稳住，火苗的形状停不下来。所以冒出亮光时，回看刚过去 2 秒的 20 张小图，量形状变了多少。
这里只比画面，不认东西。数字都是初始值，用 7 段公开的纵火监控和造的灯光调的，换摄像头要重调。
"""
from collections import deque

import cv2
import numpy as np

KEEP, WIDE = 12, 640    # 留前面几张、留多宽，等会儿给看图模型看"刚才"
TINY = 320              # 比较时缩到多宽
MOVE, SHARE = 14, .004  # 差多少算变了；变了的地方占画面多少才算数
GLOW, BRIGHT, SPOT = 35, 170, .0015     # 比平时亮多少、本身多亮、占多大，算冒出亮光
HOLD = 60               # 可能是火时，"刚才"那张最多留几秒，免得和已经烧起来的画面比


def fit(img, wide):
    k = min(1, wide / img.shape[1])
    return cv2.resize(img, None, fx=k, fy=k, interpolation=cv2.INTER_AREA) if k < 1 else img


def light(img):
    """只看亮度。取三种颜色里最亮的，红灯才不会漏。"""
    return cv2.GaussianBlur(fit(img, TINY).max(2), (5, 5), 0).astype(np.int16)


def shape(usual, frames):
    """这 2 秒里新亮起来的地方，是稳是乱。返回 none / light / wild。"""
    masks = np.stack([(f - usual > GLOW) & (f > BRIGHT) for f in frames])
    area = masks.mean((1, 2))
    if area.max() < SPOT:
        return "none"
    lit = area > .3 * area.max()
    on = masks[lit]
    if len(on) < 2:
        return "light"
    ragged = np.mean(np.logical_xor(on[1:], on[:-1]).sum((1, 2)) / np.maximum(np.logical_or(on[1:], on[:-1]).sum((1, 2)), 1))
    core = on.mean(0) > .5
    shimmer = np.stack(frames)[lit][:, core].std(0).mean() if core.any() else 0
    a, b = np.argwhere(on[0]).mean(0), np.argwhere(on[-1]).mean(0)
    drift = np.linalg.norm(a - b) / max(1, on.sum((1, 2)).mean() ** .5)
    blink = 1 - lit.mean() > .2 and ragged < .08        # 整块一起亮、一起灭
    steady = ragged < .04 and shimmer < 5               # 亮了就不动
    sweep = drift > .9 and ragged < .25                 # 整块平移，比如手电、车灯
    return "light" if blink or steady or sweep else "wild"


class Gate:
    def __init__(self):
        self.past, self.last, self.since = deque(maxlen=KEEP), None, None
        self.seen = self.passed = 0

    def see(self, img, recent, t):
        """看一张。recent() 给出最近 2 秒的小图，只有冒出亮光时才去拿。"""
        self.seen += 1
        keep = fit(img, WIDE)
        now = light(keep)
        if self.past and self.past[-1][1].shape != now.shape:   # 画面大小变了，重新开始
            self.past.clear()
            self.last = self.since = None
        state = "still"
        if self.past:
            usual = np.median([p[1] for p in self.past], axis=0)
            if max((np.abs(now - usual) > MOVE).mean(), (np.abs(now - self.last) > MOVE).mean()) > SHARE:
                state = "moved"
            if ((now - usual > GLOW) & (now > BRIGHT)).mean() > SPOT:
                size = now.shape[::-1]
                frames = [light(cv2.resize(f, size, interpolation=cv2.INTER_AREA)) for f in recent()]
                kind = shape(usual, frames) if len(frames) > 3 else "none"
                state = {"none": "moved"}.get(kind, kind)
        self.last = now
        if state != "wild":
            self.since = None
        elif self.since is None:
            self.since = t
        if self.since is None or t - self.since > HOLD:
            self.past.append((keep, now))
        self.passed += state != "still"
        return state

    def before(self):
        """"刚才"那张：留着的里面最早的。"""
        return self.past[0][0] if self.past else None
