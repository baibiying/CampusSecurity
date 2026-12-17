"""命令行运行器：按配置跑所有监控点位，输出脱敏画面 + 事件 JSON。

用法（在项目根目录）：
    .venv/Scripts/python.exe -m algo.run_cli                 # 跑全部已是有效类型的点位
    .venv/Scripts/python.exe -m algo.run_cli --only cam_crowd_vernazza
    .venv/Scripts/python.exe -m algo.run_cli --demo          # 额外跑防抖/置信度分级演示（不依赖模型）
    .venv/Scripts/python.exe -m algo.run_cli --close 0.5     # 临时覆盖 close_distance_m（演示用）

输出（默认 algo/data/outputs/）：
    <cam_id>_stick.png      脱敏火柴人视图（人群密集/踩踏）
    events.json             所有事件（含通知对象 targets、置信度、等级）
    demo_dwell.json         置信度防抖/分级演示逐步结果
    thresholds_cache.json   后端阈值缓存（由 server.py 写入，前端滑块修改后生效）

判定逻辑（algo/crowding.py）：
    人与人距离 <= close_distance_m 的人记为“过近”，统计过近人数/占比/最大连片/
    峰值局部密度 -> 0~1 踩踏风险置信度 -> 按 confidence_thresholds 分 轻度/中度/重度
    人员密集。不是用“整幅画面总人数 > N”判定。
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import cv2

from .common import Event, load_config, resolve_path
from .crowd_detector import CrowdDetector
from .crowding import LEVEL_BRIEF, LEVEL_TEXT
from .rules import NotificationRules


def _load_detector(cam: dict, config: dict, shared: dict):
    ctype = cam.get("type")
    if ctype == "crowd":
        return CrowdDetector(cam, config, shared)
    if ctype == "guard":
        from .guard_detector import GuardDetector
        return GuardDetector(cam, config, shared)
    return None


def _targets_text(notify: NotificationRules, level: str) -> str:
    return "+".join(notify.targets(level)) or "-"


def run_image_detector(det, cam: dict, config: dict, notify: NotificationRules, out_dir: Path):
    src = resolve_path(cam["source"])
    if not src.exists():
        print(f"[skip] {cam['id']}: source not found: {src}")
        return []
    frame = cv2.imread(str(src))
    if frame is None:
        print(f"[skip] {cam['id']}: cannot decode image: {src}")
        return []
    t0 = time.time()
    result, events = det.process(frame, 0, timestamp=time.time())
    elapsed = time.time() - t0
    out_dir.mkdir(parents=True, exist_ok=True)
    out_img = out_dir / f"{cam['id']}_stick.png"
    cv2.imwrite(str(out_img), det.render(frame, result))
    lv = result.get("raw_level", result.get("level"))
    print(f"[ok]   {cam['id']}: 人数={result.get('count')} 过近={result.get('close_persons')} "
          f"置信度={result.get('confidence')} 等级={LEVEL_TEXT.get(lv, lv)}({lv}) [{elapsed:.1f}s] -> {out_img.name}")
    return events


def _open_writer(path: Path, fps: float, size: tuple[int, int]) -> cv2.VideoWriter:
    """优先 mp4v（OpenCV 自带、浏览器可播放）/ VP90（webm），打不开再退回其他。"""
    ext = path.suffix.lower()
    candidates = ["mp4v", "avc1", "H264"] if ext == ".mp4" else ["VP90", "VP80", "mp4v"]
    for fourcc in candidates:
        w = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*fourcc), fps, size)
        if w.isOpened():
            return w
    return cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), fps, size)


def run_video_detector(det, cam: dict, config: dict, notify: NotificationRules, out_dir: Path,
                       annotated: bool = False):
    """按 stride 抽帧处理视频/摄像头流（source 可为本地视频或 RTSP/摄像头编号）。

    annotated=True 时（本地视频演示）：在原始视频帧上实时画人与人距离/头身/骨架，
    逐帧输出标注视频 <id>_annotated.mp4 与 <id>_frames.json（每帧含置信度与 轻/中/重）。
    非 crowd 检测器或未要求 annotated 时只保存最后一帧 <id>_last.png。
    """
    source = cam["source"]
    src_path = resolve_path(source)
    cap = cv2.VideoCapture(str(src_path)) if not str(source).isdigit() else cv2.VideoCapture(int(source))
    if not cap.isOpened():
        print(f"[skip] {cam['id']}: cannot open video: {src_path}")
        return []
    stride = max(1, int(cam.get("stride", 1)))
    fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    out_w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
    out_h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
    out_dir.mkdir(parents=True, exist_ok=True)
    events: list[Event] = []
    frames_log: list[dict] = []
    writer = None
    idx = 0
    last_rendered = None
    last_result = None
    writer_path = out_dir / f"{cam['id']}_annotated.mp4"
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        if idx % stride == 0:
            ts = idx / fps
            result, evs = det.process(frame, idx, timestamp=ts)
            events.extend(evs)
            last_result = result
            if annotated and hasattr(det, "render_overlay"):
                last_rendered = det.render_overlay(frame, result)
                if writer is None:
                    h, w = last_rendered.shape[:2]
                    writer = _open_writer(writer_path, fps / stride, (w, h))
                writer.write(last_rendered)
                lv = result.get("raw_level", result.get("level"))
                frames_log.append({
                    "frame_idx": idx, "timestamp": round(ts, 3),
                    "count": result.get("count"),
                    "close_persons": result.get("close_persons"),
                    "close_pairs": result.get("close_pairs"),
                    "max_cluster": result.get("max_cluster"),
                    "peak_local_density": result.get("peak_local_density"),
                    "confidence": result.get("confidence"),
                    "level": result.get("level"),
                    "raw_level": lv,
                    "level_brief": LEVEL_BRIEF.get(lv, lv),
                    "level_text": LEVEL_TEXT.get(lv, lv),
                    "level_short": {"none": "正常", "light": "轻", "medium": "中", "heavy": "重"}.get(lv, lv),
                    "events": [{"level": e.level, "message": e.message} for e in evs],
                })
            else:
                last_rendered = det.render(frame, result)
        idx += 1
    cap.release()
    if writer is not None:
        writer.release()
        log_path = out_dir / f"{cam['id']}_frames.json"
        log_path.write_text(json.dumps(frames_log, ensure_ascii=False, indent=2), encoding="utf-8")
        # 逐秒汇总（取 stride 后的帧）
        counts: dict[str, int] = {}
        for r in frames_log:
            counts[r["level_brief"]] = counts.get(r["level_brief"], 0) + 1
        peak = max(frames_log, key=lambda r: float(r.get("confidence") or 0.0)) if frames_log else {}
        print(f"[ok]   {cam['id']}: frames={idx} stride={stride} processed={len(frames_log)} "
              f"events={len(events)} 峰值置信度={peak.get('confidence')} "
              f"峰值等级={peak.get('level_brief')} 分布={counts}")
        print(f"       -> {writer_path.name} + {log_path.name}")
        if last_rendered is not None:
            cv2.imwrite(str(out_dir / f"{cam['id']}_last.png"), last_rendered)
        return events
    if last_rendered is not None:
        out_img = out_dir / f"{cam['id']}_last.png"
        cv2.imwrite(str(out_img), last_rendered)
        lv = (last_result or {}).get("raw_level", (last_result or {}).get("level"))
        print(f"[ok]   {cam['id']}: frames={idx} stride={stride} events={len(events)} "
              f"last_confidence={(last_result or {}).get('confidence')} 等级={LEVEL_TEXT.get(lv, lv)} -> {out_img.name}")
    return events


def run_video_file(path: str, config: dict, notify: NotificationRules, out_dir: Path,
                   close: float | None = None, only: str | None = None) -> int:
    """任意本地视频快速流程：不依赖 config.yaml 里的点位（自动整幅 ROI）。"""
    video = Path(path)
    if not video.is_absolute():
        video = Path.cwd() / video
    if not video.exists():
        print(f"[skip] video not found: {video}")
        return 1
    cap = cv2.VideoCapture(str(video))
    if not cap.isOpened():
        print(f"[skip] cannot open video: {video}")
        return 1
    w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 1280)
    h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 720)
    fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    cap.release()
    cam = {
        "id": "cam_video_local",
        "name": f"本地视频-{video.stem}",
        "type": "crowd",
        "source": str(video),
        "imgsz": int(config.get("video_defaults", {}).get("imgsz", 1280)),
        "conf": 0.15,
        "pose_conf": 0.15,
        "roi": [[0, 0], [w, 0], [w, h], [0, h]],
        "area_m2": 25.0,
        "dwell_frames": 2,
        "cooldown_sec": 5.0,
    }
    if close is not None:
        cam["crowding"] = {"close_distance_m": close}
    det = CrowdDetector(cam, config, shared_models={})
    # 读取后端阈值缓存（若前端/后端改过阈值，命令行也生效）
    cache_path = out_dir / "thresholds_cache.json"
    if cache_path.exists():
        try:
            cache = json.loads(cache_path.read_text(encoding="utf-8"))
            if cache.get(cam["id"]):
                det.threshold_provider = lambda cid, _c=cache: _c.get(cid)
        except Exception:  # noqa: BLE001
            pass
    print(f"== 本地视频模式: {video} ({w}x{h}, {fps:.1f}fps) ==")
    events = run_video_detector(det, cam, config, notify, out_dir, annotated=True)
    if events:
        all_ev = []
        for ev in events:
            d = ev.to_dict()
            d["targets"] = notify.targets(ev.level)
            d["level_text"] = LEVEL_TEXT.get(ev.level, ev.level)
            d["level_brief"] = LEVEL_BRIEF.get(ev.level, ev.level)
            all_ev.append(d)
        (out_dir / f"{cam['id']}_events.json").write_text(
            json.dumps(all_ev, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"事件 {len(all_ev)} 条 -> {cam['id']}_events.json")
    return 0


def demo_dwell(config: dict, notify: NotificationRules | None = None) -> list[dict]:
    """不依赖 YOLO 的置信度分级 / 防抖 / 冷却演示：伪造行人落脚点（米制网格）。"""
    cam = {
        "id": "demo_dwell", "name": "人员密集置信度演示",
        "type": "crowd", "roi": [[0, 0], [1000, 0], [1000, 1000], [0, 1000]],
        "area_m2": 100.0, "dwell_frames": 2, "cooldown_sec": 5.0,
        "crowding": {"close_distance_m": 0.6, "shoulder_width_m": 0.45,
                     "homography": [[1 / 100.0, 0, 0], [0, 1 / 100.0, 0], [0, 0, 1]]},
        "confidence_thresholds": {"light": 0.35, "medium": 0.55, "heavy": 0.80},
    }
    det = CrowdDetector(cam, config, shared_models={"det": None, "pose": None})
    det._detect_persons = lambda frame: []          # type: ignore[assignment]
    det._pose_keypoints = lambda frame: []          # type: ignore[assignment]

    def grid_persons(n: int, spacing_m: float = 0.5, tight: int = 0) -> list[dict]:
        """n 个分散的人 + tight 个挤在一起的人（0.45m 间距），坐标已按 homography 转成米制。"""
        persons = []
        cols = 10
        for i in range(n):
            x = (i % cols) * 2.0 + 1.0
            y = (i // cols) * 2.0 + 1.0
            persons.append({"box": [x * 100 - 20, y * 100 - 60, x * 100 + 20, y * 100], "foot": [x * 100, y * 100], "conf": 0.9})
        for i in range(tight):
            x = 30.0 + (i % 4) * spacing_m
            y = 30.0 + (i // 4) * spacing_m
            persons.append({"box": [x * 100 - 20, y * 100 - 60, x * 100 + 20, y * 100], "foot": [x * 100, y * 100], "conf": 0.9})
        return persons

    script = [
        (0.0, 20, 0, "20人均匀分散(间距≈2m)：不过近，置信度=0，正常"),
        (1.0, 30, 4, "30+4人过近：过近人数太少(<5)，不报"),
        (2.0, 30, 4, "同上：确认状态仍为正常"),
        (3.0, 30, 7, "30+7人过近：轻度第1帧（dwell=1，未确认）"),
        (4.0, 30, 7, "30+7人过近：轻度第2帧（dwell=2，确认 → 轻度）"),
        (5.0, 30, 7, "同级持续，冷却内（<5s）不重复"),
        (9.0, 30, 7, "同级持续，超过 5s 冷却 → 重复报轻度"),
        (10.0, 30, 14, "30+14人过近：升到中度第1帧（重新计数）"),
        (11.0, 30, 14, "30+14人过近：中度第2帧 → 中度"),
        (12.0, 30, 0, "骤降到正常 → 清除 active"),
        (13.0, 30, 14, "回到中度第1帧（重新计数）"),
        (14.0, 30, 14, "回到中度第2帧 → 再次报中度"),
        (15.0, 30, 22, "30+22人过近：重度第1帧（重新计数）"),
        (16.0, 30, 22, "30+22人过近：重度第2帧 → 重度"),
    ]
    rows = []
    for ts, n, tight, desc in script:
        det._detect_persons = lambda frame, n=n, tight=tight: grid_persons(n, tight=tight)  # type: ignore[assignment]
        result, evs = det.process(None, 0, timestamp=ts)
        row = {
            "t": ts, "n": n, "tight": tight, "desc": desc,
            "close_persons": result["close_persons"], "close_ratio": result["close_ratio"],
            "max_cluster": result["max_cluster"], "peak_local_density": result["peak_local_density"],
            "confidence": result["confidence"], "raw_level": result["raw_level"],
            "level": result["level"], "level_text": result["level_text"],
            "dwell": result["dwell"],
            "events": [{"level": e.level, "targets": notify.targets(e.level) if notify else None} for e in evs],
        }
        rows.append(row)
        ev_txt = ", ".join(f"{e.level}->{_targets_text(notify, e.level) if notify else '-'}" for e in evs) or "-"
        print(f"  t={ts:>4.1f}s 分散{n:>2}+过近{tight:>2} 过近人数={result['close_persons']:>2} "
              f"连片={result['max_cluster']:>2} 置信度={result['confidence']:.2f} "
              f"raw={result['raw_level']:<6} dwell={result['dwell']} 确认={result['level']:<6} 事件={ev_txt}  {desc}")
    return rows


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="CampusSecurity algo runner")
    ap.add_argument("--config", default=None, help="config.yaml 路径（默认 algo/config.yaml）")
    ap.add_argument("--only", default=None, help="只跑指定 camera id")
    ap.add_argument("--demo", action="store_true", help="先跑置信度分级/防抖演示")
    ap.add_argument("--close", type=float, default=None, help="临时覆盖 close_distance_m（米）")
    ap.add_argument("--video", default=None, help="直接处理任意本地视频（自动整幅 ROI，输出标注视频+逐帧 JSON）")
    args = ap.parse_args(argv)

    config = load_config(args.config)
    if args.close is not None:
        for cam in config.get("cameras", []) or []:
            if cam.get("type") == "crowd":
                cam.setdefault("crowding", {})["close_distance_m"] = args.close
    notify = NotificationRules(config)
    out_dir = resolve_path(config.get("output", {}).get("dir", "data/outputs"))
    out_dir.mkdir(parents=True, exist_ok=True)

    if args.demo:
        print("== 人员密集置信度 / 防抖演示（homography=100px/m, dwell_frames=2）==")
        demo_rows = demo_dwell(config, notify)
        (out_dir / "demo_dwell.json").write_text(
            json.dumps(demo_rows, ensure_ascii=False, indent=2), encoding="utf-8")

    if args.video:
        return run_video_file(args.video, config, notify, out_dir, close=args.close, only=args.only)

    # 读取后端阈值缓存（若 server.py 写入过，前端滑块调整的值优先）
    cache_path = out_dir / "thresholds_cache.json"
    cache: dict = {}
    if cache_path.exists():
        try:
            cache = json.loads(cache_path.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            cache = {}

    shared: dict = {}
    all_events: list[dict] = []
    for cam in config.get("cameras", []) or []:
        if args.only and cam.get("id") != args.only:
            continue
        ctype = cam.get("type")
        if ctype not in ("crowd", "guard"):
            print(f"[skip] {cam.get('id')}: type '{ctype}' 尚未实现")
            continue
        det = _load_detector(cam, config, shared)
        if det is None:
            print(f"[skip] {cam.get('id')}: unsupported type '{ctype}'")
            continue
        if cache.get(cam.get("id")):
            det.threshold_provider = lambda cid, _c=cache: _c.get(cid)
        src = resolve_path(cam["source"])
        is_img = src.suffix.lower() in (".jpg", ".jpeg", ".png", ".bmp", ".webp")
        if ctype == "crowd":
            runner = run_image_detector if is_img else run_video_detector
            if not is_img:
                events = run_video_detector(det, cam, config, notify, out_dir, annotated=True)
            else:
                events = runner(det, cam, config, notify, out_dir)
        else:
            events = run_video_detector(det, cam, config, notify, out_dir)
        for ev in events:
            d = ev.to_dict()
            d["targets"] = notify.targets(ev.level)
            d["level_text"] = LEVEL_TEXT.get(ev.level, ev.level)
            d["level_brief"] = LEVEL_BRIEF.get(ev.level, ev.level)
            all_events.append(d)

    if all_events:
        ev_path = out_dir / "events.json"
        ev_path.write_text(json.dumps(all_events, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"\n事件 {len(all_events)} 条 -> {ev_path}")
        print("通知对象:", json.dumps(config.get("notify", {}), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
