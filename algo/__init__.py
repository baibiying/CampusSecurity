"""CampusSecurity 算法模块（踩踏 / 保安在岗 / 火情）。

对外稳定接口：
    Detector(camera_cfg, config, shared_models=None)
    detector.process(frame, frame_idx, timestamp) -> (result: dict, events: list[Event])
    detector.render(frame, result) -> np.ndarray   # 脱敏/标注后的可视化帧
"""

from .common import Event, load_config, resolve_path  # noqa: F401
from .rules import (  # noqa: F401
    DEFAULT_CONFIDENCE_THRESHOLDS,
    NotificationRules,
    apply_slider_overrides,
    level_from_confidence,
    validate_confidence_thresholds,
)
from .crowding import (  # noqa: F401
    LEVEL_BRIEF,
    LEVEL_SHORT,
    LEVEL_TEXT,
    apply_camera_override,
    compute_crowding,
    merge_crowding,
    persons_to_metric,
    resolve_params,
)
