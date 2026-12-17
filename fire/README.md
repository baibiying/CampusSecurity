# 火情识别

看摄像头画面里有没有火苗，算出把握和级别。网页上能看到每一步：找位置 → 模型认 → 算把握 → 定级别。**模型在本机跑，画面不出这台电脑。**

![火情识别页面](../docs/火情识别页面.png)

## 打开

先装 ffmpeg，再跑下面三条。模型 87 MB，来自 [Fire-Detection-Engine-ONNX](https://huggingface.co/prithivMLmods/Fire-Detection-Engine-ONNX)，许可 Apache-2.0，不进 Git。

```bash
pip install -r fire/requirements.txt
```

```bash
mkdir -p fire/models && curl -L -o fire/models/fire.onnx https://huggingface.co/prithivMLmods/Fire-Detection-Engine-ONNX/resolve/main/onnx/model_quantized.onnx
```

```bash
python3 fire/server.py
```

打开 http://127.0.0.1:47850/ 。第一次会先造演示视频，等十几秒。

## 演示怎么讲

1. 点"走廊起火，从小变大"。火每 45 秒重来一遍，前 6 秒没有火。
2. 到了一级不会自己降。想重看一遍，**等火消失的那几秒点"误报，清零"**，下一轮就从 0 往上爬。
3. 再点"红旗、橙色衣服"和"夜里的车灯、警灯"，把握一直是 0。

## 换成真摄像头

新建 `fire/cameras.json`，写法和 [livestream/cameras.example.json](../livestream/cameras.example.json) 一样，里面的密码不会进 Git。**接真摄像头时，网页只显示火在哪个位置，不显示画面。**

## 大屏要用的接口

| 接口 | 给什么 |
|---|---|
| `GET /api/cameras` | 每一路的编号和名字 |
| `GET /api/fire` | 一条 SSE 长连接，每路每秒两条 |
| `POST /api/answer` | `{"id":"grow","real":true}`：人说是真的。`false`：误报或处理完，清零 |

`/api/fire` 的一条消息：

```json
{ "id": "grow", "state": "live", "confidence": 81, "level": 2, "who": ["门卫室", "当班保安", "值班教师"],
  "box": [496, 682, 635, 838], "score": 0.73, "move": 19.3, "like": 0.92,
  "event": { "id": "1217-grow-01", "type": "fire", "level": 2, "confidence": 81, "camera": "grow", "place": "走廊", "start": "2026-12-17T15:36:59+0800", "seconds": 8, "detail": "画面下方疑似有火苗", "state": "new" } }
```

- 大屏只用 `level`、`confidence`、`event` 就够了。`event` 的格式和[需求框架](../docs/需求框架.md)第五节一致。
- `state` 不是 `live` 时是断线或画面定住，**不能当成没事**。
- `box` 是火苗位置，0 到 1000，左上角是 0。
- 演示视频的消息里多一个 `picture`（画面），接真摄像头时没有。
- 大屏用 Vite 开发时，要在 `vite.config.ts` 里把 `/api` 转到 47850，不然会跨域。

## 还没做

- **只显示该通知谁，没有真的发消息。** 没有登录，只有这台电脑自己能打开。
- **夜里灰白的火会漏。** 打算加上本机的 MiniCPM-V，还没接。
- 没接过真录像机，没用学校的画面试过。测了什么、准不准，见[火情识别技术选型](../docs/火情识别技术选型.md)。

| 文件 | 干什么 |
|---|---|
| `detect.py` | 找位置、问模型 |
| `server.py` | 拉画面、算把握、发给网页。拉画面和算把握用的是 `livestream/` 里的 |
| `make_demo.py` | 造演示视频。火苗取自 `public/footage/lobby-fire.gif`，**删掉那个文件，演示就跑不了** |
