"""把每一张单独认出来的骨架，整理成连续的人：去掉残缺的，接上同一个人，补一小会儿看不清的关节。

关节编号和 pose.swift 一致：0 鼻 1 颈 2 胯中 3/4 肩 5/6 肘 7/8 腕 9/10 胯 11/12 膝 13/14 踝
"""
from math import hypot
from statistics import median

BONES = [(1, 0), (1, 3), (1, 4), (3, 5), (5, 7), (4, 6), (6, 8), (1, 2), (2, 9), (2, 10), (9, 11), (11, 13), (10, 12), (12, 14)]
# 每根骨头最长是躯干（颈到胯）的几倍。超过就是把两个人连在一起了
LIMIT = {(1, 2): 1.45, (1, 0): .9, (1, 3): .7, (1, 4): .7, (3, 5): .95, (4, 6): .95, (5, 7): .95, (6, 8): .95, (2, 9): .5, (2, 10): .5, (9, 11): 1.15, (10, 12): 1.15, (11, 13): 1.15, (12, 14): 1.15}
BORN, GONE, HOLD = 3, .6, .4   # 连续看到几次才算有这个人；几秒没看到算走了；看不清的关节沿用几秒


def dist(a, b, ratio):
    return hypot((a[0] - b[0]) * ratio, a[1] - b[1])


# 各处的长度换算成躯干长，大约的倍数。侧身时肩会变窄，所以不能只信一处
GUESS = [(1, 2, 1), (3, 4, 1.4), (0, 1, 2.1), (3, 5, 1.8), (4, 6, 1.8), (5, 7, 2), (6, 8, 2), (9, 11, 1.3), (10, 12, 1.3), (11, 13, 1.3), (12, 14, 1.3)]


def torso(p, ratio):
    """这个人的躯干有多长。几处各估一个，取中间那个，一两处认错也不影响。"""
    sizes = [dist(p[a], p[b], ratio) * k for a, b, k in GUESS if p[a] and p[b]]
    return median(sizes) if sizes else None


def clean(p, ratio):
    """剪掉长得不合理的骨头；剩下的不像一个人就不要。"""
    p, size = list(p), torso(p, ratio)
    if not size or not p[1]:
        return None
    for (a, b), limit in LIMIT.items():
        if p[a] and p[b] and dist(p[a], p[b], ratio) > size * limit:
            p[b] = None
    # 上半身至少要有头、颈、肩里的三个，否则多半是别人露出来的腿
    if sum(p[i] is not None for i in (0, 1, 3, 4)) < 3 or sum(j is not None for j in p) < 5:
        return None
    return p


def same(a, b, ratio):
    """两副骨架是不是认重了：头和肩几乎叠在一起。"""
    d = [dist(a[i], b[i], ratio) for i in (0, 1, 3, 4) if a[i] and b[i]]
    size = min(torso(a, ratio) or 1, torso(b, ratio) or 1)
    return len(d) >= 2 and sum(d) / len(d) < size * .3


class Tracker:
    def __init__(self):
        self.people, self.next = [], 1

    def update(self, raw, ratio, now, scores=None):
        found, sure = [], []
        for p, s in sorted(zip(raw, scores or [1] * len(raw)), key=lambda x: -sum(j is not None for j in x[0])):
            p = clean(p, ratio)
            if p and not any(same(p, q, ratio) for q in found):
                found.append(p); sure.append(s)
        # 离得最近的先配成同一个人
        pairs = []
        for t in self.people:
            for i, p in enumerate(found):
                d = [dist(t["raw"][k], p[k], ratio) for k in (0, 1, 2, 3, 4) if t["raw"][k] and p[k]]
                if d and (far := sum(d) / len(d)) < 1.0 * (torso(p, ratio) or 100):
                    pairs.append((far, id(t), t, i))
        used_t, used_p = set(), set()
        for far, key, t, i in sorted(pairs, key=lambda x: x[:2]):
            if key in used_t or i in used_p:
                continue
            used_t.add(key); used_p.add(i)
            self.follow(t, found[i], now, ratio)
            t["score"] += (sure[i] - t["score"]) * .3
        for i, p in enumerate(found):
            if i not in used_p:
                self.people.append({"id": self.next, "raw": p, "size": torso(p, ratio), "score": sure[i], "at": [now] * 15, "seen": now, "hits": 1}); self.next += 1
        self.people = [t for t in self.people if now - t["seen"] < (GONE if t["hits"] >= BORN else .15)]
        return [{"id": t["id"], "size": round(t["size"]), "score": round(t["score"] * 100), "joints": [[round(v) for v in j] if j else None for j in t["raw"]]} for t in self.people if t["hits"] >= BORN]

    def follow(self, t, p, now, ratio):
        t["size"] += (torso(p, ratio) - t["size"]) * .15   # 人的大小不会突然变，慢慢跟
        size = t["size"]
        for k in range(15):
            old, new = t["raw"][k], p[k]
            if new:
                # 抖一点就多平滑，动得快就跟紧
                a = min(1, .35 + dist(old, new, ratio) / size * 2) if old else 1
                t["raw"][k] = [old[0] + (new[0] - old[0]) * a, old[1] + (new[1] - old[1]) * a] if old else list(new)
                t["at"][k] = now
            elif old and now - t["at"][k] > HOLD:
                t["raw"][k] = None
        t["seen"], t["hits"] = now, t["hits"] + 1
