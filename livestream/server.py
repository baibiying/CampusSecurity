"""校园直播页的后台：拉摄像头 → 找关节点 → 只把关节点坐标发给网页。

原画只在内存里过一下，不写硬盘，也没有任何接口能取到它。
后台只用 Python 自带的库，另外要装 ffmpeg。识别有两种：RTMO（好，见 README）和苹果 Vision（只有 Mac 有）。
运行：python3 server.py
"""
import argparse, json, os, queue, shutil, struct, subprocess, sys, threading, time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from track import Tracker

ROOT = Path(__file__).resolve().parent
FPS = 10          # 每秒看几张
STALL = 5         # 几秒没有新画面算断线
STILL = 10        # 画面几秒不变算定住
SAME = "-65dB"    # 变化小到多少算"不变"。能看出画面角上的时间在走；录像机没开时间显示的，到现场要重调
now = lambda: int(time.time() * 1000)


class Pose:
    """和识别程序一问一答。它挂了就重新拉起来。"""

    def __init__(self, command):
        self.command, self.lock, self.proc = command, threading.Lock(), None
        # lib/ 是自己放运行库的地方，没有也行
        self.env = {**os.environ, "PYTHONPATH": os.pathsep.join(filter(None, [str(ROOT / "lib"), os.environ.get("PYTHONPATH")]))}

    def find(self, jpeg):
        with self.lock:
            try:
                if self.proc is None or self.proc.poll() is not None:
                    self.proc = subprocess.Popen(self.command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=self.env)
                self.proc.stdin.write(struct.pack(">I", len(jpeg)) + jpeg)
                self.proc.stdin.flush()
                return json.loads(self.proc.stdout.readline())
            except (OSError, ValueError):
                if self.proc:
                    self.proc.kill()
                    self.proc = None
                return {"error": "识别程序没有回应"}


class Camera:
    def __init__(self, conf):
        self.id, self.name, self.url = conf["id"], conf["name"], conf["url"]
        self.lines, self.tracker = conf.get("lines", []), Tracker()
        self.listen = conf.get("listen", False)   # 只在自测时用：等别人推过来
        self.frame = None                         # 只留最新一张 (收到的时刻, jpeg)
        self.got = 0                              # 上次收到画面的时间
        self.frozen = False                       # 有画面，但一直不变
        self.proc = None
        threading.Thread(target=self.pull, daemon=True).start()

    def command(self):
        u, before = self.url, []
        if u.startswith("rtsp://"):
            before = ["-fflags", "nobuffer", "-flags", "low_delay", "-rtsp_transport", "tcp"]
            before = ["-rtsp_flags", "listen", "-listen_timeout", "600", *before[:4]] if self.listen else [*before, "-timeout", "8000000"]
        elif u.startswith("mac:"):                # 这台 Mac 的摄像头，mac:0
            before, u = ["-f", "avfoundation", "-framerate", "30", "-video_size", "1280x720"], u[4:]
        else:                                     # 视频文件，循环放
            before = ["-re", "-stream_loop", "-1"]
        return ["ffmpeg", "-nostdin", "-loglevel", "info", "-nostats", *before, "-i", u, "-an", "-vf", f"fps={FPS},scale='min(960,iw)':-2,freezedetect=n={SAME}:d={STILL}", "-q:v", "4", "-f", "mjpeg", "-"]

    def pull(self):
        wait = 1
        while True:
            self.proc = subprocess.Popen(self.command(), stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=ROOT)
            self.frozen, buf = False, b""
            threading.Thread(target=self.listen_still, args=(self.proc.stderr,), daemon=True).start()
            while chunk := self.proc.stdout.read1(65536):
                buf += chunk
                while (end := buf.find(b"\xff\xd9")) >= 0:
                    jpeg, buf = buf[:end + 2], buf[end + 2:]
                    self.got, wait = time.time(), 1
                    self.frame = (now(), jpeg)    # 旧的直接盖掉，不排队
            self.proc.wait()
            time.sleep(wait)                      # 断了就重连，越等越久，最多 15 秒
            wait = min(15, wait * 2)

    def listen_still(self, pipe):
        # 只找"定住"和"又动了"这两句。ffmpeg 的输出里会带着密码，别的一概不打印、不保存
        for line in pipe:
            if b"freeze_start" in line: self.frozen = True
            elif b"freeze_end" in line: self.frozen = False

    def state(self):
        if time.time() - self.got > STALL:
            return "off"
        return "frozen" if self.frozen else "live"


class Hub:
    """识别每一路，再发给所有打开的网页。"""

    def __init__(self, cameras, pose):
        self.cameras, self.pages, self.lock, self.pose = cameras, set(), threading.Lock(), pose
        threading.Thread(target=self.work, daemon=True).start()

    def send(self, data):
        text = f"data: {json.dumps(data, separators=(',', ':'))}\n\n".encode()
        with self.lock:
            for q in self.pages:
                try:
                    q.put_nowait(text)
                except queue.Full:                # 这个网页太慢，丢掉旧的
                    try: q.get_nowait()
                    except queue.Empty: pass

    def work(self):
        told = {}
        while True:
            busy = False
            for cam in self.cameras:
                state, frame = cam.state(), cam.frame
                if state == "live" and frame:
                    cam.frame, busy = None, True
                    r = self.pose.find(frame[1])
                    if "people" in r:
                        self.send({"id": cam.id, "state": "live", "at": frame[0], "ratio": r["ratio"], "people": cam.tracker.update(r["people"], r["ratio"], time.time(), r.get("scores"))})
                        told[cam.id] = ("live", time.time())
                        continue
                    state = "blind"               # 有画面但识别不了，不能当成没事
                old, when = told.get(cam.id, (None, 0))
                if state != "live" and (old != state or time.time() - when > 2):
                    self.send({"id": cam.id, "state": state, "at": now()})
                    told[cam.id] = (state, time.time())
            if not busy:
                time.sleep(.01)


def choose(want):
    """挑识别程序，先拿一张空图试一下，真能用才算。"""
    blank = subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "quiet", "-f", "lavfi", "-i", "color=gray:s=704x576", "-frames:v", "1", "-f", "mjpeg", "-"], capture_output=True).stdout
    if want in ("auto", "rtmo"):
        if (ROOT / "models" / "rtmo-s.onnx").exists():
            pose = Pose([sys.executable, str(ROOT / "pose_rtmo.py")])
            if "people" in pose.find(blank):
                return pose, "RTMO"
            print("RTMO 没跑起来，多半是库没装：pip install -r requirements.txt", flush=True)
        else:
            print("没有 RTMO 模型，下载办法见 README。", flush=True)
    if want in ("auto", "vision") and sys.platform == "darwin":
        if not (ROOT / "pose").exists():
            print("第一次运行，编译识别程序……", flush=True)
            subprocess.run(["swiftc", "-O", str(ROOT / "pose.swift"), "-o", str(ROOT / "pose")], check=True)
        pose = Pose([str(ROOT / "pose")])
        if "people" in pose.find(blank):
            return pose, "苹果 Vision"
    sys.exit("没有能用的识别程序。")


def handler(hub):
    files = {"/": "index.html", "/live.js": "live.js", "/live.css": "live.css", "/body.js": "body.js"}

    class Handler(SimpleHTTPRequestHandler):
        def do_GET(self):
            path = self.path.split("?")[0]
            if path == "/api/cameras":            # 只给编号、名字和参照线，不给地址和密码
                return self.reply(json.dumps([{"id": c.id, "name": c.name, "lines": c.lines} for c in hub.cameras], ensure_ascii=False).encode(), "application/json")
            if path == "/api/live":
                return self.stream()
            if path in files:                     # 只给这几个文件，别的都拿不到
                kind = {"html": "text/html", "js": "text/javascript", "css": "text/css"}[files[path].split(".")[-1]]
                return self.reply((ROOT / files[path]).read_bytes(), kind)
            self.send_error(404)

        do_HEAD = do_GET

        def reply(self, body, kind):
            self.send_response(200)
            self.send_header("Content-Type", f"{kind}; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def stream(self):
            q = queue.Queue(60)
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


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=47840)
    ap.add_argument("--cameras", default=str(ROOT / "cameras.json"))
    ap.add_argument("--model", choices=["auto", "rtmo", "vision"], default="auto")
    a = ap.parse_args()
    if not Path(a.cameras).exists():
        print("没有 cameras.json，先放模拟视频。接真摄像头：照着 cameras.example.json 写一份。", flush=True)
        a.cameras = ROOT / "cameras.demo.json"
    if not shutil.which("ffmpeg"):
        sys.exit("没装 ffmpeg。先运行 brew install ffmpeg。")
    pose, name = choose(a.model)
    cameras = [Camera(c) for c in json.loads(Path(a.cameras).read_text("utf-8"))]
    # 只有这台电脑能打开。要给别的电脑看，先加登录再改
    web = ThreadingHTTPServer(("127.0.0.1", a.port), handler(Hub(cameras, pose)))
    web.daemon_threads = True
    print(f"打开 http://127.0.0.1:{a.port}/  共 {len(cameras)} 路，识别用 {name}", flush=True)
    try:
        web.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        for c in cameras:
            if c.proc: c.proc.kill()
