"""后端服务：阈值缓存 + REST API（给前端读/改阈值、拿检测结果、看实时识别画面）。

职责（对应最新需求）：
1. 后端缓存里保存每个点位的阈值（前端滑块调整后写入缓存）；
2. 实时监控时，算法每帧从缓存读取阈值，计算 0~1 的踩踏风险置信度，
   按缓存中的分级阈值返回 轻度 / 中度 / 重度 人员密集；
3. 视频点位（如 field-east = 操场西看台·东、gym-east = 体育馆门口·东）由后台线程
   逐帧读取本地视频 → 检测/测距 → 在原视频上叠加检测框、骨架、人头、距离连线，
   前端用 MJPEG 直接播放带标注的动态画面，用 /status 轮询同一份最新结果驱动地图预警；
4. 对外暴露 REST 接口：
     GET    /api/health
     GET    /api/crowd/cameras
     GET    /api/crowd/cameras/{id}/thresholds        读当前阈值（含通知对象）
     PUT    /api/crowd/cameras/{id}/thresholds        改阈值/通知对象（前端滑块调用，写入缓存）
     POST   /api/crowd/cameras/{id}/thresholds/reset  恢复默认
     GET    /api/crowd/cameras/{id}/status            最近一次检测结果（含等级/置信度/通知对象）
     GET    /api/crowd/cameras/{id}/scenario          人员密集演示模式（normal / crush）与视频源
     PUT    /api/crowd/cameras/{id}/scenario          切换演示视频源（normal=crowd_gym_normal；crush=密集视频）
     POST   /api/crowd/cameras/{id}/analyze           立即对当前 source（图/视频）跑一次/取最新结果
     GET    /api/crowd/stream/{id}?interval=1         按帧返回检测结果（前端轮询用）
     GET    /api/crowd/cameras/{id}/stick             最近一次脱敏火柴人视图（PNG）
     GET    /api/crowd/cameras/{id}/mjpeg?fps=10      实时识别画面流（原视频+检测框/距离连线，MJPEG）
     GET    /api/crowd/cameras/{id}/frame             最新一帧叠加画面（JPEG，缩略图/兜底用）
     GET    /api/events                               最近事件（含通知对象）
     WS     /api/crowd/ws/{id}                        实时推送（可选）

运行（项目根目录）：
    .venv/Scripts/python.exe -m algo.server            # 默认 http://127.0.0.1:8765
"""

from __future__ import annotations

import asyncio
import json
import math
import random
import threading
import time
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response, StreamingResponse
from pydantic import BaseModel, Field

from .common import Event, load_config, resolve_path
from .crowd_detector import CrowdDetector
from .fire_detector import FireDetector
from .guard_detector import GUARD_CN, GUARD_FRONTEND, GuardDetector
from .crowding import (LEVEL_BRIEF, LEVEL_SHORT, LEVEL_TEXT, apply_camera_override,
                       merge_crowding, resolve_params, validate_crowding)
from .rules import (DEFAULT_CONFIDENCE_THRESHOLDS, LEVEL_ORDER,
                    NotificationRules, validate_confidence_thresholds)

IMAGE_EXTS = (".jpg", ".jpeg", ".png", ".bmp", ".webp")
DEFAULT_NOTIFY = {"light": ["保安"], "medium": ["学校领导"], "heavy": ["120"]}
NOTIFY_ALIAS = {"校领导": "学校领导"}
GRADE_TO_LEVEL = {"轻": "light", "中": "medium", "重": "heavy"}


def _norm_who(name: str) -> str:
    s = str(name).strip()
    return NOTIFY_ALIAS.get(s, s)


def _as_list(v: Any) -> list[str]:
    if v is None:
        return []
    if isinstance(v, str):
        return [_norm_who(v)] if v.strip() else []
    return [_norm_who(x) for x in v if str(x).strip()]


# ---------------------------------------------------------------------------
# 阈值缓存（后端内存缓存；可选持久化到 JSON 文件）
# ---------------------------------------------------------------------------


class ThresholdCache:
    """按 camera_id 缓存前端调整过的阈值覆盖项（overrides）。"""

    def __init__(self, persist_path: Path | None = None):
        self._store: dict[str, dict] = {}
        self._persist_path = persist_path
        if persist_path and persist_path.exists():
            try:
                self._store = json.loads(persist_path.read_text(encoding="utf-8"))
            except Exception:  # noqa: BLE001
                self._store = {}

    def get(self, camera_id: str) -> dict | None:
        return self._store.get(camera_id)

    def all(self) -> dict[str, dict]:
        return dict(self._store)

    def put(self, camera_id: str, overrides: dict) -> None:
        cur = self._store.setdefault(camera_id, {})
        for k, v in overrides.items():
            if k == "crowding" and isinstance(v, dict):
                cur.setdefault("crowding", {}).update(v)
            elif k == "confidence_thresholds" and isinstance(v, dict):
                cur.setdefault("confidence_thresholds", {}).update(v)
            elif k == "notify" and isinstance(v, dict):
                cur.setdefault("notify", {}).update(v)
            else:
                cur[k] = v
        self._save()

    def reset(self, camera_id: str) -> None:
        self._store.pop(camera_id, None)
        self._save()

    def _save(self) -> None:
        if self._persist_path:
            self._persist_path.parent.mkdir(parents=True, exist_ok=True)
            self._persist_path.write_text(
                json.dumps(self._store, ensure_ascii=False, indent=2), encoding="utf-8")


# ---------------------------------------------------------------------------
# 服务状态
# ---------------------------------------------------------------------------


class CameraState:
    def __init__(self, cam: dict, config: dict):
        self.cfg = cam
        self.id = cam["id"]
        self.last_result: dict | None = None
        self.last_events: list[dict] = []
        self.last_stick: bytes | None = None
        self.last_overlay: bytes | None = None          # 最新叠加画面 JPEG（含框/骨架/距离线）
        self.last_overlay_frame: np.ndarray | None = None
        self.last_overlay_ts: float = 0.0
        self.last_raw_frame: np.ndarray | None = None     # 最新原始帧（用于按需渲染脱敏火柴人）
        self.last_ts: float = 0.0
        self.frame_idx = 0
        # 持续预警统计：从等级变为非 none 开始计时/计帧，回到 none 清零
        self.alert_started_at: float = 0.0
        self.alert_frames: int = 0

    def snapshot(self) -> dict:
        r = self.last_result
        if not r:
            fire = self.cfg.get("type") == "fire"
            return {"camera_id": self.id, "type": self.cfg.get("type"), "level": "none", "raw_level": "none",
                    "level_text": "正常" if fire else LEVEL_TEXT["none"], "level_brief": LEVEL_BRIEF["none"],
                    "level_short": LEVEL_SHORT["none"], "confidence": 0.0, "count": 0,
                    "updated_at": 0.0, "started_at": 0.0, "frames": 0, "alert_frames": 0}
        keep = {k: v for k, v in r.items()
                if k not in ("persons", "close_pairs", "nn_pairs", "cluster_members", "clusters")}
        keep["updated_at"] = self.last_ts
        keep["started_at"] = self.alert_started_at or self.last_ts
        keep["frames"] = self.alert_frames
        keep["alert_frames"] = self.alert_frames
        return keep


class AppState:
    def __init__(self, config_path: str | Path | None = None):
        self.config_path = config_path
        self.config = load_config(config_path)
        self.cache_path = resolve_path(self.config.get("output", {}).get("dir", "data/outputs")) / "thresholds_cache.json"
        self.cache = ThresholdCache(self.cache_path)
        self.notify = NotificationRules(self.config)
        self.cameras: dict[str, CameraState] = {}
        self.detectors: dict[str, CrowdDetector] = {}
        self.shared_models: dict = {}
        self.events: list[dict] = []
        self.capture: dict[str, cv2.VideoCapture] = {}
        self._lock = asyncio.Lock()
        # 每个点位的后台逐帧分析线程（视频源）与互斥锁
        self.workers: dict[str, threading.Thread] = {}
        self.worker_stops: dict[str, threading.Event] = {}
        self._cam_locks: dict[str, threading.Lock] = {}
        self._det_lock = threading.Lock()
        self._worker_lock = threading.Lock()
        self._detector_mode: dict[str, str] = {}
        self._infer_lock = threading.Lock()      # 多路后台线程共用同一组 YOLO 模型，推理串行化
        self._stop_workers = threading.Event()
        # 演示模式：人员密集 normal / crush；安保 normal / absent / phone；火情 normal / 东east / 南south / 西west / 北north
        self.modes: dict[str, str] = {}
        # 人员密集 crush 模式下每个点位随机选中的视频（同一次切换内保持不变）
        self._chosen_sources: dict[str, str] = {}
        self._source_lock = threading.Lock()
        for cam in self.config.get("cameras", []) or []:
            if cam.get("type") in ("crowd", "fire", "guard"):
                self.cameras[cam["id"]] = CameraState(cam, self.config)

    def _get_cam(self, camera_id: str) -> dict:
        for cam in self.config.get("cameras", []) or []:
            if cam.get("id") == camera_id:
                return cam
        raise KeyError(camera_id)

    def _lock_for(self, camera_id: str) -> threading.Lock:
        if camera_id not in self._cam_locks:
            self._cam_locks[camera_id] = threading.Lock()
        return self._cam_locks[camera_id]

    def mode_of(self, camera_id: str) -> str:
        return self.modes.get(camera_id) or "normal"

    def _modes_table(self, cam: dict) -> tuple[str, dict]:
        """该点位类型对应的演示模式表：crowd 用 crowd_modes，guard 用 guard_modes，fire 用 fire_modes。"""
        ctype = cam.get("type")
        if ctype == "guard":
            return "guard", (self.config.get("guard_modes") or {})
        if ctype == "crowd":
            return "crowd", (self.config.get("crowd_modes") or {})
        if ctype == "fire":
            return "fire", (self.config.get("fire_modes") or {})
        return str(ctype or ""), {}

    def _pick_random_source(self, camera_id: str, options: list[str]) -> str:
        """按点位缓存随机选中的视频，避免 /status 轮询时每帧重新随机。"""
        with self._source_lock:
            chosen = self._chosen_sources.get(camera_id)
            if chosen not in options:
                chosen = random.choice(options)
                self._chosen_sources[camera_id] = chosen
            return chosen

    def _mode_override(self, camera_id: str, mode: str) -> dict:
        """按演示模式返回该点位的配置覆盖（source / conf / imgsz）。作用于 type: crowd / guard / fire 点位。"""
        cam = self._get_cam(camera_id)
        ctype, table = self._modes_table(cam)
        if ctype not in ("crowd", "guard", "fire"):
            return {}
        spec = table.get(mode) or {}
        out: dict[str, Any] = {}
        for k in ("source", "conf", "imgsz"):
            if k in spec and spec[k] is not None:
                out[k] = spec[k]
        if ctype == "crowd" and mode == "crush":
            place = cam.get("place") or camera_id.split("-")[0]
            cam_sources = spec.get("camera_sources") or {}
            place_sources = spec.get("place_sources") or {}
            if camera_id in cam_sources:
                out["source"] = cam_sources[camera_id]
                return out
            lists = spec.get("place_source_lists") or {}
            options = lists.get(place) or lists.get("default") or []
            options = [str(s) for s in options if s]
            if options:
                if mode == self.mode_of(camera_id):
                    out["source"] = self._pick_random_source(camera_id, options)
                else:
                    out["source"] = options[0]
                return out
            src = place_sources.get(place) or place_sources.get("default")
            if src:
                out["source"] = src
        return out

    def effective_cfg(self, camera_id: str) -> dict:
        cam = self._get_cam(camera_id)
        mode = self.mode_of(camera_id)
        base = {**cam, **self._mode_override(camera_id, mode)}
        base_crowding = merge_crowding(self.config.get("crowding_defaults"), base.get("crowding"))
        overrides = self.cache.get(camera_id) or {}
        merged = apply_camera_override({**base, "crowding": base_crowding,
                                        "confidence_thresholds": dict(self.config.get("confidence_thresholds") or {})},
                                       overrides)
        return merged

    # ---- 通知对象（可被阈值缓存里的 notify 覆盖） ----
    def notify_map(self, camera_id: str) -> dict[str, list[str]]:
        base = dict(DEFAULT_NOTIFY)
        cfg_notify = self.config.get("notify") or {}
        for lv in LEVEL_ORDER:
            if lv in cfg_notify:
                base[lv] = _as_list(cfg_notify.get(lv))
        ov = (self.cache.get(camera_id) or {}).get("notify")
        if isinstance(ov, dict):
            for k, v in ov.items():
                lv = GRADE_TO_LEVEL.get(k, k)
                if lv in LEVEL_ORDER and isinstance(v, (list, tuple)):
                    base[lv] = _as_list(v)
        return {lv: list(base.get(lv) or []) for lv in LEVEL_ORDER}

    def notify_frontend(self, camera_id: str) -> dict[str, list[str]]:
        m = self.notify_map(camera_id)
        return {"轻": m["light"], "中": m["medium"], "重": m["heavy"]}

    def targets_for(self, camera_id: str, level: str) -> list[str]:
        if level not in LEVEL_ORDER:
            return []
        return self.notify_map(camera_id).get(level, [])

    def thresholds_payload(self, camera_id: str) -> dict:
        """当前生效的阈值（默认 + 缓存覆盖）与默认值，供前端滑块展示。"""
        cam = self._get_cam(camera_id)
        base_crowding = merge_crowding(self.config.get("crowding_defaults"), cam.get("crowding"))
        default_conf = dict(DEFAULT_CONFIDENCE_THRESHOLDS)
        default_conf.update(self.config.get("confidence_thresholds") or {})
        default_conf.update(cam.get("confidence_thresholds") or {})
        overrides = self.cache.get(camera_id) or {}
        crowd, conf = resolve_params(base_crowding, default_conf, overrides)
        if cam.get("type") == "fire":
            confidence_overrides = overrides.get("confidence_thresholds", {})
            conf.update({k: float(v) for k, v in confidence_overrides.items() if k in LEVEL_ORDER})
        return {
            "camera_id": camera_id,
            "confidence_thresholds": conf,
            "crowding": {k: v for k, v in crowd.items() if k != "homography"},
            "notify": self.notify_frontend(camera_id),
            "overrides": overrides,
            "defaults": {"confidence_thresholds": default_conf, "crowding": base_crowding,
                         "notify": self.notify_frontend(camera_id)},
        }

    def detector(self, camera_id: str) -> CrowdDetector:
        mode = self.mode_of(camera_id)
        with self._det_lock:
            det = self.detectors.get(camera_id)
            if det is None or self._detector_mode.get(camera_id) != mode:
                merged = self.effective_cfg(camera_id)
                if merged.get("type") == "fire":
                    det = FireDetector(merged, self.config, threshold_provider=self.cache.get)
                elif merged.get("type") == "guard":
                    det = GuardDetector(merged, self.config, shared_models=self.shared_models,
                                        threshold_provider=self.cache.get)
                else:
                    det = CrowdDetector(merged, self.config,
                                        shared_models=self.shared_models,
                                        threshold_provider=self.cache.get)
                self.detectors[camera_id] = det
                self._detector_mode[camera_id] = mode
            return det

    def set_scenario(self, camera_id: str, mode: str) -> dict:
        """切换演示模式（crowd: normal / crush；guard: normal / absent / phone；fire: normal / east / south / west / north）：
        换视频源、清空旧的预警状态。"""
        mode = (mode or "normal").strip().lower()
        cam = self._get_cam(camera_id)
        ctype, table = self._modes_table(cam)
        if ctype not in ("crowd", "guard", "fire"):
            raise ValueError(f"scenario only applies to crowd/guard/fire cameras: {camera_id}")
        allowed = set(table.keys()) | {"normal"}
        if mode not in allowed:
            raise ValueError(f"unknown scenario: {mode} (allowed: {', '.join(sorted(allowed))})")
        with self._worker_lock:
            old = self.modes.get(camera_id, "normal")
            if old == mode:
                return self.scenario_payload(camera_id)
            self.modes[camera_id] = mode
            # 每次切换重新随机抽取该点位对应的演示视频
            with self._source_lock:
                self._chosen_sources.pop(camera_id, None)
            # 停掉旧的后台线程（别 kill，只置标志），等它退出后新线程按新源启动
            stop = self.worker_stops.pop(camera_id, None)
            if stop is not None:
                stop.set()
            th = self.workers.get(camera_id)
            if th is not None and th.is_alive():
                th.join(timeout=1.5)
            self.workers.pop(camera_id, None)
            cap = self.capture.pop(camera_id, None)
            if cap is not None:
                cap.release()
            with self._lock_for(camera_id):
                self.detectors.pop(camera_id, None)
                self._detector_mode.pop(camera_id, None)
                cs = self.cameras[camera_id]
                cs.last_result = None
                cs.last_overlay = None
                cs.last_raw_frame = None
                cs.last_stick = None
                cs.last_overlay_ts = 0.0
                cs.last_ts = 0.0
                cs.last_events = []
                cs.frame_idx = 0
                cs.alert_frames = 0
                cs.alert_started_at = 0.0
        return self.scenario_payload(camera_id)

    def scenario_payload(self, camera_id: str) -> dict:
        cam = self._get_cam(camera_id)
        mode = self.mode_of(camera_id)
        merged = self.effective_cfg(camera_id)
        _, table = self._modes_table(cam)
        modes = {}
        for name in table:
            ov = self._mode_override(camera_id, name)
            modes[name] = {"source": ov.get("source"), "conf": ov.get("conf"), "imgsz": ov.get("imgsz")}
        return {
            "camera_id": camera_id,
            "name": cam.get("name", camera_id),
            "mode": mode,
            "source": merged.get("source"),
            "conf": merged.get("conf"),
            "imgsz": merged.get("imgsz"),
            "modes": modes,
        }

    # ---- 分析 ----
    def analyze_frame(self, camera_id: str, frame: Any, timestamp: float | None = None,
                      render_stick: bool = True) -> tuple[dict, list[Event], bytes]:
        """对一帧跑检测（调用方需持有该点位的锁）。"""
        det = self.detector(camera_id)
        st = self.cameras[camera_id]
        ts = time.time() if timestamp is None else timestamp
        with self._infer_lock:
            result, events = det.process(frame, st.frame_idx, timestamp=ts)
        st.frame_idx += 1
        st.last_result = result
        st.last_ts = ts
        st.last_raw_frame = frame
        # 持续预警计时（按确认后的等级）
        if result.get("level", "none") != "none":
            if st.alert_frames == 0:
                st.alert_started_at = ts
            st.alert_frames += 1
        else:
            st.alert_frames = 0
            st.alert_started_at = 0.0
        if render_stick:
            stick = det.render(frame, result)
            ok, buf = cv2.imencode(".png", stick)
            if ok:
                st.last_stick = buf.tobytes()
        for ev in events:
            d = ev.to_dict()
            d["targets"] = self.targets_for(camera_id, ev.level)
            d["level_text"] = LEVEL_TEXT.get(ev.level, ev.level)
            d["level_brief"] = LEVEL_BRIEF.get(ev.level, ev.level)
            d["level_short"] = LEVEL_SHORT.get(ev.level, ev.level)
            st.last_events.append(d)
            self.events.append(d)
        if len(self.events) > 500:
            self.events = self.events[-500:]
        # 在 result 里带上当前等级的 targets 与中文等级（前端直接用）
        lv = result.get("level", "none")
        raw = result.get("raw_level", lv)
        result["targets"] = self.targets_for(camera_id, lv if lv != "none" else raw)
        if st.cfg.get("type") == "fire":
            result["type"] = "fire"
            result["has_alert"] = lv != "none"
            result["grade"] = {"light": "轻", "medium": "中", "heavy": "重"}.get(lv)
            result["count"] = 0
            result["people"] = 0
            result["spread_m"] = float(result.get("spread_ratio", 0.0))
        elif st.cfg.get("type") == "guard":
            result["type"] = "guard"
            result["guard"] = result.get("guard") if lv != "none" else None
            result["has_alert"] = lv != "none"
            result["grade"] = {"light": "轻", "medium": "中", "heavy": "重"}.get(lv)
            result["count"] = int(result.get("present", 0) or 0)
            result["people"] = int(result.get("present", 0) or 0)
            result["spread_m"] = 0.0
        result["level_text"] = LEVEL_TEXT.get(lv, lv)
        result["level_brief"] = LEVEL_BRIEF.get(lv, lv)
        result["level_short"] = LEVEL_SHORT.get(lv, lv)
        result["raw_level_text"] = LEVEL_TEXT.get(raw, raw)
        result["raw_level_brief"] = LEVEL_BRIEF.get(raw, raw)
        return result, events, st.last_stick or b""

    def _store_overlay(self, camera_id: str, frame: Any, result: dict) -> None:
        """把检测框/骨架/人头/距离线叠加到原视频帧并编码为 JPEG，存为最新画面。"""
        det = self.detectors.get(camera_id) or self.detector(camera_id)
        if not hasattr(det, "render_overlay"):
            return
        cam = self._get_cam(camera_id)
        width = int(cam.get("stream_width", self.config.get("stream_width", 1280)) or 0)
        quality = int(cam.get("stream_quality", self.config.get("stream_quality", 80)))
        try:
            overlay = det.render_overlay(frame, result)
        except Exception:  # noqa: BLE001
            return
        if width and overlay.shape[1] > width:
            h = int(round(overlay.shape[0] * width / overlay.shape[1] / 2.0) * 2)
            overlay = cv2.resize(overlay, (width, max(2, h)), interpolation=cv2.INTER_AREA)
        ok, buf = cv2.imencode(".jpg", overlay, [cv2.IMWRITE_JPEG_QUALITY, quality])
        if ok:
            st = self.cameras[camera_id]
            st.last_overlay = buf.tobytes()
            st.last_overlay_frame = overlay
            st.last_overlay_ts = time.time()

    def analyze_source_once(self, camera_id: str) -> dict:
        cam = self.effective_cfg(camera_id)
        worker = self.workers.get(camera_id)
        if worker is not None and worker.is_alive():
            # 后台线程已在持续逐帧分析：直接返回最新结果，不重复推进视频
            return self.cameras[camera_id].snapshot()
        src = resolve_path(cam["source"])
        if not src.exists():
            raise FileNotFoundError(str(src))
        if src.suffix.lower() in IMAGE_EXTS:
            frame = cv2.imread(str(src))
            if frame is None:
                raise ValueError(f"cannot decode image: {src}")
            with self._lock_for(camera_id):
                result, _, _ = self.analyze_frame(camera_id, frame, timestamp=time.time())
                self._store_overlay(camera_id, frame, result)
                return self.cameras[camera_id].snapshot()
        # 视频：读一帧（或按 capture 顺序读下一帧）
        with self._lock_for(camera_id):
            cap = self.capture.get(camera_id)
            if cap is None or not cap.isOpened():
                cap = cv2.VideoCapture(str(src))
                self.capture[camera_id] = cap
            ok, frame = cap.read()
            if not ok:
                cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                ok, frame = cap.read()
            if not ok:
                raise ValueError(f"cannot read video frame: {src}")
            result, _, _ = self.analyze_frame(camera_id, frame, timestamp=time.time())
            self._store_overlay(camera_id, frame, result)
            return self.cameras[camera_id].snapshot()

    # ---- 视频点位后台逐帧线程（MJPEG 画面与地图预警共用同一份结果） ----
    def ensure_worker(self, camera_id: str) -> bool:
        """启动该视频点位的后台逐帧分析线程；图片点位/源文件不存在返回 False。"""
        cam = self.effective_cfg(camera_id)
        src = resolve_path(cam["source"])
        if src.suffix.lower() in IMAGE_EXTS or not src.is_file():
            return False
        with self._worker_lock:
            th = self.workers.get(camera_id)
            if th is not None and th.is_alive():
                return True
            stop = threading.Event()
            self.worker_stops[camera_id] = stop
            th = threading.Thread(target=self._worker_loop, args=(camera_id, stop),
                                  daemon=True, name=f"cam-{camera_id}")
            self.workers[camera_id] = th
            th.start()
            return True

    def _worker_loop(self, camera_id: str, stop: threading.Event | None = None) -> None:
        cam = self.effective_cfg(camera_id)
        src = resolve_path(cam["source"])
        stop = stop or self._stop_workers
        stride = max(1, int(cam.get("stride", 1)))
        fps = float(cam.get("stream_fps", self.config.get("stream_fps", 10.0)) or 10.0)
        fps = max(1.0, min(30.0, fps))
        interval = 1.0 / fps
        cap = cv2.VideoCapture(str(src))
        step = 0
        try:
            while not stop.is_set() and not self._stop_workers.is_set():
                t0 = time.time()
                if not cap.isOpened():
                    stop.wait(0.5)
                    cap = cv2.VideoCapture(str(src))
                    continue
                ok, frame = cap.read()
                if not ok:
                    cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                    continue
                step += 1
                if stride > 1 and step % stride != 0:
                    continue
                with self._lock_for(camera_id):
                    if stop.is_set() or self._stop_workers.is_set():
                        break
                    result, _, _ = self.analyze_frame(camera_id, frame, timestamp=time.time(),
                                                      render_stick=False)
                    self._store_overlay(camera_id, frame, result)
                wait = interval - (time.time() - t0)
                if wait > 0:
                    stop.wait(wait)
        finally:
            cap.release()

    def decorate_snapshot(self, camera_id: str, snap: dict | None = None) -> dict:
        """给 snapshot 补齐前端预警直接要用的字段（等级简称/人数/通知对象/持续帧数等）。"""
        cs = self.cameras[camera_id]
        snap = cs.snapshot() if snap is None else dict(snap)
        level = str(snap.get("level", "none"))
        raw = str(snap.get("raw_level", level))
        snap["thresholds"] = self.thresholds_payload(camera_id)["confidence_thresholds"]
        is_fire = cs.cfg.get("type") == "fire"
        if is_fire:
            snap["type"] = "fire"
            snap["frame_width"] = int(cs.last_raw_frame.shape[1]) if cs.last_raw_frame is not None else 0
            snap["frame_height"] = int(cs.last_raw_frame.shape[0]) if cs.last_raw_frame is not None else 0
            snap["level_text"] = {"none": "正常", "light": "轻度火情", "medium": "中度火情", "heavy": "重度火情"}.get(level, level)
            snap["has_alert"] = level != "none"
            snap["grade"] = {"light": "轻", "medium": "中", "heavy": "重"}.get(level)
            snap["spread_m"] = float(snap.get("spread_ratio", 0.0))
        snap["notify"] = self.notify_frontend(camera_id)
        is_guard = cs.cfg.get("type") == "guard"
        if is_guard:
            behavior = snap.get("behavior") or snap.get("guard") or "normal"
            snap["type"] = "guard"
            snap["guard"] = GUARD_FRONTEND.get(behavior, behavior) if behavior != "normal" else None
            snap["behavior"] = behavior
            snap["guard_label"] = GUARD_CN.get(behavior, behavior)
            if "duration_sec" not in snap:
                snap["duration_sec"] = 0.0
        snap["level_text"] = ({"none": "正常", "light": "轻度火情", "medium": "中度火情", "heavy": "重度火情"}.get(level, level)
                               if is_fire else {"none": "正常", "light": "轻度安保异常", "medium": "中度安保异常",
                                                "heavy": "重度安保异常"}.get(level, level) if is_guard
                               else LEVEL_TEXT.get(level, level))
        snap["level_brief"] = LEVEL_BRIEF.get(level, level)
        snap["level_short"] = LEVEL_SHORT.get(level, level)
        snap["raw_level_text"] = LEVEL_TEXT.get(raw, raw)
        snap["raw_level_brief"] = LEVEL_BRIEF.get(raw, raw)
        snap["has_alert"] = level != "none"
        snap["grade"] = ({"light": "轻", "medium": "中", "heavy": "重"}.get(level)
                         if is_fire else LEVEL_SHORT.get(level))
        snap["people"] = int(snap.get("count", 0) or 0)
        snap["targets"] = self.targets_for(camera_id, level)
        snap["mode"] = self.mode_of(camera_id)
        snap["source"] = self.effective_cfg(camera_id).get("source")
        # 事件摘要（去掉逐人框等大字段，避免 /status 轮询包过大）
        snap["events"] = [
            {k: ev.get(k) for k in ("camera_id", "camera_name", "type", "level", "level_text",
                                    "level_brief", "level_short", "message", "timestamp",
                                    "frame_idx", "score", "targets")}
            for ev in cs.last_events[-5:]
        ]
        return snap

    def release(self) -> None:
        self._stop_workers.set()
        for stop in self.worker_stops.values():
            stop.set()
        for th in self.workers.values():
            th.join(timeout=1.0)
        self.workers.clear()
        self.worker_stops.clear()
        for cap in self.capture.values():
            cap.release()
        self.capture.clear()


# 模块级状态（uvicorn 单进程）
_STATE: AppState | None = None


def get_state() -> AppState:
    global _STATE
    if _STATE is None:
        _STATE = AppState()
    return _STATE


# ---------------------------------------------------------------------------
# FastAPI 应用
# ---------------------------------------------------------------------------

app = FastAPI(title="CampusSecurity Crowd API", version="0.3.0")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_credentials=False,
                   allow_methods=["*"], allow_headers=["*"])


class ThresholdUpdate(BaseModel):
    confidence_thresholds: dict[str, float] | None = Field(default=None)
    crowding: dict[str, Any] | None = Field(default=None)
    notify: dict[str, list[str]] | None = Field(default=None)
    # 兼容直接传 {"light":0.3,"medium":0.5,"heavy":0.8}
    light: float | None = None
    medium: float | None = None
    heavy: float | None = None
    # 帧防抖等可选覆盖
    dwell_frames: int | None = None
    cooldown_sec: float | None = None
    conf: float | None = None
    pose_conf: float | None = None

    def to_overrides(self) -> dict:
        ov: dict = {}
        if self.confidence_thresholds:
            ov["confidence_thresholds"] = dict(self.confidence_thresholds)
        for lv in LEVEL_ORDER:
            v = getattr(self, lv)
            if v is not None:
                ov.setdefault("confidence_thresholds", {})[lv] = v
        if self.crowding:
            ov["crowding"] = dict(self.crowding)
        if self.notify:
            nm: dict[str, list[str]] = {}
            for k, v in self.notify.items():
                lv = GRADE_TO_LEVEL.get(k, k)
                if lv in LEVEL_ORDER and isinstance(v, (list, tuple)):
                    nm[lv] = _as_list(v)
            if nm:
                ov["notify"] = nm
        for k in ("dwell_frames", "cooldown_sec", "conf", "pose_conf"):
            v = getattr(self, k)
            if v is not None:
                ov[k] = v
        return ov


class ScenarioUpdate(BaseModel):
    mode: str = Field(default="normal")


@app.get("/api/health")
async def health():
    st = get_state()
    return {"ok": True, "cameras": list(st.cameras.keys()), "ts": time.time()}


@app.get("/api/crowd/cameras")
async def list_cameras():
    st = get_state()
    out = []
    for cid, cs in st.cameras.items():
        eff = st.effective_cfg(cid)
        src = resolve_path(eff.get("source", ""))
        is_video = src.is_file() and src.suffix.lower() not in IMAGE_EXTS
        out.append({
            "id": cid,
            "name": cs.cfg.get("name", cid),
            "type": cs.cfg.get("type"),
            "source": eff.get("source"),
            "mode": st.mode_of(cid),
            "live": is_video,
            "stream": f"/api/crowd/cameras/{cid}/mjpeg",
            "frame": f"/api/crowd/cameras/{cid}/frame",
            "status": cs.snapshot(),
        })
    return {"cameras": out}


@app.get("/api/crowd/cameras/{camera_id}/scenario")
async def get_scenario(camera_id: str):
    st = get_state()
    if camera_id not in st.cameras:
        raise HTTPException(status_code=404, detail=f"camera not found: {camera_id}")
    return st.scenario_payload(camera_id)


@app.put("/api/crowd/cameras/{camera_id}/scenario")
async def put_scenario(camera_id: str, body: ScenarioUpdate):
    """演示模式切换：crowd normal/crush；guard normal/absent/phone。"""
    st = get_state()
    if camera_id not in st.cameras:
        raise HTTPException(status_code=404, detail=f"camera not found: {camera_id}")
    try:
        payload = st.set_scenario(camera_id, body.mode)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    st.ensure_worker(camera_id)
    payload["ok"] = True
    return payload


@app.get("/api/crowd/cameras/{camera_id}/thresholds")
async def get_thresholds(camera_id: str):
    st = get_state()
    try:
        return st.thresholds_payload(camera_id)
    except KeyError:
        raise HTTPException(status_code=404, detail=f"camera not found: {camera_id}")


@app.put("/api/crowd/cameras/{camera_id}/thresholds")
async def put_thresholds(camera_id: str, body: ThresholdUpdate):
    st = get_state()
    try:
        st._get_cam(camera_id)
    except KeyError:
        raise HTTPException(status_code=404, detail=f"camera not found: {camera_id}")
    ov = body.to_overrides()
    if not ov:
        raise HTTPException(status_code=400, detail="empty threshold update")
    # 先校验（非法直接 400，不写入缓存）
    try:
        cam = st._get_cam(camera_id)
        base_crowding = merge_crowding(st.config.get("crowding_defaults"), cam.get("crowding"))
        base_conf = dict(DEFAULT_CONFIDENCE_THRESHOLDS)
        base_conf.update(st.config.get("confidence_thresholds") or {})
        base_conf.update(cam.get("confidence_thresholds") or {})
        if cam.get("type") == "fire":
            shared_fire_thresholds = st.config.get("confidence_thresholds") or {}
            base_conf.update(shared_fire_thresholds)
        full_ov = dict(st.cache.get(camera_id) or {})
        for k, v in ov.items():
            if isinstance(v, dict) and isinstance(full_ov.get(k), dict):
                full_ov[k] = {**full_ov[k], **v}
            else:
                full_ov[k] = v
        crowd, conf = resolve_params(base_crowding, base_conf, full_ov)
        validate_crowding(crowd)
        validate_confidence_thresholds(conf)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    st.cache.put(camera_id, ov)
    # 让已有 detector 下一帧读取新的缓存值（threshold_provider 指向 cache.get）
    payload = st.thresholds_payload(camera_id)
    payload["ok"] = True
    return payload


@app.post("/api/crowd/cameras/{camera_id}/thresholds/reset")
async def reset_thresholds(camera_id: str):
    st = get_state()
    try:
        st._get_cam(camera_id)
    except KeyError:
        raise HTTPException(status_code=404, detail=f"camera not found: {camera_id}")
    st.cache.reset(camera_id)
    payload = st.thresholds_payload(camera_id)
    payload["ok"] = True
    return payload


@app.get("/api/crowd/cameras/{camera_id}/status")
async def get_status(camera_id: str):
    st = get_state()
    if camera_id not in st.cameras:
        raise HTTPException(status_code=404, detail=f"camera not found: {camera_id}")
    # 视频点位：首次访问即启动后台逐帧分析线程（MJPEG 与预警轮询共用）
    st.ensure_worker(camera_id)
    return st.decorate_snapshot(camera_id)


@app.post("/api/crowd/cameras/{camera_id}/analyze")
async def analyze(camera_id: str):
    st = get_state()
    if camera_id not in st.cameras:
        raise HTTPException(status_code=404, detail=f"camera not found: {camera_id}")
    st.ensure_worker(camera_id)
    try:
        snap = await asyncio.to_thread(st.analyze_source_once, camera_id)
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=f"source not found: {e}")
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    return st.decorate_snapshot(camera_id, snap)


@app.get("/api/crowd/cameras/{camera_id}/stick")
async def get_stick(camera_id: str):
    st = get_state()
    if camera_id not in st.cameras:
        raise HTTPException(status_code=404, detail=f"camera not found: {camera_id}")
    cs = st.cameras[camera_id]
    if cs.last_stick is None:
        # 后台线程渲染时跳过了火柴人编码：用最新原始帧和结果按需补一张
        if cs.last_raw_frame is not None and cs.last_result is not None and camera_id in st.detectors:
            try:
                stick = st.detectors[camera_id].render(cs.last_raw_frame, cs.last_result)
                ok, buf = cv2.imencode(".png", stick)
                if ok:
                    cs.last_stick = buf.tobytes()
            except Exception:  # noqa: BLE001
                pass
    if cs.last_stick is None:
        try:
            await asyncio.to_thread(st.analyze_source_once, camera_id)
        except Exception as e:  # noqa: BLE001
            raise HTTPException(status_code=500, detail=str(e))
    if cs.last_stick is None:
        raise HTTPException(status_code=404, detail="no stick frame available")
    return Response(content=cs.last_stick, media_type="image/png",
                    headers={"Cache-Control": "no-store"})


@app.get("/api/crowd/cameras/{camera_id}/frame")
async def get_frame(camera_id: str):
    """最新一帧叠加了检测框/距离连线的画面（JPEG）。缩略图或 MJPEG 失败的兜底。"""
    st = get_state()
    if camera_id not in st.cameras:
        raise HTTPException(status_code=404, detail=f"camera not found: {camera_id}")
    cs = st.cameras[camera_id]
    started = st.ensure_worker(camera_id)
    if started:
        deadline = time.time() + 6.0
        while time.time() < deadline and cs.last_overlay is None:
            await asyncio.sleep(0.05)
    if cs.last_overlay is None:
        try:
            await asyncio.to_thread(st.analyze_source_once, camera_id)
        except FileNotFoundError as e:
            raise HTTPException(status_code=404, detail=f"source not found: {e}")
        except Exception as e:  # noqa: BLE001
            raise HTTPException(status_code=500, detail=str(e))
    if cs.last_overlay is None:
        raise HTTPException(status_code=404, detail="no overlay frame available")
    return Response(content=cs.last_overlay, media_type="image/jpeg",
                    headers={"Cache-Control": "no-store"})


@app.get("/api/crowd/cameras/{camera_id}/mjpeg")
async def mjpeg(camera_id: str, fps: float = 10.0, width: int | None = None):
    """实时识别画面流（MJPEG）：原视频帧 + 检测框/骨架/人头/人与人距离连线 + 顶部信息条。"""
    st = get_state()
    if camera_id not in st.cameras:
        raise HTTPException(status_code=404, detail=f"camera not found: {camera_id}")
    cs = st.cameras[camera_id]
    started = st.ensure_worker(camera_id)
    if not started:
        # 图片点位：跑一次得到叠加画面后循环推同一帧
        try:
            await asyncio.to_thread(st.analyze_source_once, camera_id)
        except FileNotFoundError as e:
            raise HTTPException(status_code=404, detail=f"source not found: {e}")
        except Exception as e:  # noqa: BLE001
            raise HTTPException(status_code=500, detail=str(e))
    interval = 1.0 / max(1.0, min(30.0, float(fps)))

    async def gen():
        last = None
        try:
            while True:
                jpeg = cs.last_overlay
                if jpeg and jpeg is not last:
                    last = jpeg
                    yield (b"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: "
                           + str(len(jpeg)).encode() + b"\r\n\r\n" + jpeg + b"\r\n")
                await asyncio.sleep(interval)
        except asyncio.CancelledError:
            return

    return StreamingResponse(gen(), media_type="multipart/x-mixed-replace; boundary=frame",
                             headers={"Cache-Control": "no-store, no-cache, must-revalidate"})


@app.get("/api/crowd/stream/{camera_id}")
async def stream(camera_id: str, count: int = 1, interval: float = 0.0):
    """连续分析 source 并返回若干帧结果（前端轮询 / SSE 都可）。"""
    st = get_state()
    if camera_id not in st.cameras:
        raise HTTPException(status_code=404, detail=f"camera not found: {camera_id}")
    n = max(1, min(30, int(count)))
    st.ensure_worker(camera_id)

    async def gen():
        for _ in range(n):
            snap = await asyncio.to_thread(st.analyze_source_once, camera_id)
            payload = st.decorate_snapshot(camera_id, snap)
            yield json.dumps(payload, ensure_ascii=False) + "\n"
            if interval > 0:
                await asyncio.sleep(interval)

    return StreamingResponse(gen(), media_type="application/x-ndjson")


@app.get("/api/events")
async def get_events(limit: int = 50):
    st = get_state()
    n = max(1, min(500, int(limit)))
    return {"events": st.events[-n:]}


@app.websocket("/api/crowd/ws/{camera_id}")
async def ws_stream(ws: WebSocket, camera_id: str, interval: float = 1.0):
    st = get_state()
    if camera_id not in st.cameras:
        await ws.close(code=4404)
        return
    await ws.accept()
    st.ensure_worker(camera_id)
    try:
        while True:
            snap = await asyncio.to_thread(st.analyze_source_once, camera_id)
            payload = st.decorate_snapshot(camera_id, snap)
            await ws.send_json(payload)
            await asyncio.sleep(max(0.05, min(60.0, float(interval))))
    except WebSocketDisconnect:
        pass
    except Exception:  # noqa: BLE001
        try:
            await ws.close()
        except Exception:  # noqa: BLE001
            pass


@app.on_event("shutdown")
async def _shutdown():
    if _STATE is not None:
        _STATE.release()


# ---------------------------------------------------------------------------
# CLI 入口
# ---------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> int:
    import argparse

    import uvicorn

    ap = argparse.ArgumentParser(description="CampusSecurity 后端（人员密集阈值缓存 + API）")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--config", default=None, help="config.yaml 路径（默认 algo/config.yaml）")
    ap.add_argument("--reload", action="store_true")
    args = ap.parse_args(argv)

    global _STATE
    _STATE = AppState(args.config)
    print(f"CampusSecurity API: http://{args.host}:{args.port}  (docs: /docs)")
    print("cameras:", ", ".join(_STATE.cameras.keys()))
    uvicorn.run(app, host=args.host, port=args.port, log_level="warning")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
