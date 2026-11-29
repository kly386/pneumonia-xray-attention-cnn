"""运行模式配置：示例数据模式（demo）与正式模式（formal）。

通过环境变量 ``DATA_MODE`` 切换：

- ``demo``（默认）：允许自动创建示例医生账号、允许运行 ``seed_demo``；
- ``formal``：不创建任何示例账号，``seed_demo`` 直接拒绝执行。

该配置只控制“是否写入示例数据”，不影响业务接口、鉴权或 AI 推理逻辑。
"""

from __future__ import annotations

import os

VALID_DATA_MODES = ("demo", "formal")
DEFAULT_DATA_MODE = "demo"


def _resolve_data_mode() -> str:
    raw = os.getenv("DATA_MODE", DEFAULT_DATA_MODE).strip().lower()
    if raw not in VALID_DATA_MODES:
        raise ValueError(
            f"DATA_MODE 只支持 {', '.join(VALID_DATA_MODES)}，当前值：{raw!r}"
        )
    return raw


DATA_MODE = _resolve_data_mode()
IS_DEMO_MODE = DATA_MODE == "demo"


def get_system_config() -> dict:
    """返回给前端的系统配置（不包含任何敏感信息）。"""

    return {
        "data_mode": DATA_MODE,
        "demo_mode": IS_DEMO_MODE,
        "seed_demo_allowed": IS_DEMO_MODE,
    }
