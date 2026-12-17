"""网关二：看图模型 MiniCPM-V 看整张画面，只回答有没有明火。用本机的 Ollama 跑，画面不出这台电脑。

两种问法。平时只看现在这一张；网关一说"冒出亮光，形状乱变"时，给它刚才和现在两张，问是不是着火了。
第二种认得出发白的火、夜里的火，但也会把灯当成火，所以只在网关一排除了灯光以后才用。

它准但是慢，一次几秒，所以只有一个人在排队问：先问像火的，再轮流问平时的。画面没变化就不问。
没装 Ollama 也能用，只是没有复核。
"""
import base64, json, threading, time, urllib.request
from collections import deque

import cv2

URL = "http://127.0.0.1:11434/api/"     # 写死本机，不许改成外面的地址
NAME = "minicpm-v-4.6"
WIDE = 768                              # 再小，夜里的小火就认不出了
CALM, URGENT, WEARY, STALE = 12, 3, 6, 25    # 平时隔几秒问一次；像火时隔几秒；老说没有时隔几秒；答案过几秒作废
ASK = '这是监控摄像头的一张画面。画面里有没有真的明火在烧？只有烟、灯光、夕阳、反光都不算。只回答"有"或"没有"。'
TWO = '同一个监控摄像头的两张画面，第一张是刚才，第二张是现在。和刚才比，现在是不是有东西着火了？开灯、太阳照进来、人走动都不算。只回答"有"或"没有"。'
TIRED = 3                               # 连着几次说没有，就问得慢一点


def call(path, body=None, wait=60):
    data = json.dumps(body).encode() if body else None
    with urllib.request.urlopen(urllib.request.Request(URL + path, data, {"Content-Type": "application/json"}), timeout=wait) as r:
        return json.load(r)


def ask(text, *images):
    """有 True，没有 False，答得不清楚 None。"""
    pictures = []
    for img in images:
        k = min(1, WIDE / max(img.shape[:2]))
        if k < 1:
            img = cv2.resize(img, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
        pictures.append(base64.b64encode(cv2.imencode(".jpg", img)[1]).decode())
    said = call("chat", {"model": NAME, "stream": False, "think": False, "keep_alive": "10m", "options": {"temperature": 0, "num_predict": 8}, "messages": [{"role": "user", "content": text, "images": pictures}]})["message"]["content"].strip()
    return False if said.startswith(("没", "无", "否", "不")) else True if said.startswith(("有", "是")) else None


def fire(now, before=None):
    """before 是刚才那张，没有就只看现在。两种问法有一种说有，就算有。"""
    if before is not None:
        h, w = before.shape[:2]
        if ask(TWO, before, cv2.resize(now, (w, h), interpolation=cv2.INTER_AREA)):
            return True
    return ask(ASK, now)


class Second:
    """每路一份：最近三次怎么说。"""

    def __init__(self):
        self.img, self.before = None, None
        self.answers = deque(maxlen=3)      # (什么时候, 有没有)
        self.said, self.at, self.asked, self.ms, self.no, self.times = None, 0.0, 0.0, None, 0, 0
        self.urgent, self.turn = False, 0

    def show(self, img, before=None, urgent=False):
        if urgent and not self.urgent:
            self.no = 0                     # 刚有动静，重新开始快问
        self.img, self.before, self.urgent = img, before, urgent

    def skip(self):
        """画面没变化，不用问。"""
        self.img, self.urgent, self.no = None, False, 0

    def every(self):
        return CALM if not self.urgent else URGENT if self.no < TIRED else WEARY

    def heard(self, said, start, turn, end=None):
        if turn != self.turn:               # 问的时候人点了"误报"，这次不算
            return
        self.at = end or time.time()
        self.said, self.ms, self.times = said, round((self.at - start) * 1000), self.times + 1
        self.answers.append((self.at, said))
        self.no = 0 if said else self.no + 1

    def clear(self):
        self.answers.clear()
        self.said, self.at, self.no, self.turn = None, 0.0, 0, self.turn + 1

    def now(self, t=None):
        return self.said if (t or time.time()) - self.at < STALE else None


    def yes(self, t=None):
        """最近三次里有几次说有。它会来回变，所以不看单独一次。"""
        return sum(bool(said) for at, said in self.answers if (t or time.time()) - at < STALE)


def mix(like, score, said, yes, on, sure, wild=False):
    """把几边的话合成"有多像"。said 是最近一次，yes 是最近三次里几次说有，sure 是现在的把握，wild 是亮光在乱变。"""
    if not on:
        return like                         # 没装看图模型，照火情模型的来
    once = .7 if sure < 50 else .5          # 只够三级的，到 50 左右就不再加
    if score is not None and like > .5:
        if said or yes > 1:
            return max(like, .9)            # 都说有：能到一级
        if said is None:
            return min(like, .8)            # 还没复核：最高二级
        return once if wild else min(like, .58 if sure < 55 else .5)    # 它说没有：最高三级
    return .8 if yes > 1 else once if yes else like     # 只有它说有：三次里两次，二级；一次，三级


class Line:
    """一个人排队问。"""

    def __init__(self, seconds):
        self.all, self.on = seconds, False
        threading.Thread(target=self.work, daemon=True).start()

    def ready(self):
        try:
            return any(m["name"].split(":")[0] == NAME for m in call("tags", wait=3)["models"])
        except (OSError, ValueError, KeyError):
            return False

    def work(self):
        while True:
            if not self.on:
                self.on = self.ready()
                if not self.on:
                    time.sleep(10)
                    continue
            t = time.time()
            due = [s for s in self.all if s.img is not None and t - s.asked > s.every()]
            if not due:
                time.sleep(.2)
                continue
            # 像火的先问；但等太久的也要轮到，免得一路在报警，别的都没人看
            s = min(due, key=lambda s: (not s.urgent and t - s.asked < CALM * 1.5, s.asked))
            img, before, s.img, s.asked, turn = s.img, s.before, None, t, s.turn
            if img is None:                 # 刚好画面停了
                continue
            try:
                s.heard(fire(img, before), t, turn)
            except (OSError, ValueError, KeyError):
                self.on = False             # 断了就当没有复核，过会儿再连
