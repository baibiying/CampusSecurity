# 火情识别

看摄像头画面里有没有火苗，算出把握和级别。两道网关：**画面没变化，停在网关一**；有变化才让火情模型认，可疑的再交给网关二，也就是看图模型 MiniCPM-V，比一比刚才和现在。**两个都说有，才到一级**。网页上能看到每一步。**模型都在本机跑，画面不出这台电脑。**

![火情识别页面](../docs/火情识别页面.png)

## 打开

先装 ffmpeg，再跑下面三条。模型 87 MB，来自 [Fire-Detection-Engine-ONNX](https://huggingface.co/prithivMLmods/Fire-Detection-Engine-ONNX)，许可 Apache-2.0，不进 Git。

```bash
pip install -r fire/requirements.txt
```

```bash
mkdir -p fire/models && curl -L -o fire/models/fire.onnx https://huggingface.co/prithivMLmods/Fire-Detection-Engine-ONNX/resolve/main/onnx/model_quantized.onnx
```

看图模型用 [Ollama](https://ollama.com) 跑，1.3 GB，许可 Apache-2.0。**不装也能用，只是没有复核**：

```bash
ollama pull hf.co/ggml-org/MiniCPM-V-4.6-GGUF:Q4_K_M && ollama cp hf.co/ggml-org/MiniCPM-V-4.6-GGUF:Q4_K_M minicpm-v-4.6
```

```bash
python3 fire/server.py
```

打开 http://127.0.0.1:47850/ 。第一次会先造演示视频，等十几秒。

## 演示怎么讲

1. 先点"夜里亮红灯、车灯扫过"。第 8 秒红灯亮起，网关一显示"灯光变化，不是火"，把握一直是 0。没变化的时候显示"不往后送"。
2. 再点"走廊起火，从小变大"。火每 45 秒重来一遍，前 6 秒没有火。火一冒出来，网关一显示"亮光形状乱变，送去看"，把握往上爬。
3. 到了一级不会自己降。想重看一遍，**等火消失的那几秒点"误报，清零"**，下一轮就从 0 往上爬。
4. 画面下面那行字写着看了几张、放行几张、问了看图模型几次，用来讲省了多少。

## 换成真摄像头

新建 `fire/cameras.json`，写法和 [livestream/cameras.example.json](../livestream/cameras.example.json) 一样，里面的密码不会进 Git。**接真摄像头时，网页只显示火在哪个位置，不显示画面。**

## 大屏要用的接口

| 接口 | 给什么 |
|---|---|
| `GET /api/cameras` | 每一路的编号和名字 |
| `GET /api/fire` | 一条 SSE 长连接，电脑不忙时每路每秒一条 |
| `POST /api/answer` | `{"id":"grow","real":true}`：人说是真的。`false`：误报或处理完，清零 |

`/api/fire` 的一条消息：

```json
{ "id": "grow", "state": "live", "confidence": 81, "level": 2, "who": ["门卫室", "当班保安", "值班教师"],
  "gate": "wild", "box": [496, 682, 635, 838], "score": 0.73, "move": 19.3, "like": 0.92,
  "check": { "on": true, "fire": true, "ago": 2, "ms": 2800 },
  "count": { "seen": 40, "passed": 12, "asked": 3 },
  "event": { "id": "1217-grow-01", "type": "fire", "level": 2, "confidence": 81, "camera": "grow", "place": "走廊", "start": "2026-12-17T15:36:59+0800", "seconds": 8, "detail": "画面下方疑似有火苗", "state": "new" } }
```

- 大屏只用 `level`、`confidence`、`event` 就够了。`event` 的格式和[需求框架](../docs/需求框架.md)第五节一致。
- `state` 不是 `live` 时是断线或画面定住，**不能当成没事**。
- `gate` 是网关一怎么说：`still` 没变化，`moved` 有东西在动，`light` 灯光变化，`wild` 亮光乱变。`count` 是看了几张、放行几张、问了几次。
- `check` 是看图模型的复核：`on` 接上没有，`fire` 说有没有火（`null` 是还没看到），`ago` 几秒前说的。
- `box` 是火苗位置，0 到 1000，左上角是 0。**只有看图模型说有火时，没有位置**。
- 演示视频的消息里多一个 `picture`（画面），接真摄像头时没有。
- 大屏用 Vite 开发时，要在 `vite.config.ts` 里把 `/api` 转到 47850，不然会跨域。

## 还没做

- **只显示该通知谁，没有真的发消息。** 没有登录，只有这台电脑自己能打开。
- 只能在火苗出现后的几秒提醒，看不到起火之前。很小、很远的火，红外画面里的小火，还会漏。
- 夜里灰白的火，只有看图模型认得出，最高到二级。
- 两个模型都跑在一台电脑上，路数多了会变慢。页面上会写实际速度。
- 没接过真录像机，没用学校的画面试过。测了什么、准不准，见[火情识别技术选型](../docs/火情识别技术选型.md)。

| 文件 | 干什么 |
|---|---|
| `gate.py` | 网关一：比前后，挡住没变化的和灯光 |
| `detect.py` | 找位置、问火情模型 |
| `second.py` | 网关二：问看图模型，把两个模型的话合起来 |
| `server.py` | 拉画面、算把握、发给网页。拉画面和算把握用的是 `livestream/` 里的 |
| `make_demo.py` | 造演示视频。火苗取自 `public/footage/lobby-fire.gif`，**删掉那个文件，演示就跑不了** |
