# 火柴人直播页

摄像头 → 校内小电脑找关节点 → 跟住每个人 → 网页画人偶。网址后面加 `?style=line` 换回线条火柴人。**原画不出小电脑**，网页只收到关节点坐标。

和仓库里的值班台是分开的，单独运行，还没接进去。

## 打开

```bash
python3 livestream/server.py
```

打开 http://127.0.0.1:47840/ 。

- 都要装 ffmpeg（Mac 上是 `brew install ffmpeg`）。
- 识别有两种，启动时自动挑，窗口里会写用的是哪种：

| | 准不准（只用程序画的小人测过） | 哪里能跑 | 要准备什么 |
|---|---|---|---|
| **RTMO 小号**（优先用） | 最多 16 人也能数对，认一张 50 到 70 毫秒（M4），三路一起跑时每路每秒约 5.7 张 | Windows、Linux、Mac。只在 Mac 上试过 | 下面两条命令 |
| 苹果 Vision | 人一挤就乱，认一张 7 毫秒 | 只有 Mac | Xcode 命令行工具（`xcode-select --install`） |

```bash
pip install -r livestream/requirements.txt
```

```bash
mkdir -p livestream/models && cd livestream/models && curl -O https://download.openmmlab.com/mmpose/v1/projects/rtmo/onnx_sdk/rtmo-s_8xb32-600e_body7-640x640-dac2bf74_20231211.zip && unzip -o rtmo-s_*.zip end2end.onnx && mv end2end.onnx rtmo-s.onnx
```

模型 35 MB，来自 OpenMMLab，代码许可 Apache-2.0。模型不进 Git。想指定用哪种：`--model rtmo` 或 `--model vision`。
- 没写 `cameras.json` 时，放 `demo/` 里的三段视频。里面是**程序画的小人，不是真人**。

## 换成真摄像头

在 `livestream/` 里新建 `cameras.json`，照着 `cameras.example.json` 写。**里面有密码，已经设成不进 Git。**

| 来源 | 地址怎么写 |
|---|---|
| 学校录像机 | `rtsp://只读账号:密码@录像机IP:554/…`，各牌子的格式见[接入调研](../docs/摄像头接入调研.md)第三节 |
| 这台 Mac 的摄像头 | `mac:0` |
| 一段视频 | 文件名，从 `livestream/` 开始算 |

密码里有 `@`、`#` 这类字符时要转义。

`lines` 是参照线（岗位、墙顶），装的时候照着画面量一次，坐标 0 到 1000，写法看 `cameras.demo.json`。录像机要打开画面上的时间显示，不然空岗位可能被当成"画面定住"。

## 接进值班台时用这两个接口

| 接口 | 给什么 |
|---|---|
| `GET /api/cameras` | `[{"id":"gate","name":"正门岗","lines":[]}]` |
| `GET /api/live` | 一条 SSE 长连接，所有摄像头共用。每条消息是一路的一张画面 |

`/api/live` 的一条消息：

```json
{ "id": "gate", "state": "live", "at": 1797484718803, "ratio": 1.22,
  "people": [{ "id": 3, "size": 114, "score": 72, "joints": [[500, 120], null, "…共 15 个关节点"] }] }
```

- `state`：`live` 正常，`off` 断线，`frozen` 画面定住，`blind` 识别不了。后三种**都不能当成没事**，也没有 `people`。
- 坐标是 0 到 1000，左上角是 0。看不清的关节是 `null`。
- `people` 里的 `id` 用来跟住同一个人，走了再回来会变，**不能用来认人**。`size` 是躯干长度，画头和手脚的粗细用。`score` 是认得有多清楚，0 到 100；**两种识别的分数不能互相比**。
- 15 个关节点的顺序在 `pose.swift` 开头，人偶的画法在 `body.js`，值班台可以直接拿去用。
- 值班台用 Vite 开发时，要在 `vite.config.ts` 里把 `/api` 转到 47840，不然会跨域。

## 还没做

- **没有登录**，所以只有这台电脑自己能打开。要给别的电脑看，先加登录。
- 没接过真录像机，也没用真人试过。
- 整理的规则（`track.py`）是对着程序画的小人调的，真人要重调。人很挤时还是会乱。
- 只显示画面，不判断离岗、翻墙、火情、踩踏，也不发通知。把握怎么加减、几级怎么定，写在 `confidence.py`，做规则的可以直接用。

## 来源说明

写于 2026-12-17 13:00 以后。只有 `pose.swift` 是从当天上午写的一份识别程序删减来的，属于正式开发前的已有成果。

`test/fake_camera.py` 用来造假摄像头，要装 opencv-python，平时用不到。
