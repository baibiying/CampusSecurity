"""造一路假的旧摄像头：程序画的小人，704x576、每秒 12 张、H.264，用 RTSP 推出去。
里面没有真人。要装 opencv-python 和 ffmpeg。
用法：fake_camera.py rtsp://127.0.0.1:端口/cam 场景 [秒数]，或者 fake_camera.py 文件.mp4 场景 [秒数]
场景：post 站岗后走开 / stairs 楼梯口越来越挤 / wall 有人越墙 / freeze 10 秒后画面定住"""
import subprocess, sys, time
import cv2
import numpy as np

W, H, FPS = 704, 576, 12
SKIN, HAIR = (150, 180, 225), (35, 35, 45)


def person(img, x, foot, h, cloth, swing=0.0, up=False, lean=0.0):
    """画一个有头发、衣服、裤子、鞋的人。x 是中线，foot 是脚底，h 是身高。"""
    u = h / 7.5
    def p(dx, dy): return int(x + dx * u + lean * dy * u), int(foot - dy * u)
    def limb(a, b, w, c): cv2.line(img, a, b, c, max(2, int(w * u)), cv2.LINE_AA)
    dark = tuple(int(c * .55) for c in cloth)
    pants = (70, 55, 45)
    for s in (-1, 1):
        hip, knee, ankle = p(.38 * s, 3.8), p(.42 * s + swing * s * .5, 2.0), p(.45 * s + swing * s, .25)
        limb(hip, knee, .62, pants); limb(knee, ankle, .46, pants)
        cv2.ellipse(img, (ankle[0] + int(.1 * s * u), ankle[1] + int(.08 * u)), (max(2, int(.34 * u)), max(2, int(.17 * u))), 0, 0, 360, (25, 25, 25), -1, cv2.LINE_AA)
    for s in (-1, 1):
        sh = p(.85 * s, 5.9)
        el, wr = (p(1.25 * s, 6.9), p(.95 * s, 7.9)) if up else (p(1.08 * s - swing * s * .3, 4.75), p(1.12 * s - swing * s * .7, 3.65))
        limb(sh, el, .46, dark); limb(el, wr, .34, SKIN)
        cv2.circle(img, wr, max(2, int(.2 * u)), SKIN, -1, cv2.LINE_AA)
    body = np.array([p(-.95, 6.05), p(.95, 6.05), p(.66, 3.6), p(-.66, 3.6)])
    cv2.fillConvexPoly(img, body, cloth, cv2.LINE_AA)
    cv2.line(img, p(0, 6.0), p(0, 3.8), dark, 1, cv2.LINE_AA)
    limb(p(0, 6.0), p(0, 6.5), .42, SKIN)
    cv2.ellipse(img, p(0, 6.95), (max(3, int(.43 * u)), max(3, int(.55 * u))), 0, 0, 360, SKIN, -1, cv2.LINE_AA)
    cv2.ellipse(img, p(0, 7.15), (max(3, int(.46 * u)), max(3, int(.42 * u))), 0, 180, 360, HAIR, -1, cv2.LINE_AA)
    if h > 120:
        for s in (-1, 1): cv2.circle(img, p(.17 * s, 6.98), max(1, int(.06 * u)), (30, 30, 30), -1, cv2.LINE_AA)
        cv2.line(img, p(-.12, 6.65), p(.12, 6.65), (80, 80, 150), 1, cv2.LINE_AA)


def scene(name, t):
    img = np.full((H, W, 3), (196, 202, 205), np.uint8)
    img[int(H * .55):] = (150, 158, 160)
    if name == "post":
        cv2.rectangle(img, (90, 120), (330, 470), (170, 150, 120), 3)
        if t % 24 < 14: person(img, 215, 520, 330, (140, 80, 40), swing=.06 * np.sin(t))
    elif name == "stairs":
        for i in range(9): cv2.line(img, (60, 330 + i * 26), (644, 330 + i * 26), (120, 128, 130), 2)
        for i in range(min(9, 2 + int(t % 30 / 3))):
            r, c = divmod(i, 3)
            person(img, 190 + c * 165 + r * 22, 340 + r * 100, 235, [(60, 60, 190), (170, 110, 50), (70, 150, 70)][i % 3], swing=.3 * np.sin(t * 3 + i))
    elif name == "wall":
        cv2.rectangle(img, (0, 300), (W, 470), (105, 120, 150), -1)
        a = t % 16
        if a > 5:
            k = min(1, (a - 5) / 5)
            person(img, 330, int(520 - 215 * np.sin(k * np.pi)), 250, (60, 60, 60), swing=.4 * np.sin(t * 4), up=k < .6)
    elif name == "freeze":
        person(img, 350, 520, 320, (140, 80, 40), swing=.1 * np.sin(min(t, 10)))
    cv2.putText(img, time.strftime("%H:%M:%S", time.gmtime(36000 + int(t))), (W - 178, 30), cv2.FONT_HERSHEY_SIMPLEX, .9, (255, 255, 255), 2, cv2.LINE_AA)
    return img


if __name__ == "__main__":
    if sys.argv[1] == "still":
        for n, t in (("post", 3), ("stairs", 20), ("wall", 7)): cv2.imwrite(f"{sys.argv[2]}/{n}.jpg", scene(n, t))
        sys.exit()
    url, name, secs = sys.argv[1], sys.argv[2], float(sys.argv[3]) if len(sys.argv) > 3 else 60
    clip = url.endswith(".mp4")
    ff = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "ultrafast", "-tune", "zerolatency", "-g", str(FPS * 2), "-pix_fmt", "yuv420p", *(["-y"] if clip else ["-f", "rtsp", "-rtsp_transport", "tcp"]), url], stdin=subprocess.PIPE)
    rng, start, n, last = np.random.default_rng(1), time.time(), 0, None
    try:
        while n / FPS < secs:
            t = n / FPS
            if not (name == "freeze" and t > 10 and last is not None):
                noise = rng.integers(-5, 6, (H // 2, W // 2, 1), np.int16).repeat(2, 0).repeat(2, 1)  # 真摄像头的画面每张都有一点噪点
                last = np.clip(scene(name, t).astype(np.int16) + noise, 0, 255).astype(np.uint8)
            ff.stdin.write(last.tobytes()); n += 1
            if not clip: time.sleep(max(0, start + n / FPS - time.time()))
        ff.stdin.close(); ff.wait(20)
    except BrokenPipeError:
        pass
