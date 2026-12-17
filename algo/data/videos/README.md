# 本地视频目录（输入素材放这里）

没有实时视频流时，算法直接从这里的本地视频逐帧读取（`cv2.VideoCapture`），
在基础视频上实时画人与人间距、识别头/身、计算置信度并返回 轻/中/重。

```
algo/data/videos/
├── crowd/   人群密集 / 踩踏类视频（固定机位上方或斜上方视角）
├── guard/   保安在岗 / 玩手机 / 打瞌睡（值班室/门岗监控，占位）
└── fire/    火焰 / 火情类视频
```

- 当前 `crowd/crowd_demo.webm` 是从 `algo/data/samples/crowd_festival.webm` 复制的演示底片
  （竖屏 720×1280，30fps，324 帧，约 10.8 秒），用来跑通流程。
- 你找到合适视频后：直接放进对应子目录，例如 `algo/data/videos/crowd/festival.mp4`，
  然后任选一种方式运行：

  ```bash
  # 方式 A：命令行临时指定任意视频（自动按整幅画面做 ROI，不挑分辨率）
  .venv/Scripts/python.exe -m algo.run_cli --video algo/data/videos/crowd/festival.mp4

  # 方式 B：改 algo/config.yaml 里 cam_crowd_local 的 source（并把 roi 改成该视频分辨率）
  .venv/Scripts/python.exe -m algo.run_cli --only cam_crowd_local
  ```

- 支持格式：`.mp4 / .webm / .avi / .mov / .mkv`（OpenCV 能解码即可）。
- 建议机位：固定机位、从上方或斜上方俯拍、能看清人脚位置/人与人之间的地面间距；
  画面越接近垂直俯拍，`shoulder_width_m` 估算的米制距离越准；
  有条件的可在 `config.yaml` 的 `crowding.homography` 填像素→米单应矩阵。
- 实时点位演示视频（都在 `crowd/`，名字对应位置写在 `algo/config.yaml` 的 `crowd_modes`）：
  - `crowd_gym_normal.mp4`（2032×1080，209 帧）：人少，**默认 normal 模式**所有实时点位都放它，正常不预警；
  - `crowd_playground_2.mp4`：操场西看台 · 东（`field-east`）人员密集时用；
  - `crowd_gym_indoor.mp4`：体育馆门口 · 东（`gym-east`）人员密集时用；
  - `crowd_playground.mp4`：其他点位人员密集时的默认视频；
  - `crowd_1.mp4` / `crowd_2.mp4`：满载人群（重度）演示备用，可用 `--video` 离线跑；
  - 前端模拟事件对照画面（不在这个目录）：`public/footage/crowd_indoor.mp4`（替代已删除的 `itaewon-crowd.gif`）。
- `guard/`：保安在岗 / 玩手机 / 打瞌睡视频占位，放入值班室监控视频后在 `config.yaml` 取消 `gate-south` 段注释并标定 `post_roi`。
- 视频体积小，随仓库一起提交（`.gitignore` 不再忽略 `algo/data/videos/` 下的视频）。
