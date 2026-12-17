# CampusSecurity 算法模块（algo/）

校园安防算法：**踩踏 / 人员密集**（按人与人距离 + 置信度分级，已可用，含后端 API）、**翻墙攀爬**（代码已写好，待第三视角数据集接入标定）、**火情**（占位）。
只依赖摄像头固定机位画面，不依赖前端；输出事件 JSON + 脱敏火柴人图供后端 / WebSocket 消费。

## 目录结构

```
algo/
├── config.yaml          # 点位配置：视频源、ROI、crowding 距离参数、confidence_thresholds、通知对象
├── crowding.py          # 人员密集核心：落脚点->米制坐标、两两距离、过近人数/连片/局部密度 -> 置信度
├── rules.py             # 置信度分级 level_from_confidence、校验、滑块覆盖 apply_slider_overrides、通知对象
├── crowd_detector.py    # 踩踏检测器：YOLO 行人 + 姿态 + crowding 判定 + 防抖/冷却 + 火柴人渲染
├── climb_detector.py    # 翻墙攀爬：姿态 + 跟踪 + 墙顶线几何 + 状态机（待数据集接入）
├── server.py            # FastAPI 后端：阈值缓存 + REST/WS 接口（前端滑块改阈值写缓存）
├── run_cli.py           # 命令行运行器：读配置/缓存 → 跑算法 → 输出脱敏图 + events.json
├── common.py            # 配置加载、Event 数据结构、中文绘制、ROI/墙线几何
├── models/              # yolo11n.pt（行人检测）、yolo11n-pose.pt（姿态），首次自动下载
└── data/
    ├── samples/         # 公开样例图/视频（仅跑通流程用，不含真实校园数据）
    ├── frames/          # 调试抽帧
    └── outputs/         # 运行产物（已 gitignore），含 thresholds_cache.json 阈值缓存
```

## 运行

环境：Python 3.11 + `.venv`（依赖见根目录 `requirements.txt`）。以下命令都在**项目根目录**执行：

```bash
# 跑 config.yaml 里全部 crowd 点位（当前 = 两个样例图），并读取 thresholds_cache.json 中的覆盖阈值
.venv/Scripts/python.exe -m algo.run_cli

# 只跑某个点位 / 临时覆盖“过近”距离
.venv/Scripts/python.exe -m algo.run_cli --only cam_crowd_vernazza --close 0.55

# 防抖/冷却/置信度分级演示（不加载模型，秒级完成）
.venv/Scripts/python.exe -m algo.run_cli --demo

# 启动后端 API（默认 http://127.0.0.1:8765）
.venv/Scripts/python.exe -m algo.server
```

产物在 `algo/data/outputs/`：

| 文件 | 内容 |
|---|---|
| `cam_crowd_*_stick.png` | **脱敏火柴人视图**：黑底 + 关节点连线 + 匿名小人 + 过近红线 + 置信度条 |
| `events.json` | 所有事件（`camera_id / type / level / level_text / message / score / data / targets`） |
| `demo_dwell.json` | 防抖/冷却演示逐步结果（含 `confidence / raw_level / level`） |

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
| GET | `/api/crowd/cameras/{id}/status` | 最近一次结果：`confidence / level / level_text / level_brief / thresholds / events` |
| POST | `/api/crowd/cameras/{id}/analyze` | 立即对 source 跑一次（图或视频下一帧） |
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

## 翻墙（climb_detector.py）—— 待第三视角数据集

- 用户已明确：**翻墙必须用固定机位第三视角监控**（能看到完整墙体线和人体全身），不用第一视角素材。
- 当前 `config.yaml` 里 `cam_climb_fence` 段整体注释占位，等数据集到位后填写：
  - `wall_line: [[x1, y1], [x2, y2]]` 墙顶线像素坐标（线上方 = 墙外/翻越后区域）
  - `near_band`（靠近距离，身高倍数）、`loiter_sec`（靠近停留触发轻级）、`hands_over_ratio`（手腕过线判定）、`confirm_frames`、`reset_after_sec`、`cooldown_sec`、`stride`
- 状态机：`normal → approach(轻) → climb(中) → vaulted(重)`，通知对象沿用 `rules.py`。
- `climb_detector.py` 代码已写完但**尚未在真实素材上验证**，数据集接入后需标定墙顶线并实测调参。

## 火情（占位）

`config.yaml` 中 `cam_fire_gate` 为注释占位，后续单独实现（红外温度 / 火焰检测 + 分级）。

## 后续前端对接要点

- 前端滑块初始化：`GET /thresholds` 拿 `confidence_thresholds` 与 `crowding` 当前值；拖动后 `PUT /thresholds`（或 `/reset`）写回缓存。
- 实时状态：`GET /status` 或 `WS /ws/{id}` 拿 `confidence / level / level_text / level_brief / thresholds`；脱敏图 `GET /stick`。
- 通知对象：`NotificationRules(config).targets(level)`（已附在事件 `targets` 里）：`light → 保安`、`medium → 校领导`、`heavy → 校领导 + 120`。
- 注意：`crowd_festival.webm` 是早期下载的可选样例，当前 YOLO 在该片上未检出目标，未接入配置，可忽略。
