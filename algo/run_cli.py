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
    if ctype == "climb":
        from .climb_detector import ClimbDetector
        return ClimbDetector(cam, config, shared)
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


def run_video_detector(det, cam: dict, config: dict, notify: NotificationRules, out_dir: Path):
    """按 stride 抽帧处理视频/摄像头流（source 可为本地视频或 RTSP/摄像头编号）。"""
    source = cam["source"]
    src_path = resolve_path(source)
    cap = cv2.VideoCapture(str(src_path)) if not str(source).isdigit() else cv2.VideoCapture(int(source))
    if not cap.isOpened():
        print(f"[skip] {cam['id']}: cannot open video: {src_path}")
        return []
    stride = max(1, int(cam.get("stride", 1)))
    fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    out_dir.mkdir(parents=True, exist_ok=True)
    events: list[Event] = []
    idx = 0
    last_rendered = None
    last_result = None
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        if idx % stride == 0:
            ts = idx / fps
            result, evs = det.process(frame, idx, timestamp=ts)
            events.extend(evs)
            last_result = result
            last_rendered = det.render(frame, result)
        idx += 1
    cap.release()
    if last_rendered is not None:
        out_img = out_dir / f"{cam['id']}_last.png"
        cv2.imwrite(str(out_img), last_rendered)
        lv = (last_result or {}).get("raw_level", (last_result or {}).get("level"))
        print(f"[ok]   {cam['id']}: frames={idx} stride={stride} events={len(events)} "
              f"last_confidence={(last_result or {}).get('confidence')} 等级={LEVEL_TEXT.get(lv, lv)} -> {out_img.name}")
    return events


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
        if ctype not in ("crowd", "climb"):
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
        else:
            runner = run_video_detector
        events = runner(det, cam, config, notify, out_dir)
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
