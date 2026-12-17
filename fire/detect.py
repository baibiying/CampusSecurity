"""从一路画面里找火苗，分三步：

1. 找位置：又亮又偏红黄、而且一直在跳动的一块。只用颜色和前后两张的差别，很快。
2. 认一认：只把这一块剪出来问模型"是不是火"。
3. 合起来给出"有多像"（0 到 1），再交给 livestream/confidence.py 加减把握。

模型只在本机跑，画面不出这台电脑。数字都是初始值，换摄像头、换模型要重调。
"""
from collections import deque

import cv2
import numpy as np

WIDE = 480                  # 找位置时把画面缩到这么宽
KEEP = 8                    # 看最近几张的变化
HALF, SURE = .50, .72       # 模型给 0.50 分当成"说不准"，0.72 分以上当成"很像"
SMALL = .0004               # 比画面的万分之四还小的亮点不管


class Model:
    """Fire-Detection-Engine（ViT，Apache-2.0）。三类：火、正常、烟。"""

    def __init__(self, path):
        import onnxruntime as ort
        opts = ort.SessionOptions()
        opts.log_severity_level = 3
        opts.intra_op_num_threads = 4       # 留点力气给看图模型
        self.net = ort.InferenceSession(str(path), opts, providers=["CPUExecutionProvider"])

    def fire(self, img):
        x = cv2.resize(cv2.cvtColor(img, cv2.COLOR_BGR2RGB), (224, 224), interpolation=cv2.INTER_AREA)
        x = (x.astype(np.float32) / 127.5 - 1).transpose(2, 0, 1)[None]
        z = self.net.run(None, {"pixel_values": x})[0][0]
        e = np.exp(z - z.max())
        return float(e[0] / e.sum())


class Finder:
    def __init__(self, model):
        self.model, self.past = model, deque(maxlen=KEEP)

    def look(self, img):
        """看一张。返回 like 有多像；box 在哪（0 到 1000）；score 模型分数；move 跳动得多厉害。"""
        h, w = img.shape[:2]
        small = cv2.resize(img, (WIDE, round(h * WIDE / w)), interpolation=cv2.INTER_AREA)
        b, g, r = [c.astype(np.int16) for c in cv2.split(small)]
        # 火苗：红的最亮，黄次之，蓝最少；中间烧得最旺的地方会发白
        warm = (r > 180) & (r >= g) & (g >= b - 10) & (r - b > 50)
        white = (r > 235) & (g > 200)
        warm = cv2.dilate((warm | (white & (cv2.dilate(warm.astype(np.uint8), np.ones((9, 9))) > 0))).astype(np.uint8), np.ones((5, 5)))
        grey = cv2.GaussianBlur(cv2.cvtColor(small, cv2.COLOR_BGR2GRAY), (3, 3), 0)
        if self.past and self.past[-1].shape != grey.shape:     # 摄像头中途改了画面大小，重新开始比
            self.past.clear()
        self.past.append(grey)
        if len(self.past) < 3:
            return {"like": 0.0, "box": None, "score": None, "move": 0.0}
        stack = np.stack(self.past).astype(np.int16)
        flick = np.abs(np.diff(stack, axis=0)).mean(0)
        n, _, stats, _ = cv2.connectedComponentsWithStats(warm)
        best = None
        for i in range(1, n):
            x, y, bw, bh, area = stats[i]
            if area < SMALL * small.size / 3:
                continue
            move = float(np.percentile(flick[y:y + bh, x:x + bw], 80))
            if best is None or move * area ** .5 > best[0]:
                best = (move * area ** .5, x, y, bw, bh, move)
        if best is None or best[5] < 3:                 # 没有可疑的，或者一动不动（灯、衣服挂着、反光）
            return {"like": 0.0, "box": None, "score": None, "move": best[5] if best else 0.0}
        _, x, y, bw, bh, move = best
        k = w / WIDE
        side = max(bw, bh) * k * 1.5                    # 往外多剪一点，给模型看看周围
        cx, cy = (x + bw / 2) * k, (y + bh / 2) * k
        x0, y0, x1, y1 = int(max(0, cx - side / 2)), int(max(0, cy - side / 2)), int(min(w, cx + side / 2)), int(min(h, cy + side / 2))
        score = self.model.fire(img[y0:y1, x0:x1])
        like = min(1.0, max(0.0, .5 + (score - HALF) / (SURE - HALF) * .4))
        box = [round(x * k / w * 1000), round(y * k / h * 1000), round((x + bw) * k / w * 1000), round((y + bh) * k / h * 1000)]
        return {"like": round(like, 2), "box": box, "score": round(score, 2), "move": round(move, 1)}
