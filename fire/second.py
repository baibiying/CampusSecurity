"""看图模型复核：MiniCPM-V 看整张画面，只回答有没有明火。用本机的 Ollama 跑，画面不出这台电脑。

它准但是慢，一张一两秒到几秒，所以只有一个人在排队问：先问火情模型觉得像火的，再轮流问平时的画面。
没装 Ollama 也能用，只是没有复核。
"""
import base64, json, threading, time, urllib.request

import cv2

URL = "http://127.0.0.1:11434/api/"     # 写死本机，不许改成外面的地址
NAME = "minicpm-v-4.6"
WIDE = 768                              # 再小，夜里的小火就认不出了
CALM, URGENT, STALE = 12, 3, 25         # 平时隔几秒问一次；像火时隔几秒；答案过几秒作废
ASK = '这是监控摄像头的一张画面。画面里有没有真的明火在烧？只有烟、灯光、夕阳、反光都不算。只回答"有"或"没有"。'


def call(path, body=None, wait=60):
    data = json.dumps(body).encode() if body else None
    with urllib.request.urlopen(urllib.request.Request(URL + path, data, {"Content-Type": "application/json"}), timeout=wait) as r:
        return json.load(r)


def fire(img):
    """有火 True，没有 False，答得不清楚 None。"""
    k = min(1, WIDE / max(img.shape[:2]))
    if k < 1:
        img = cv2.resize(img, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
    picture = base64.b64encode(cv2.imencode(".jpg", img)[1]).decode()
    text = call("chat", {"model": NAME, "stream": False, "think": False, "keep_alive": "10m", "options": {"temperature": 0, "num_predict": 8}, "messages": [{"role": "user", "content": ASK, "images": [picture]}]})["message"]["content"].strip()
    return False if text.startswith(("没", "无", "否")) else True if text.startswith(("有", "是")) else None


class Second:
    """每路一份：最近一次怎么说、连着几次说有。"""

    def __init__(self):
        self.img, self.said, self.at, self.asked, self.ms, self.row = None, None, 0.0, 0.0, None, 0
        self.urgent, self.turn = False, 0

    def show(self, img, urgent):
        self.img, self.urgent = img, urgent

    def heard(self, said, start, turn):
        if turn != self.turn:               # 问的时候人点了"误报"，这次不算
            return
        self.said, self.at, self.ms = said, time.time(), round((time.time() - start) * 1000)
        self.row = self.row + 1 if said else 0

    def clear(self):
        self.said, self.at, self.row, self.turn = None, 0.0, 0, self.turn + 1

    def now(self):
        return self.said if time.time() - self.at < STALE else None


def mix(like, score, said, row, on, sure):
    """把两个模型的话合成"有多像"。sure 是现在的把握；只够三级的，到 55 就不再加。"""
    little = .58 if sure < 55 else .5
    if not on:
        return like                         # 没装看图模型，照火情模型的来
    sees = score is not None and like > .5
    if sees:
        if said is None:
            return min(like, .8)            # 还没复核：最高二级
        return max(like, .9) if said else min(like, little)   # 都说有：能到一级；它说没有：最高三级
    if said:
        return .8 if row > 1 else little    # 只有它说有，比如夜里灰白的火：一次三级，连着两次二级
    return like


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
            due = [s for s in self.all if s.img is not None and t - s.asked > (URGENT if s.urgent else CALM)]
            if not due:
                time.sleep(.2)
                continue
            # 像火的先问；但等太久的也要轮到，免得一路在报警，别的都没人看
            s = min(due, key=lambda s: (not s.urgent and t - s.asked < CALM * 1.5, s.asked))
            img, s.img, s.asked, turn = s.img, None, t, s.turn
            try:
                s.heard(fire(img), t, turn)
            except (OSError, ValueError, KeyError):
                self.on = False             # 断了就当没有复核，过会儿再连
