"""后端服务：阈值缓存 + REST API（给前端读/改阈值、拿检测结果）。

职责（对应最新需求）：
1. 后端缓存里保存每个点位的阈值（前端滑块调整后写入缓存）；
2. 实时监控时，算法每帧从缓存读取阈值，计算 0~1 的踩踏风险置信度，
   按缓存中的分级阈值返回 轻度 / 中度 / 重度 人员密集；
3. 对外暴露 REST 接口：
     GET    /api/health
     GET    /api/crowd/cameras
     GET    /api/crowd/cameras/{id}/thresholds        读当前阈值
     PUT    /api/crowd/cameras/{id}/thresholds        改阈值（前端滑块调用，写入缓存）
     POST   /api/crowd/cameras/{id}/thresholds/reset  恢复默认
     GET    /api/crowd/cameras/{id}/status            最近一次检测结果（含等级/置信度）
     POST   /api/crowd/cameras/{id}/analyze           立即对当前 source（图/视频）跑一次
     GET    /api/crowd/stream/{id}?interval=1         按帧返回检测结果（前端轮询用）
     GET    /api/crowd/cameras/{id}/stick             最近一次脱敏火柴人视图（PNG）
     GET    /api/events                               最近事件（含通知对象）
     WS     /api/crowd/ws/{id}                        实时推送（可选）

运行（项目根目录）：
    .venv/Scripts/python.exe -m algo.server            # 默认 http://127.0.0.1:8765
"""

from __future__ import annotations

import asyncio
import json
import math
import time
from pathlib import Path
from typing import Any

import cv2
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.responses import JSONResponse, Response, StreamingResponse
from pydantic import BaseModel, Field

from .common import Event, load_config, resolve_path
from .crowd_detector import CrowdDetector
from .crowding import (LEVEL_BRIEF, LEVEL_TEXT, apply_camera_override,
                       merge_crowding, resolve_params, validate_crowding)
from .rules import (DEFAULT_CONFIDENCE_THRESHOLDS, LEVEL_ORDER,
                    NotificationRules, validate_confidence_thresholds)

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
        self.last_ts: float = 0.0
        self.frame_idx = 0

    def snapshot(self) -> dict:
        r = self.last_result
        if not r:
            return {"camera_id": self.id, "level": "none", "level_text": LEVEL_TEXT["none"],
                    "confidence": 0.0, "count": 0, "updated_at": 0.0}
        keep = {k: v for k, v in r.items() if k != "persons"}
        keep["updated_at"] = self.last_ts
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
        for cam in self.config.get("cameras", []) or []:
            if cam.get("type") == "crowd":
                self.cameras[cam["id"]] = CameraState(cam, self.config)

    def _get_cam(self, camera_id: str) -> dict:
        for cam in self.config.get("cameras", []) or []:
            if cam.get("id") == camera_id:
                return cam
        raise KeyError(camera_id)

    def effective_cfg(self, camera_id: str) -> dict:
        cam = self._get_cam(camera_id)
        base_crowding = merge_crowding(self.config.get("crowding_defaults"), cam.get("crowding"))
        overrides = self.cache.get(camera_id) or {}
        merged = apply_camera_override({**cam, "crowding": base_crowding,
                                        "confidence_thresholds": dict(self.config.get("confidence_thresholds") or {})},
                                       overrides)
        return merged

    def thresholds_payload(self, camera_id: str) -> dict:
        """当前生效的阈值（默认 + 缓存覆盖）与默认值，供前端滑块展示。"""
        cam = self._get_cam(camera_id)
        base_crowding = merge_crowding(self.config.get("crowding_defaults"), cam.get("crowding"))
        default_conf = dict(DEFAULT_CONFIDENCE_THRESHOLDS)
        default_conf.update(self.config.get("confidence_thresholds") or {})
        default_conf.update(cam.get("confidence_thresholds") or {})
        crowd, conf = resolve_params(base_crowding, default_conf, self.cache.get(camera_id))
        return {
            "camera_id": camera_id,
            "confidence_thresholds": conf,
            "crowding": {k: v for k, v in crowd.items() if k != "homography"},
            "overrides": self.cache.get(camera_id) or {},
            "defaults": {"confidence_thresholds": default_conf, "crowding": base_crowding},
        }

    def detector(self, camera_id: str) -> CrowdDetector:
        if camera_id not in self.detectors:
            cam = self._get_cam(camera_id)
            merged = self.effective_cfg(camera_id)
            self.detectors[camera_id] = CrowdDetector(merged, self.config,
                                                      shared_models=self.shared_models,
                                                      threshold_provider=self.cache.get)
        return self.detectors[camera_id]

    # ---- 分析 ----
    def analyze_frame(self, camera_id: str, frame: Any, timestamp: float | None = None) -> tuple[dict, list[Event], bytes]:
        det = self.detector(camera_id)
        st = self.cameras[camera_id]
        ts = time.time() if timestamp is None else timestamp
        result, events = det.process(frame, st.frame_idx, timestamp=ts)
        st.frame_idx += 1
        st.last_result = result
        st.last_ts = ts
        stick = det.render(frame, result)
        ok, buf = cv2.imencode(".png", stick)
        if ok:
            st.last_stick = buf.tobytes()
        for ev in events:
            d = ev.to_dict()
            d["targets"] = self.notify.targets(ev.level)
            d["level_text"] = LEVEL_TEXT.get(ev.level, ev.level)
            d["level_brief"] = LEVEL_BRIEF.get(ev.level, ev.level)
            st.last_events.append(d)
            self.events.append(d)
        if len(self.events) > 500:
            self.events = self.events[-500:]
        # 同时在 result 里带上 targets（如果产生了事件）
        if events:
            result["targets"] = self.notify.targets(events[0].level)
        result["level_text"] = LEVEL_TEXT.get(result["raw_level"], result["raw_level"])
        result["level_brief"] = LEVEL_BRIEF.get(result["raw_level"], result["raw_level"])
        return result, events, st.last_stick or b""

    def analyze_source_once(self, camera_id: str) -> dict:
        cam = self._get_cam(camera_id)
        src = resolve_path(cam["source"])
        if not src.exists():
            raise FileNotFoundError(str(src))
        if src.suffix.lower() in (".jpg", ".jpeg", ".png", ".bmp", ".webp"):
            frame = cv2.imread(str(src))
            if frame is None:
                raise ValueError(f"cannot decode image: {src}")
            result, _, _ = self.analyze_frame(camera_id, frame, timestamp=time.time())
            return self.cameras[camera_id].snapshot()
        # 视频：读一帧（或按 capture 顺序读下一帧）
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
        return self.cameras[camera_id].snapshot()

    def release(self) -> None:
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

app = FastAPI(title="CampusSecurity Crowd API", version="0.2.0")


class ThresholdUpdate(BaseModel):
    confidence_thresholds: dict[str, float] | None = Field(default=None)
    crowding: dict[str, Any] | None = Field(default=None)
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
        for k in ("dwell_frames", "cooldown_sec", "conf", "pose_conf"):
            v = getattr(self, k)
            if v is not None:
                ov[k] = v
        return ov


@app.get("/api/health")
async def health():
    st = get_state()
    return {"ok": True, "cameras": list(st.cameras.keys()), "ts": time.time()}


@app.get("/api/crowd/cameras")
async def list_cameras():
    st = get_state()
    out = []
    for cid, cs in st.cameras.items():
        out.append({
            "id": cid,
            "name": cs.cfg.get("name", cid),
            "type": cs.cfg.get("type"),
            "source": cs.cfg.get("source"),
            "status": cs.snapshot(),
        })
    return {"cameras": out}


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
    cs = st.cameras[camera_id]
    snap = cs.snapshot()
    snap["thresholds"] = st.thresholds_payload(camera_id)["confidence_thresholds"]
    snap["level_text"] = LEVEL_TEXT.get(snap.get("level", "none"), snap.get("level", "none"))
    snap["level_brief"] = LEVEL_BRIEF.get(snap.get("level", "none"), snap.get("level", "none"))
    snap["events"] = cs.last_events[-5:]
    return snap


@app.post("/api/crowd/cameras/{camera_id}/analyze")
async def analyze(camera_id: str):
    st = get_state()
    if camera_id not in st.cameras:
        raise HTTPException(status_code=404, detail=f"camera not found: {camera_id}")
    try:
        snap = await asyncio.to_thread(st.analyze_source_once, camera_id)
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=f"source not found: {e}")
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    snap["thresholds"] = st.thresholds_payload(camera_id)["confidence_thresholds"]
    snap["level_text"] = LEVEL_TEXT.get(snap.get("level", "none"), snap.get("level", "none"))
    snap["level_brief"] = LEVEL_BRIEF.get(snap.get("level", "none"), snap.get("level", "none"))
    snap["events"] = st.cameras[camera_id].last_events[-5:]
    return snap


@app.get("/api/crowd/cameras/{camera_id}/stick")
async def get_stick(camera_id: str):
    st = get_state()
    if camera_id not in st.cameras:
        raise HTTPException(status_code=404, detail=f"camera not found: {camera_id}")
    cs = st.cameras[camera_id]
    if cs.last_stick is None:
        try:
            await asyncio.to_thread(st.analyze_source_once, camera_id)
        except Exception as e:  # noqa: BLE001
            raise HTTPException(status_code=500, detail=str(e))
    if cs.last_stick is None:
        raise HTTPException(status_code=404, detail="no stick frame available")
    return Response(content=cs.last_stick, media_type="image/png",
                    headers={"Cache-Control": "no-store"})


@app.get("/api/crowd/stream/{camera_id}")
async def stream(camera_id: str, count: int = 1, interval: float = 0.0):
    """连续分析 source 并返回若干帧结果（前端轮询 / SSE 都可）。"""
    st = get_state()
    if camera_id not in st.cameras:
        raise HTTPException(status_code=404, detail=f"camera not found: {camera_id}")
    n = max(1, min(30, int(count)))

    async def gen():
        for _ in range(n):
            snap = await asyncio.to_thread(st.analyze_source_once, camera_id)
            snap["thresholds"] = st.thresholds_payload(camera_id)["confidence_thresholds"]
            snap["level_text"] = LEVEL_TEXT.get(snap.get("level", "none"), snap.get("level", "none"))
            snap["level_brief"] = LEVEL_BRIEF.get(snap.get("level", "none"), snap.get("level", "none"))
            yield json.dumps(snap, ensure_ascii=False) + "\n"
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
    try:
        while True:
            snap = await asyncio.to_thread(st.analyze_source_once, camera_id)
            snap["thresholds"] = st.thresholds_payload(camera_id)["confidence_thresholds"]
            snap["level_text"] = LEVEL_TEXT.get(snap.get("level", "none"), snap.get("level", "none"))
            snap["level_brief"] = LEVEL_BRIEF.get(snap.get("level", "none"), snap.get("level", "none"))
            await ws.send_json(snap)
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
