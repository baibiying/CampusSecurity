"""火情识别：每路每秒看 1 张，算出把握和级别，网页上能看到每一步。

运行：python3 fire/server.py    只给这台电脑自己看。要准备什么见 README。
两道网关：画面没变化就停在网关一；有变化才让火情模型认，可疑的再交给看图模型复核。两个都说有才到一级。
这里只显示"该通知谁"，不真的发消息。
"""
import argparse, base64, importlib.util, json, queue, sys, threading, time
from collections import deque
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LIVE = ROOT.parent / "livestream"
sys.path[:0] = [str(p) for p in (ROOT / "lib", LIVE / "lib", LIVE) if p.exists()]

import cv2
import numpy as np
from confidence import Confidence
from detect import Finder, Model
from gate import Gate
from second import Line, Second, mix

spec = importlib.util.spec_from_file_location("live_server", LIVE / "server.py")   # 拉画面、断线重连用直播页那一套
live_server = importlib.util.module_from_spec(spec)
spec.loader.exec_module(live_server)

EVERY = 1                   # 每路隔几秒看一张
RECENT = 20                 # 另外留着最近 2 秒的小图，冒出亮光时回看。只在内存里，不存盘
WHO = {3: ["门卫室"], 2: ["门卫室", "当班保安", "值班教师"], 1: ["门卫室", "当班保安", "值班教师", "学校安全负责人"]}
DEMO = [
    {"id": "lobby", "name": "楼道起火", "note": "公开的真实监控", "url": str(ROOT.parent / "public/footage/lobby-fire.gif")},
    {"id": "grow", "name": "走廊起火，从小变大", "note": "真火苗贴到画的走廊里", "url": str(ROOT / "demo/grow.mp4")},
    {"id": "day", "name": "红旗、橙色衣服", "note": "画的，没有火", "url": str(ROOT / "demo/day.mp4")},
    {"id": "lamp", "name": "夜里亮红灯、车灯扫过", "note": "画的，没有火", "url": str(ROOT / "demo/lamp.mp4")},
]


def place(box):
    """把位置说成人话，消息里用。"""
    x, y = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
    side = "左" if x < 333 else "右" if x > 667 else "中"
    high = "上" if y < 333 else "下" if y > 667 else "中"
    return "画面正中" if side == high == "中" else f"画面{side}{'侧' if high == '中' else high}" if side != "中" else f"画面{high}方"


class Camera(live_server.Camera):
    """和直播页一样拉画面，多留最近 2 秒。"""

    def __init__(self, conf):
        self.ring, self.newest, self.wide = deque(maxlen=RECENT), None, 0
        super().__init__(conf)

    @property
    def frame(self):
        return self.newest

    @frame.setter
    def frame(self, value):
        self.newest = value
        if value:
            self.ring.append(value[1])

    def recent(self):
        size = cv2.IMREAD_REDUCED_COLOR_2 if self.wide >= 640 else cv2.IMREAD_COLOR     # 只比形状，小一半就够，快很多
        return [cv2.imdecode(np.frombuffer(j, np.uint8), size) for j in list(self.ring)]


class Watch:
    def __init__(self, conf, model, test):
        self.id, self.name, self.note, self.test = conf["id"], conf["name"], conf.get("note", ""), test
        self.cam = Camera(conf)
        self.finder, self.sure, self.last, self.count, self.event = Finder(model), Confidence("fire"), None, 0, None
        self.gate, self.second, self.line = Gate(), Second(), None
        self.lock = threading.Lock()

    def look(self):
        frame, state, t = self.cam.frame, self.cam.state(), time.time()
        seconds, self.last = min(2, t - self.last) if self.last else EVERY, t
        base = {"id": self.id, "state": state, "at": int(t * 1000)}
        if state == "live" and not frame:
            return None                                     # 新的一张还没到
        if state != "live":
            with self.lock:
                self.sure.see(None, seconds)                # 看不清：把握停住
                return {**base, "confidence": round(self.sure.value), "level": self.sure.level, "who": WHO.get(self.sure.level, [])}
        self.cam.frame = None
        img = cv2.imdecode(np.frombuffer(frame[1], np.uint8), cv2.IMREAD_COLOR)
        self.cam.wide = img.shape[1]
        start = time.time()
        r = self.judge(img, self.cam.recent, t, bool(self.line and self.line.on))
        took, said = round((time.time() - start) * 1000), self.second.now()
        with self.lock:
            level = self.sure.see(r["like"], seconds)
            self.note_event(level, r, t)
            out = {**base, **r, "ms": took, "check": {"on": bool(self.line and self.line.on), "fire": said, "ago": round(time.time() - self.second.at) if said is not None else None, "ms": self.second.ms}, "count": {"seen": self.gate.seen, "passed": self.gate.passed, "asked": self.second.times}, "confidence": round(self.sure.value), "level": level, "who": WHO.get(level, []), "event": self.event}
        if self.test:                                       # 只有演示视频才给图；真摄像头永远不给
            small = cv2.resize(img, (560, round(img.shape[0] * 560 / img.shape[1])))
            out["picture"] = "data:image/jpeg;base64," + base64.b64encode(cv2.imencode(".jpg", small, [1, 70])[1]).decode()
        return out

    def judge(self, img, recent, t, on):
        """两道网关都在这里。返回 like 有多像、gate 网关一怎么说，还有火在哪。"""
        gate, level = self.gate.see(img, recent, t), self.sure.level
        said = self.second.now(t)
        nothing = {"like": 0.0, "box": None, "score": None, "move": 0.0, "gate": gate}
        if gate == "still":                                 # 没变化，两个模型都不跑
            if level is None:
                self.second.skip()
            else:
                self.second.show(img, None, level != 1)     # 正在报警的还要看着
            return {**nothing, "like": round(mix(0.0, None, said, self.second.yes(t), on, self.sure.value), 2)}
        r = nothing if gate == "light" else {**self.finder.look(img), "gate": gate}
        wild = gate == "wild"
        r["like"] = round(mix(r["like"], r["score"], said, self.second.yes(t), on, self.sure.value, wild), 2)
        self.second.show(img, self.gate.before() if wild else None, level != 1 and (wild or r["like"] > .5 or level is not None))
        return r

    def note_event(self, level, r, t):
        """按需求框架第五节的格式记这一件事。"""
        if level is None:
            self.event = None
            return
        if self.event is None:
            self.count += 1
            self.event = {"id": f"{time.strftime('%m%d')}-{self.id}-{self.count:02d}", "type": "fire", "level": level, "confidence": 0, "camera": self.id, "place": self.name, "start": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "began": t, "seconds": 0, "detail": "", "state": "new"}
        self.event.update(level=level, confidence=round(self.sure.value), seconds=round(t - self.event["began"]))
        if r["box"]:
            self.event["detail"] = place(r["box"]) + "疑似有火苗"
        elif self.second.now():
            self.event["detail"] = "画面里疑似有火苗，位置不清楚"

    def answer(self, real):
        with self.lock:
            self.sure.answer(real)
            if not real:
                self.event = None
                self.second.clear()
            elif self.event:
                self.event["state"] = "taken"


class Hub:
    def __init__(self, watches):
        self.watches, self.pages, self.lock = watches, set(), threading.Lock()
        self.line = Line([w.second for w in watches])
        for w in watches:
            w.line = self.line
        threading.Thread(target=self.work, daemon=True).start()

    def work(self):
        while True:
            start = time.time()
            for w in self.watches:
                if (data := w.look()) is None:
                    continue
                text = f"data: {json.dumps(data, ensure_ascii=False)}\n\n".encode()
                with self.lock:
                    for q in self.pages:
                        if not q.full():
                            q.put_nowait(text)
            time.sleep(max(.01, EVERY - (time.time() - start)))


def handler(hub):
    kinds = {"/": ("index.html", "text/html"), "/fire.js": ("fire.js", "text/javascript"), "/fire.css": ("fire.css", "text/css")}
    names = {w.id: w for w in hub.watches}

    class Handler(SimpleHTTPRequestHandler):
        def reply(self, body, kind="application/json", code=200):
            self.send_response(code)
            self.send_header("Content-Type", f"{kind}; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            path = self.path.split("?")[0]
            if path in kinds:
                return self.reply((ROOT / kinds[path][0]).read_bytes(), kinds[path][1])
            if path == "/api/cameras":
                return self.reply(json.dumps([{"id": w.id, "name": w.name, "note": w.note, "test": w.test} for w in hub.watches], ensure_ascii=False).encode())
            if path == "/api/fire":
                return self.stream()
            self.send_error(404)

        do_HEAD = do_GET

        def do_POST(self):
            # 只收本页面发来的 JSON，别的网站点不了
            if self.path != "/api/answer" or self.headers.get("Content-Type") != "application/json":
                return self.send_error(404)
            try:
                data = json.loads(self.rfile.read(min(1000, int(self.headers.get("Content-Length", 0)))))
                names[data["id"]].answer(data["real"] is True)
            except (ValueError, KeyError, TypeError):
                return self.send_error(400)
            self.reply(b"{}")

        def stream(self):
            q = queue.Queue(40)
            with hub.lock:
                hub.pages.add(q)
            try:
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                while True:
                    try: self.wfile.write(q.get(timeout=5))
                    except queue.Empty: self.wfile.write(b": ping\n\n")
                    self.wfile.flush()
            except OSError:
                pass
            finally:
                with hub.lock:
                    hub.pages.discard(q)

        def log_message(self, *a):
            pass

    return Handler


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=47850)
    a = ap.parse_args()
    path = ROOT / "models" / "fire.onnx"
    if not path.exists():
        sys.exit("没有模型，下载办法见 fire/README.md。")
    real = ROOT / "cameras.json"
    if real.exists():
        confs, test = json.loads(real.read_text(encoding="utf-8")), False
    else:
        import make_demo
        print("没有 cameras.json，先放演示视频。第一次要造视频，等十几秒。", flush=True)
        make_demo.build()
        confs, test = DEMO, True
    model = Model(path)
    hub = Hub([Watch(c, model, test) for c in confs])
    server = ThreadingHTTPServer(("127.0.0.1", a.port), handler(hub))
    server.daemon_threads = True
    print(f"打开 http://127.0.0.1:{a.port}/  共 {len(confs)} 路", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
