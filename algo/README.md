# CampusSecurity 算法模块（algo/）

校园安防算法：**踩踏 / 人员密集**（按人与人距离 + 置信度分级，已可用，含后端 API、本地视频实时标注）、**保安在岗 / 偷懒**（`guard_detector.py`：不在岗 / 玩手机 / 打瞌睡，姿态模型，待值班室视频接入标定）、**火情**（占位）。
只依赖摄像头固定机位画面，不依赖前端；输出事件 JSON + 脱敏火柴人图 + 带距离连线的标注视频供后端 / WebSocket / 前端消费。

## 目录结构

```
algo/
├── config.yaml          # 点位配置：视频源、ROI、crowding 距离参数、confidence_thresholds、通知对象
├── crowding.py          # 人员密集核心：落脚点->米制坐标、两两距离、过近人数/连片/局部密度 -> 置信度
├── rules.py             # 置信度分级 level_from_confidence、校验、滑块覆盖 apply_slider_overrides、通知对象
├── crowd_detector.py    # 踩踏检测器：YOLO 行人 + 姿态 + crowding 判定 + 防抖/冷却 + 火柴人渲染
├── guard_detector.py    # 保安在岗/偷懒：姿态 + 跟踪 + 岗位区域 + 不在岗/玩手机/打瞌睡（待视频接入）
├── server.py            # FastAPI 后端：阈值缓存 + REST/WS 接口（前端滑块改阈值写缓存）
├── run_cli.py           # 命令行运行器：读配置/缓存 → 跑算法 → 输出脱敏图 + events.json
├── common.py            # 配置加载、Event 数据结构、中文绘制、ROI/几何
├── models/              # yolo11n.pt（行人检测）、yolo11n-pose.pt（姿态），首次自动下载
└── data/
    ├── samples/         # 公开样例图/视频（仅跑通流程用，不含真实校园数据）
    ├── videos/          # 本地视频输入目录（见 algo/data/videos/README.md）
    │   ├── crowd/       #   人群密集/踩踏（实时点位演示视频，见下方“人员密集演示模式”）
    │   ├── guard/       #   保安在岗/玩手机/打瞌睡（值班室监控，占位）
    │   └── fire/        #   火焰/火情
    ├── frames/          # 调试抽帧
    └── outputs/         # 运行产物（已 gitignore），含 thresholds_cache.json 阈值缓存
```

## 运行

环境：Python 3.11 + `.venv`（依赖见根目录 `requirements.txt`）。以下命令都在**项目根目录**执行：

```bash
# 跑 config.yaml 里全部 crowd 点位（两个样例图 + cam_crowd_local 本地视频）
.venv/Scripts/python.exe -m algo.run_cli

# 只跑某个点位 / 临时覆盖“过近”距离
.venv/Scripts/python.exe -m algo.run_cli --only cam_crowd_vernazza --close 0.55
.venv/Scripts/python.exe -m algo.run_cli --only cam_crowd_local

# 直接处理任意本地视频（自动整幅 ROI，不必改 config）
.venv/Scripts/python.exe -m algo.run_cli --video algo/data/videos/crowd/你的视频.mp4

# 防抖/冷却/置信度分级演示（不加载模型，秒级完成）
.venv/Scripts/python.exe -m algo.run_cli --demo

# 启动后端 API（默认 http://127.0.0.1:8765）
.venv/Scripts/python.exe -m algo.server
```

产物在 `algo/data/outputs/`：

| 文件 | 内容 |
|---|---|
| `<id>_annotated.mp4` | **本地视频模式标注视频**：原始画面上实时画 人与人间距连线（过近粗红线+米数，最近邻细青线+米数）、人身检测框+骨架、人头圆标+编号、顶部 人数/置信度/等级(正常·轻·中·重)/过近人数/连片/局部密度 + 置信度条 |
| `<id>_frames.json` | 本地视频模式逐帧结果：`frame_idx / timestamp / count / close_persons / close_pairs / max_cluster / peak_local_density / confidence / level / raw_level / level_brief / level_text`（`level_brief` 即 正常/轻度/中度/重度） |
| `<id>_events.json` | 本地视频模式事件（`--video` 模式；含 targets 通知对象） |
| `cam_crowd_*_stick.png` | **脱敏火柴人视图**：黑底 + 关节点连线 + 匿名小人 + 过近红线 + 置信度条 |
| `events.json` | 所有事件（`camera_id / type / level / level_text / message / score / data / targets`） |
| `demo_dwell.json` | 防抖/冷却演示逐步结果（含 `confidence / raw_level / level`） |

## 本地视频输入（无实时流时）

没有实时视频流时，算法直接从 `algo/data/videos/` 下的本地视频逐帧读取（`cv2.VideoCapture`），
在基础视频上实时画人与人之间的距离、识别人头人身并计算置信度，返回 轻/中/重：

1. 把视频放进 `algo/data/videos/crowd/`（说明见该目录 `README.md`）。
2. 跑 `.venv/Scripts/python.exe -m algo.run_cli --video algo/data/videos/crowd/xxx.mp4`
   （或改 `config.yaml` 的 `cam_crowd_local.source` / `roi` 后 `--only cam_crowd_local`）。
3. 输出 `cam_video_local_annotated.mp4`（或 `cam_crowd_local_annotated.mp4`）与逐帧 `*_frames.json`；
   每帧结果里有 `level` / `level_text` / `level_brief`，即 正常 / 轻度(轻) / 中度(中) / 重度(重)。
4. 后端 `server.py` 的视频点位（`field-east`、`gym-east`、`cam_crowd_local`、`fire-sample`）首次被 `/status`、`/frame` 或 `/mjpeg` 访问时自动启动后台逐帧分析线程：读取视频（循环播放），每帧叠加检测框/骨架/距离连线并编码为 JPEG；前端 `<img src="/api/crowd/cameras/field-east/mjpeg">` 持续取最新画面，`/status` 返回同一份最新检测结果。`cam_crowd_local` 也可用 `POST /analyze` 单步取帧。

### 人员密集演示模式（normal / crush）

实时点位 `field-east`（操场西看台 · 东）和 `gym-east`（体育馆门口 · 东）默认都在放 `crowd_gym_normal.mp4`（人少 -> 正常，不预警，检测 `conf` 设 0.55 避免远处低把握误检凑成过近）；
前端点「模拟识别事件 · 人员踩踏」选中某一具体场景/方位后，前端调用
`PUT /api/crowd/cameras/<id>/scenario {"mode":"crush"}`，后端按 `config.yaml` 的 `crowd_modes` 把该点位切到对应密集视频（不选时切回 `normal`）：

| 模式 / 点位 | 视频（`algo/data/videos/crowd/`） | 检测 conf | 默认参数下效果 |
|---|---|---|---|
| normal（所有实时点位） | `crowd_gym_normal.mp4` | 0.55 | 正常，不预警 |
| crush · `field-east` | `crowd_playground_2.mp4` | 0.06 | 中度（置信度约 0.6~0.75，通知学校领导） |
| crush · `gym-east` | `crowd_gym_indoor.mp4` | 0.06 | 重度（置信度约 0.85~0.97，通知学校领导 + 120） |
| crush · 其他实时点位（占位） | `crowd_playground.mp4` | 0.06 | 轻/中度 |

换视频只改 `crowd_modes.crush.place_sources` / `camera_sources` 里的文件名即可。
前端非实时点位（模拟事件弹层的对照画面）用 `public/footage/crowd_indoor.mp4`（原 `itaewon-crowd.gif` 已删除）；
`crowd_1.mp4` / `crowd_2.mp4` 仍可用 `--video` 或 `cam_crowd_local` 离线演示满载人群（重度）。
另外 `crowd_demo.webm`（复制自 `samples/crowd_festival.webm`，竖屏 720×1280，30fps，约 10.8s）：逐帧跑完 323 帧，峰值置信度 0.857（19 人中 15 人过近）→ 重度；分布：正常 171 帧 / 轻度 76 帧 / 中度 74 帧 / 重度 2 帧，触发 25 条事件。

## 人员密集判定（crowding.py）

**不再用“画面总人数 > 阈值”**：总人数多但均匀分散不算密集。真实监控是固定机位拍固定 ROI 的实时视频流，判定看的是**局部过近距离的人太多**：

1. 只取**落脚点落在 ROI 内**的人（YOLO person 检测框底边中点）。
2. 落脚点换算为地面米制坐标：
   - 有点位 `crowding.homography`（3×3 单应矩阵，像素→米）时用 `cv2.perspectiveTransform`；
   - 未标定时按每个人检测框宽 ≈ 肩宽 `shoulder_width_m`（0.45m）估算像素-米比例（也可 `scale_mode: height` 用框高≈身高 1.65m）。
3. 两两计算距离，`dist <= close_distance_m`（默认 0.6m）记为一对“过近”。
4. 统计量：
   - `close_persons`：至少有一个过近邻居的人数；`close_ratio = close_persons / count`
   - `max_cluster`：按过近关系用并查集连片，最大连片人数
   - `peak_local_density`：以每个人为圆心、`local_radius_m`（1.2m）内邻居数 / πr² 的峰值（人/m²）
   - `median_nn_m / min_nn_m`：最近邻距离中位数/最小值
5. **置信度（0~1）**：

   ```
   gate  = clip(close_persons / min_close_persons)       # 过近人数太少 -> 0
   score = (0.30*clip(close_persons/ref_close_persons)
          + 0.20*close_ratio
          + 0.20*clip(max_cluster/ref_cluster)
          + 0.30*clip(peak_local_density/ref_local_density)) / 1.0
   confidence = clip(gate * score)
   ```

6. **分级**：`confidence >= heavy(0.80)` 重度 / `>= medium(0.55)` 中度 / `>= light(0.35)` 轻度 / 否则正常。返回给前端：`level`（`none/light/medium/heavy`）、`level_text`（`正常 / 轻度人员密集 / 中度人员密集 / 重度人员密集`）、`level_brief`（`正常/轻度/中度/重度`）、`confidence` 与各分项 `scores`。
7. **防抖 / 冷却**：同等级连续 `dwell_frames` 帧才确认；同等级持续每 `cooldown_sec` 重复上报一次，等级变化立即上报。

### 参考阈值（调研得到的公开常用量级，作为默认值依据）

| 人群密度 | 状态 |
|---|---|
| < 2 人/m² | 可自由活动、基本不拥挤 |
| 3~4 人/m² | 行动略受限，尚不易摔倒 |
| 4~5 人/m² | 行动明显受限，压力可致多米诺式摔倒，接近踩踏临界（约 4 人/m² 出现危险涡流） |
| 5 人/m² | 移动基本受阻 |
| 接近 9 人/m² | 自身压力可造成压迫性窒息 |

成年人站立占地约 30cm×60cm。4~5 人/m² 约对应人与人中心间距 `sqrt(1/4.5) ≈ 0.47m`，所以默认 `close_distance_m = 0.6m`（含肩宽余量）、`ref_local_density = 4.0 人/m²`。这些均可在 `config.yaml` 或前端滑块覆盖。

## 阈值缓存与后端 API（server.py）

- 后端内存缓存 `ThresholdCache` 按 `camera_id` 保存前端调整过的覆盖项，并持久化到 `algo/data/outputs/thresholds_cache.json`（重启后仍在）；`run_cli` 也会读这个文件。
- `CrowdDetector` 通过 `threshold_provider = cache.get` 在**每一帧**读取缓存，前端改完滑块后下一帧即生效，无需重启。

| 方法 | 路径 | 作用 |
|---|---|---|
| GET | `/api/health` | 健康检查 |
| GET | `/api/crowd/cameras` | 点位列表 + 最近状态 |
| GET | `/api/crowd/cameras/{id}/thresholds` | 当前生效阈值（`confidence_thresholds`、`crowding`）+ `overrides` + `defaults` |
| PUT | `/api/crowd/cameras/{id}/thresholds` | **前端滑块调用**：写入缓存。支持 `{"confidence_thresholds":{"light":..,"medium":..,"heavy":..}}`、`{"light":..,"medium":..,"heavy":..}`、`{"crowding":{"close_distance_m":..,...}}`、`{"dwell_frames":..}` 等；非法值返回 400（如 `light <= medium <= heavy` 不满足） |
| POST | `/api/crowd/cameras/{id}/thresholds/reset` | 清除该点位覆盖，恢复默认 |
| GET | `/api/crowd/cameras/{id}/status` | 最近一次结果：`confidence / level / level_text / level_brief / level_short / grade / count / people / has_alert / spread_m / targets / notify / thresholds / started_at / updated_at / frames / events`；视频点位首次访问会自动启动后台逐帧分析线程 |
| POST | `/api/crowd/cameras/{id}/analyze` | 立即对 source 跑一次（图或视频下一帧）；视频点位已有后台线程时直接返回最新结果 |
| GET | `/api/crowd/cameras/{id}/mjpeg?fps=10` | **前端监控画面**：实时识别视频流（原视频帧 + 检测框/骨架/人头/距离连线 + 顶部信息条），`multipart/x-mixed-replace`，浏览器 `<img src>` 直接播放 |
| GET | `/api/crowd/cameras/{id}/frame` | 最新一帧叠加画面 JPEG（底部缩略图、MJPEG 兜底） |
| GET | `/api/crowd/stream/{id}?count=&interval=` | 连续返回 NDJSON 帧结果 |
| GET | `/api/crowd/cameras/{id}/stick` | 最近一次脱敏火柴人 PNG |
| GET | `/api/events?limit=` | 最近事件（含 `targets` 通知对象） |
| WS | `/api/crowd/ws/{id}?interval=1.0` | WebSocket 实时推送 |

示例（前端滑块改阈值）：

```bash
curl -X PUT http://127.0.0.1:8765/api/crowd/cameras/cam_crowd_vernazza/thresholds \
  -H "Content-Type: application/json" \
  -d '{"confidence_thresholds":{"light":0.3,"medium":0.45,"heavy":0.6}}'
curl -X PUT ... -d '{"crowding":{"close_distance_m":0.5,"min_close_persons":6}}'
```

也可在代码里直接覆盖配置（CLI 场景）：`apply_slider_overrides(config, camera_id, {"confidence_thresholds": {...}})`。

## 已验证结果（当前样例，默认参数）

| 点位 | 画面 | 人数 | 过近人数(≤0.6m) | 最大连片 | 置信度 | 等级 | 通知对象 |
|---|---|---|---|---|---|---|---|
| `cam_crowd_vernazza` | 广场密集人群（上方视角） | 40 | 32 | 8 | 0.719 | **中度 medium** | 校领导 |
| `cam_crowd_swindon` | 街道中等人群（斜上方视角） | 33 | 21 | 11 | 0.743 | **中度 medium** | 校领导 |

- 合成数据验证：均匀分散的 40/60/90 人（间距 1.9/1.15/0.9m）→ 置信度 0、正常；小团 7 人 → 轻度（~0.51）、12 人 → 中度（~0.79）、20 人 → 重度（~0.94）。
- 默认参数下两个真实样例都是中度；如需区分，可按现场标定 `homography` / `shoulder_width_m`，或由前端滑块调 `confidence_thresholds`（例如把 heavy 降到 0.7 则 vernazza 变重度）、`close_distance_m`。
- 防抖演示（`dwell_frames=2`）验证：轻级第 2 帧确认上报 → 保安；同级 5s 冷却不重复、超时重复；升中级重新计数 → 校领导；骤降正常清除；回到原级再次确认；重级 → 校领导+120。

## 接入真实监控要做的事

1. 在 `config.yaml` 增加点位：`type: crowd`，`source` 改为 RTSP/本地视频路径（视频流逐帧调 `process` 即可，无需抽帧）。
2. **标定 ROI**：只统计落脚点落在 ROI 内的人。
3. **标定 `homography`**（推荐）：在画面中选 ≥4 个已知地面坐标点求像素→米单应矩阵，填入点位 `crowding.homography`；没有条件时用 `shoulder_width_m` 估算，按现场效果微调。
4. 按误报调 `conf`（远景小目标 0.15）、`imgsz`（1280）、`dwell_frames`（视频建议 2~5）、`cooldown_sec`；`area_m2` 仅用于展示整幅平均密度，不参与判定。

## 保安在岗 / 偷懒（guard_detector.py）—— 待值班室视频接入

翻墙攀爬检测已删除，改为检查安保在不在岗、在不在偷懒（玩手机 / 打瞌睡），与前端 `guard` 对齐：

- `type: guard` 点位，姿态模型 `yolo11n-pose.pt` + 跟踪，`post_roi` 标定岗位区域；判定三种行为：
  - `absent` 不在岗：岗位区域连续 `absent_sec` 秒没人；
  - `phone` 玩手机：岗位内有人，持续低头且手举在胸前/脸前超过 `phone_sec` 秒；
  - `dozing` 打瞌睡：岗位内有人，持续低头且身体几乎不动超过 `dozing_sec` 秒；
- 置信度随持续时间上升（刚到门槛约 0.40，持续 2 倍门槛约 0.90），按 `confidence_thresholds` 分 轻/中/重，通知对象沿用 `rules.py`；
- 事件 `type="guard"`；`/status` 里带回前端字段：`guard` 只有 `absent` / `phone`（打瞌睡归到 `phone`，具体原因在 `behavior` 和 `guard_label`：不在岗 / 玩手机 / 打瞌睡），`duration_sec` 为持续秒数；
- 当前 `config.yaml` 的 `gate-south` 段整体注释占位（仓库里还没有值班室监控视频，放入 `algo/data/videos/guard/` 后取消注释、标定 `post_roi` 即可），`guard_detector.py` 已用合成关键点测过状态机（不在岗 / 玩手机 / 打瞌睡 / 正常切换）；
- `render_overlay` 输出带岗位区域框、骨架、行为标签和顶部信息条的标注画面，可直接作为 `GET /mjpeg` 画面。

## 火情（占位）

`config.yaml` 中 `cam_fire_gate` 为注释占位，后续单独实现（红外温度 / 火焰检测 + 分级）。

## 后续前端对接要点

- 前端已通过 `src/duty/api.ts` 接入：
  - 实时点位 `field-east`（操场西看台 · 东）/ `gym-east`（体育馆门口 · 东）默认播放 `crowd_gym_normal.mp4`（正常不预警）；前端在「模拟识别事件 · 人员踩踏」选中该点位时调用 `PUT /scenario {"mode":"crush"}` 切到密集视频，结束/改选时切回 `normal`，详见上方“人员密集演示模式”；每 800ms 轮询 `GET /status`，映射为后端等级/置信度/人数/通知对象 → 地图预警标记与事件卡；
  - 点击这两路摄像头（缩略图或地图圆点）在现有监控弹层里播放 `GET /mjpeg` 带检测框/距离连线的动态画面，缩略图用 `GET /frame`；
  - 「通知门槛」弹层首次打开时用后端阈值/通知对象初始化，拖动滑块或勾选通知对象后 `PUT /thresholds` 写回两个实时点位（前端「中」→ `medium`、前端「重」→ `heavy`，`light` 取 `min(0.35, medium)`；通知对象按 `轻/中/重` 同步）；
  - 开发环境由 `vite.config.ts` 的 `/api` 代理转发到 `http://127.0.0.1:8765`（可用环境变量 `ALGO_API` 覆盖）；也可用 `VITE_ALGO_API` 直连（后端已开 CORS）。
- 通知对象：`NotificationRules(config).targets(level)`（已附在事件与 `/status` 的 `targets` 里）：`light → 保安`、`medium → 学校领导`、`heavy → 学校领导 + 120`（配置里的 `校领导` 自动归一为前端的 `学校领导`）。
- 本地视频点位 `cam_crowd_local` 已接入配置；`GET /stick` 仍返回脱敏火柴人图，标注视频也可由 `run_cli` 离线生成。
- 合成数据 / 合成视频的 `spread_m`（最大连片人群的空间半径，米）随 `/status` 返回，前端地图圈定事件范围用。
