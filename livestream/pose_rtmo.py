"""用 RTMO 找人体关节点。进出的格式和 pose.swift 一样：读 4 字节大端长度 + JPEG，写一行 JSON。

Windows、Linux、Mac 都能跑。要装 requirements.txt 里的库，并把模型放到 models/rtmo-s.onnx。
"""
import json, struct, sys
from pathlib import Path

import cv2
import numpy as np
import onnxruntime as ort

SIZE = 640
PERSON, OVERLAP, JOINT = .3, .45, .3   # 多像才算一个人；重叠多少算重复；多清楚才算看到这个关节。换真画面要重调


class Rtmo:
    def __init__(self, path):
        opts = ort.SessionOptions()
        opts.log_severity_level = 3
        # 苹果的 CoreML 加速试过：没变快，没有人的画面还会报错，所以不用。有 NVIDIA 显卡的会自动用上
        want = [p for p in ("CUDAExecutionProvider", "CPUExecutionProvider") if p in ort.get_available_providers()]
        self.net = ort.InferenceSession(str(path), opts, providers=want)

    def find(self, img):
        h, w = img.shape[:2]
        k = min(SIZE / h, SIZE / w)
        small = cv2.resize(img, (int(w * k), int(h * k)))
        pad = np.full((SIZE, SIZE, 3), 114, np.uint8)
        pad[:small.shape[0], :small.shape[1]] = small
        det, joints = self.net.run(None, {"input": pad.transpose(2, 0, 1)[None].astype(np.float32)})
        det, joints = det[0], joints[0]
        if not len(det):
            return [], []
        boxes = np.column_stack([det[:, :2], det[:, 2:4] - det[:, :2]])
        keep = np.array(cv2.dnn.NMSBoxes(boxes.tolist(), det[:, 4].tolist(), PERSON, OVERLAP)).flatten().astype(int)
        people = [self.order([[int(x / k / w * 1000), int(y / k / h * 1000)] if s > JOINT else None for x, y, s in j]) for j in joints[keep]]
        return people, [float(s) for s in det[keep, 4]]      # 后一个是每个人有多像人，0 到 1

    @staticmethod
    def order(j):
        """COCO 的 17 个点换成我们的 15 个；颈和胯中用两边的中点。"""
        mid = lambda a, b: [(j[a][0] + j[b][0]) // 2, (j[a][1] + j[b][1]) // 2] if j[a] and j[b] else None
        return [j[0], mid(5, 6), mid(11, 12), *j[5:17]]


def main():
    model = Rtmo(Path(__file__).resolve().parent / "models" / "rtmo-s.onnx")
    read, out = sys.stdin.buffer.read, sys.stdout
    while len(head := read(4)) == 4:
        size = struct.unpack(">I", head)[0]
        body = read(size)
        if len(body) < size:
            break
        img = cv2.imdecode(np.frombuffer(body, np.uint8), cv2.IMREAD_COLOR)
        if img is None:
            answer = {"error": "图片打不开"}
        else:
            people, scores = model.find(img)
            answer = {"people": people, "scores": scores, "ratio": img.shape[1] / img.shape[0]}
        out.write(json.dumps(answer) + "\n")
        out.flush()


if __name__ == "__main__":
    main()
