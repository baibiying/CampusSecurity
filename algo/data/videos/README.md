# 本地视频目录（输入素材放这里）

没有实时视频流时，算法直接从这里的本地视频逐帧读取（`cv2.VideoCapture`），
在基础视频上实时画人与人间距、识别头/身、计算置信度并返回 轻/中/重。

```
algo/data/videos/
├── crowd/   人群密集 / 踩踏类视频（固定机位上方或斜上方视角）
├── climb/   翻墙 / 攀爬类视频（必须是第三视角、能看到完整墙体和人体全身）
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
- `crowd/crowd_1.mp4`（2032×1080，30fps，208 帧）对应前端 **操场西看台 · 东**（`field-east`），
  `crowd/crowd_2.mp4`（2032×1080，30fps，133 帧）对应 **体育馆门口 · 东**（`gym-east`），
  两个点位已在 `algo/config.yaml` 中配置（`imgsz: 1920`、`conf: 0.10`、`pose_conf: 0.12`，提高模糊/低帧视频的召回）。
- 视频体积小，随仓库一起提交（`.gitignore` 不再忽略 `algo/data/videos/` 下的视频）。
