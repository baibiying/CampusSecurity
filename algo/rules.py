"""分级报警规则：置信度 -> 轻/中/重 -> 通知对象（保安 -> 校领导 -> 120）。

人员密集（踩踏）不再用「整幅画面总人数 / 画面平均密度」判定，而是由
crowding.py 先按「人与人距离」算出 0~1 的踩踏风险置信度，再按这里的
阈值分级（light / medium / heavy）。

阈值可由前端滑块覆盖并保存到后端缓存（见 backend/cache.py），后端每次判定时
读取最新阈值。示例：
    apply_slider_overrides(cfg, "cam_crowd_vernazza",
                           {"confidence_thresholds": {"light": 0.30, "medium": 0.50, "heavy": 0.75}})
    apply_slider_overrides(cfg, "cam_crowd_vernazza",
                           {"crowding": {"close_distance_m": 0.5, "min_close_persons": 4}})
"""

from __future__ import annotations

from copy import deepcopy

LEVEL_ORDER = ["light", "medium", "heavy"]

# 置信度分级默认阈值（0~1）：>=light 轻度，>=medium 中度，>=heavy 重度
DEFAULT_CONFIDENCE_THRESHOLDS = {"light": 0.35, "medium": 0.55, "heavy": 0.80}


def level_from_confidence(confidence: float, thresholds: dict | None) -> str:
    """按踩踏风险置信度判定等级，返回 none / light / medium / heavy。

    thresholds = {"light": 0.35, "medium": 0.55, "heavy": 0.80}
    取满足 confidence >= 阈值的最高级；未达 light 返回 none。
    """
    level = "none"
    for lv in LEVEL_ORDER:
        th = (thresholds or {}).get(lv)
        if th is None:
            continue
        try:
            th_f = float(th)
        except (TypeError, ValueError):
            continue
        if float(confidence) >= th_f:
            level = lv
    return level


def validate_confidence_thresholds(thresholds: dict) -> dict:
    """校验置信度阈值：只允许 light/medium/heavy，取值 0~1 且 light <= medium <= heavy。"""
    clean: dict[str, float] = {}
    for lv in LEVEL_ORDER:
        if lv not in thresholds:
            continue
        try:
            v = float(thresholds[lv])
        except (TypeError, ValueError) as exc:
            raise ValueError(f"confidence_thresholds.{lv} 必须是数字") from exc
        if not (0.0 <= v <= 1.0):
            raise ValueError(f"confidence_thresholds.{lv} 必须在 0~1 之间（当前 {v}）")
        clean[lv] = v
    unknown = [k for k in thresholds if k not in LEVEL_ORDER]
    if unknown:
        raise ValueError(f"confidence_thresholds 含未知字段: {unknown}")
    ordered = [clean[lv] for lv in LEVEL_ORDER if lv in clean]
    if any(a > b for a, b in zip(ordered, ordered[1:])):
        raise ValueError("confidence_thresholds 必须满足 light <= medium <= heavy")
    return clean


def apply_slider_overrides(config: dict, camera_id: str, overrides: dict) -> dict:
    """返回叠加前端阈值覆盖后的配置副本（不修改原 config）。

    overrides 支持（可组合）:
      {"confidence_thresholds": {"light": 0.3, "medium": 0.5, "heavy": 0.8}}
      {"crowding": {"close_distance_m": 0.5, "min_close_persons": 4, ...}}
      {"dwell_frames": 3, "smooth_alpha": 0.5, "conf": 0.2}
      或直接 {"light": 0.3, "medium": 0.5, "heavy": 0.8}
    """
    from .crowding import apply_camera_override  # 延迟导入，避免与 crowding 循环依赖

    cfg = deepcopy(config)
    for cam in cfg.get("cameras", []) or []:
        if cam.get("id") == camera_id:
            merged = apply_camera_override(cam, overrides)
            cam.clear()
            cam.update(merged)
            return cfg
    raise KeyError(f"camera not found: {camera_id}")


class NotificationRules:
    """把事件级别映射到通知对象（保安 / 校领导 / 120）。"""

    def __init__(self, config: dict):
        self.notify = config.get("notify") or {
            "light": ["保安"], "medium": ["校领导"], "heavy": ["校领导", "120"],
        }

    def targets(self, level: str) -> list[str]:
        return list(self.notify.get(level, []))
