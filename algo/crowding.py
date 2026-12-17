"""人员密集（踩踏风险）判定：按“人与人之间的距离”而非整幅画面总人数。

对应真实场景：固定机位摄像头拍摄固定区域（ROI）的实时视频流。
- 不看“画面里总人数 > N”，因为人可能均匀分散；
- 看“某一块区域里距离过短的人太多”：
    * 把每个人的落脚点换算到地面米制坐标（homography 标定，或按检测框宽≈肩宽估算）；
    * 两两计算距离，距离 <= close_distance_m 记为“过近”；
    * 统计过近人数、过近占比、最大连片聚集、峰值局部密度（人/m²）；
- 由这些量算出 0~1 的“踩踏风险置信度”，再按分级阈值（可被前端滑块/后端缓存覆盖）
  判为 none / light / medium / heavy。

参考量级（行业常引用，作为默认参考值，可按点位标定调整）：
- 人群密度 4~5 人/m² 时个体行动明显受限、压力可导致多米诺式摔倒；
- 接近 9 人/m² 时自身压力可造成压迫性窒息；
- 低于 2 人/m² 一般可自由活动；
- 4~5 人/m² 约对应人与人中心间距 sqrt(1/4.5) ≈ 0.47 m，故默认 close_distance_m=0.6 m
  作为“过近”的保守起点（含一定肩宽余量）。
"""

from __future__ import annotations

import math
from collections import Counter
from copy import deepcopy

import numpy as np

from .rules import (DEFAULT_CONFIDENCE_THRESHOLDS, LEVEL_ORDER,
                    level_from_confidence, validate_confidence_thresholds)

# 前端/事件展示用的中文名称
LEVEL_TEXT = {
    "none": "正常",
    "light": "轻度人员密集",
    "medium": "中度人员密集",
    "heavy": "重度人员密集",
}
LEVEL_BRIEF = {"none": "正常", "light": "轻度", "medium": "中度", "heavy": "重度"}
LEVEL_SHORT = {"none": "正常", "light": "轻", "medium": "中", "heavy": "重"}

DEFAULT_CROWDING: dict = {
    "close_distance_m": 0.6,      # 两人间距 <= 该值（米）视为“过近”
    "local_radius_m": 1.2,        # 局部密度统计半径（米），πr² ≈ 4.52 m²
    "min_close_persons": 5,       # 过近人数少于该值：不认为“过密”，置信度归零（过短的人太少）
    "ref_close_persons": 10,      # 过近人数达到该值时，人数项满分（1.0）
    "ref_cluster": 10,            # 最大连片聚集人数达到该值时，连片项满分
    "ref_local_density": 4.0,     # 峰值局部密度（人/m²）达到该值时，密度项满分（≈踩踏临界 4~5 人/m²）
    "weights": {"close": 0.30, "ratio": 0.20, "cluster": 0.20, "density": 0.30},
    "shoulder_width_m": 0.45,     # 未做 homography 标定时：检测框宽≈肩宽，用来估算像素-米比例
    "body_height_m": 1.65,        # scale_mode=height 时使用
    "scale_mode": "width",        # width: 框宽≈肩宽；height: 框高≈身高
    "homography": None,           # 可选 3x3 单应矩阵：像素(u,v) -> 地面米制坐标(x,y)
}

# 允许直接覆盖的标量字段（可放在 crowding 内，或作为 overrides 顶层）
_CROWDING_KEYS = (
    "close_distance_m", "local_radius_m", "min_close_persons", "ref_close_persons",
    "ref_cluster", "ref_local_density", "shoulder_width_m", "body_height_m",
    "scale_mode", "homography",
)
_WEIGHT_KEYS = ("close", "ratio", "cluster", "density")
_POSITIVE_KEYS = (
    "close_distance_m", "local_radius_m", "min_close_persons", "ref_close_persons",
    "ref_cluster", "ref_local_density", "shoulder_width_m", "body_height_m",
)


def _clip01(x: float) -> float:
    return 0.0 if x < 0 else 1.0 if x > 1 else float(x)


def merge_crowding(base: dict | None, patch: dict | None) -> dict:
    """深合并 crowding 配置（weights 也逐项合并）。"""
    cfg = deepcopy(DEFAULT_CROWDING)
    for src in (base, patch):
        if not src:
            continue
        for k, v in src.items():
            if k == "weights" and isinstance(v, dict):
                cfg["weights"].update({wk: wv for wk, wv in v.items() if wk in _WEIGHT_KEYS})
            elif k in _CROWDING_KEYS:
                cfg[k] = deepcopy(v)
    return cfg


def validate_crowding(cfg: dict) -> dict:
    """校验 crowding 参数，非法时抛 ValueError。"""
    for k in _POSITIVE_KEYS:
        v = cfg.get(k)
        try:
            fv = float(v)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"crowding.{k} 必须是数字") from exc
        if not (fv > 0):
            raise ValueError(f"crowding.{k} 必须大于 0（当前 {v}）")
    scale_mode = cfg.get("scale_mode", "width")
    if scale_mode not in ("width", "height"):
        raise ValueError("crowding.scale_mode 只能是 width 或 height")
    w = cfg.get("weights") or {}
    for k in _WEIGHT_KEYS:
        try:
            fw = float(w.get(k, 0))
        except (TypeError, ValueError) as exc:
            raise ValueError(f"crowding.weights.{k} 必须是数字") from exc
        if not (0.0 <= fw <= 1.0):
            raise ValueError(f"crowding.weights.{k} 必须在 0~1 之间")
    if sum(float(w.get(k, 0)) for k in _WEIGHT_KEYS) <= 0:
        raise ValueError("crowding.weights 之和必须大于 0")
    if cfg.get("min_close_persons", 1) < 1:
        raise ValueError("crowding.min_close_persons 至少为 1")
    hom = cfg.get("homography")
    if hom is not None:
        arr = np.asarray(hom, dtype=np.float64)
        if arr.shape != (3, 3):
            raise ValueError("crowding.homography 必须是 3x3 矩阵")
    return cfg


def resolve_params(base_crowding: dict | None, base_thresholds: dict | None,
                   overrides: dict | None = None) -> tuple[dict, dict]:
    """把相机默认参数与前端覆盖项合并为 (crowding, confidence_thresholds)。"""
    crowd = merge_crowding(base_crowding, None)
    conf = dict(DEFAULT_CONFIDENCE_THRESHOLDS)
    if base_thresholds:
        conf.update({k: float(v) for k, v in base_thresholds.items() if k in LEVEL_ORDER})
    ov = overrides or {}
    # 置信度阈值：{"confidence_thresholds": {...}} 或直接 {"light": 0.3, "medium": 0.5}
    ct_patch: dict = {}
    if isinstance(ov.get("confidence_thresholds"), dict):
        ct_patch.update(ov["confidence_thresholds"])
    for lv in LEVEL_ORDER:
        if lv in ov:
            ct_patch[lv] = ov[lv]
    if ct_patch:
        clean = validate_confidence_thresholds(ct_patch)
        conf.update(clean)
    # crowding 参数：{"crowding": {...}} 或顶层直接给 close_distance_m 等
    cr_patch: dict = {}
    if isinstance(ov.get("crowding"), dict):
        cr_patch.update(ov["crowding"])
    for k in _CROWDING_KEYS:
        if k in ov:
            cr_patch[k] = ov[k]
    if cr_patch:
        crowd = merge_crowding(crowd, cr_patch)
    validate_crowding(crowd)
    validate_confidence_thresholds(conf)
    return crowd, conf


def apply_camera_override(cam: dict, overrides: dict | None = None) -> dict:
    """返回叠加 overrides 后的相机配置副本（用于 apply_slider_overrides / 后端缓存）。"""
    out = deepcopy(cam)
    overrides = overrides or {}
    base_crowd = out.get("crowding")
    base_conf = out.get("confidence_thresholds")
    crowd, conf = resolve_params(base_crowd, base_conf, overrides)
    out["crowding"] = crowd
    out["confidence_thresholds"] = conf
    # 兼容旧的标量覆盖项（与人员密集判定无关，但保留接口）
    for k in ("area_m2", "dwell_frames", "conf", "pose_conf", "near_band", "loiter_sec",
              "confirm_frames", "hands_over_ratio"):
        if k in overrides and overrides[k] is not None:
            out[k] = overrides[k]
    return out


# ---------------------------------------------------------------------------
# 像素 -> 米制
# ---------------------------------------------------------------------------

def _foot_point(box) -> tuple[float, float]:
    x1, y1, x2, y2 = box
    return (x1 + x2) / 2.0, float(y2)


def persons_to_metric(persons: list[dict], crowding: dict) -> np.ndarray:
    """把行人落脚点换算到地面米制坐标，返回 shape (N, 2) 的数组。

    - 若配置了 homography（3x3 像素->米）：直接透视变换；
    - 否则按检测框尺寸估算该人所在深度的“米/像素”：
        scale_mode=width  → 框宽 ≈ shoulder_width_m
        scale_mode=height → 框高 ≈ body_height_m
      每个人的坐标 = 像素坐标 × 自身米/像素（配合 pair 平均尺度使用）。
    """
    if not persons:
        return np.zeros((0, 2), dtype=np.float32)
    feet = np.array([_foot_point(p["box"]) for p in persons], dtype=np.float64)
    hom = crowding.get("homography")
    if hom is not None:
        import cv2

        mat = np.asarray(hom, dtype=np.float64)
        pts = feet.reshape(-1, 1, 2).astype(np.float64)
        warped = cv2.perspectiveTransform(pts, mat).reshape(-1, 2)
        return warped.astype(np.float32)
    mode = crowding.get("scale_mode", "width")
    scales = np.empty(len(persons), dtype=np.float64)
    for i, p in enumerate(persons):
        x1, y1, x2, y2 = p["box"]
        if mode == "height":
            size = max(float(y2 - y1), 1.0)
            scales[i] = float(crowding.get("body_height_m", 1.65)) / size
        else:
            size = max(float(x2 - x1), 1.0)
            scales[i] = float(crowding.get("shoulder_width_m", 0.45)) / size
    return (feet * scales[:, None]).astype(np.float32)


# ---------------------------------------------------------------------------
# 核心：距离矩阵 -> 拥挤指标 -> 置信度 -> 等级
# ---------------------------------------------------------------------------

def compute_crowding(persons: list[dict], crowding: dict | None = None,
                     confidence_thresholds: dict | None = None) -> dict:
    """根据行人检测结果计算人员密集（踩踏风险）指标与置信度。

    persons: [{"box": [x1,y1,x2,y2], ...}, ...]
    返回 dict：
      count, close_persons, close_pairs, close_ratio, max_cluster, clusters,
      peak_local_density, mean_local_density, median_nn_m, min_nn_m,
      confidence, level, scores, params
    """
    crowd = merge_crowding(crowding, None)
    conf_th = dict(DEFAULT_CONFIDENCE_THRESHOLDS)
    if confidence_thresholds:
        conf_th.update({k: float(v) for k, v in confidence_thresholds.items() if k in LEVEL_ORDER})

    d_close = float(crowd["close_distance_m"])
    r_loc = float(crowd["local_radius_m"])
    min_close = max(1, int(crowd["min_close_persons"]))
    ref_close = max(1.0, float(crowd["ref_close_persons"]))
    ref_cluster = max(1.0, float(crowd["ref_cluster"]))
    ref_dens = max(1e-6, float(crowd["ref_local_density"]))
    w = crowd["weights"]
    w_sum = float(w["close"]) + float(w["ratio"]) + float(w["cluster"]) + float(w["density"])

    n = len(persons)
    base = {
        "count": n, "close_persons": 0, "close_pairs": [], "nn_pairs": [], "close_ratio": 0.0,
        "max_cluster": 0, "clusters": [], "peak_local_density": 0.0,
        "mean_local_density": 0.0, "median_nn_m": None, "min_nn_m": None,
        "spread_m": 0.0,
        "confidence": 0.0,
        "scores": {"gate": 0.0, "close": 0.0, "ratio": 0.0, "cluster": 0.0, "density": 0.0},
        "level": "none",
        "params": {"close_distance_m": d_close, "local_radius_m": r_loc,
                   "min_close_persons": min_close, "confidence_thresholds": conf_th},
    }
    if n < 2:
        return base

    pts = persons_to_metric(persons, crowd)
    # 像素距离 × 两人平均尺度 = 米制距离
    feet = np.array([_foot_point(p["box"]) for p in persons], dtype=np.float64)
    diff = feet[:, None, :] - feet[None, :, :]
    d_px = np.hypot(diff[:, :, 0], diff[:, :, 1])
    if crowd.get("homography") is None:
        # 近似：两人的米制坐标差即使用各自尺度；为对称起见用平均尺度
        mode = crowd.get("scale_mode", "width")
        scales = np.empty(n, dtype=np.float64)
        for i, p in enumerate(persons):
            x1, y1, x2, y2 = p["box"]
            if mode == "height":
                scales[i] = float(crowd.get("body_height_m", 1.65)) / max(float(y2 - y1), 1.0)
            else:
                scales[i] = float(crowd.get("shoulder_width_m", 0.45)) / max(float(x2 - x1), 1.0)
        dist = d_px * (scales[:, None] + scales[None, :]) / 2.0
    else:
        warped = persons_to_metric(persons, crowd).astype(np.float64)
        wdiff = warped[:, None, :] - warped[None, :, :]
        dist = np.hypot(wdiff[:, :, 0], wdiff[:, :, 1])
    np.fill_diagonal(dist, np.inf)

    # 1) 过近对 / 过近人数 / 占比
    close_mask = dist <= d_close
    close_persons = int(close_mask.any(axis=1).sum())
    close_ratio = close_persons / n
    ii, jj = np.where(np.triu(close_mask, k=1))
    close_pairs = [[int(i), int(j), round(float(dist[i, j]), 2)] for i, j in zip(ii, jj)]

    # 2) 连片聚集（并查集：过近关系连通）
    parent = list(range(n))

    def find(x: int) -> int:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for i, j in zip(ii, jj):
        a, b = find(int(i)), find(int(j))
        if a != b:
            parent[a] = b
    comp = Counter(find(i) for i in range(n))
    clusters = sorted(comp.values(), reverse=True)
    max_cluster = clusters[0] if clusters else 0
    # 每个连通片的成员（只保留 >=2 的片）
    members: dict[int, list[int]] = {}
    for i in range(n):
        members.setdefault(find(i), []).append(i)
    cluster_members = [sorted(v) for v in members.values() if len(v) >= 2]
    cluster_members.sort(key=len, reverse=True)

    # 3) 局部密度：每个人 local_radius_m 内的邻居数 / 圆面积
    neigh = (dist <= r_loc).sum(axis=1)
    area = math.pi * r_loc * r_loc
    local_dens = neigh / area
    peak_idx = int(np.argmax(neigh))
    peak_local = float(local_dens[peak_idx])
    mean_local = float(local_dens.mean())

    # 4) 最近邻距离（参考展示）
    nn = dist.min(axis=1)
    median_nn = float(np.median(nn))
    min_nn = float(nn.min())
    # 最近邻连线（画面上展示“每个人离最近的人有多远”，未过近的也要画）
    nn_pairs_set: set[tuple[int, int]] = set()
    for i in range(n):
        j = int(np.argmin(dist[i]))
        if i != j and np.isfinite(dist[i, j]):
            nn_pairs_set.add((min(i, j), max(i, j)))
    nn_pairs = [[i, j, round(float(dist[i, j]), 2)] for i, j in sorted(nn_pairs_set)]

    # 4b) 最大连片的空间半径（米）：供前端地图圈定事件范围
    spread_m = 0.0
    if cluster_members and len(cluster_members[0]) >= 2:
        members = np.asarray(cluster_members[0], dtype=int)
        if crowd.get("homography") is None:
            mode = crowd.get("scale_mode", "width")
            sc = np.empty(len(members), dtype=np.float64)
            for k, idx in enumerate(members):
                x1, y1, x2, y2 = persons[int(idx)]["box"]
                if mode == "height":
                    sc[k] = float(crowd.get("body_height_m", 1.65)) / max(float(y2 - y1), 1.0)
                else:
                    sc[k] = float(crowd.get("shoulder_width_m", 0.45)) / max(float(x2 - x1), 1.0)
            pts = (feet[members] - feet[members].mean(axis=0)) * sc[:, None]
        else:
            pts = persons_to_metric([persons[int(i)] for i in members], crowd).astype(np.float64)
            pts = pts - pts.mean(axis=0)
        spread_m = float(np.hypot(pts[:, 0], pts[:, 1]).max())

    # 5) 置信度 = 门控 × 加权得分
    gate = _clip01(close_persons / min_close)
    s_close = _clip01(close_persons / ref_close)
    s_ratio = _clip01(close_ratio)
    s_cluster = _clip01(max_cluster / ref_cluster)
    s_density = _clip01(peak_local / ref_dens)
    raw = (w["close"] * s_close + w["ratio"] * s_ratio +
           w["cluster"] * s_cluster + w["density"] * s_density) / w_sum
    confidence = float(_clip01(gate * raw))
    # 置信度为 0 视为正常（即使 light 阈值被前端设成 0，也不产生“轻度”误报）
    level = level_from_confidence(confidence, conf_th) if confidence > 0 else "none"

    base.update({
        "close_persons": close_persons,
        "close_pairs": close_pairs,
        "nn_pairs": nn_pairs,
        "close_ratio": round(close_ratio, 3),
        "max_cluster": int(max_cluster),
        "clusters": [int(c) for c in clusters],
        "cluster_members": cluster_members,
        "peak_local_density": round(peak_local, 2),
        "mean_local_density": round(mean_local, 2),
        "peak_person_index": peak_idx,
        "spread_m": round(spread_m, 2),
        "median_nn_m": round(median_nn, 2),
        "min_nn_m": round(min_nn, 2),
        "confidence": round(confidence, 3),
        "scores": {"gate": round(gate, 3), "close": round(s_close, 3),
                   "ratio": round(s_ratio, 3), "cluster": round(s_cluster, 3),
                   "density": round(s_density, 3)},
        "level": level,
    })
    return base
