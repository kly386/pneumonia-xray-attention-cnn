"""医院业务模块的公共依赖：统一错误、角色守卫、时间格式化。"""

from __future__ import annotations

import re
import sys
import uuid
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy import func

_PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

# D0 契约：角色守卫由 auth.py 统一提供，这里只做转发导出，避免各模块重复实现。
from src.backend.auth import require_roles  # noqa: F401
from src.backend.database import Bill, User

_ROLE_RANK = {
    "ADMIN": 4,
    "DOCTOR": 3,
    "TECHNICIAN": 2,
    "PHARMACIST": 2,
    "CASHIER": 2,
}
CHINA_TZ = timezone(timedelta(hours=8))


def api_error(
    status_code: int,
    code: str,
    message: str,
    details: Optional[object] = None,
) -> HTTPException:
    """构造与现有 main.py 一致的业务异常。"""

    return HTTPException(
        status_code=status_code,
        detail={
            "request_id": str(uuid.uuid4()),
            "code": code,
            "message": message,
            "details": details,
        },
    )


def require_paid_bill(
    db,
    item_type: str,
    item_id: int,
    *,
    label: str,
) -> None:
    """校验业务单据已缴费，未缴费时统一返回 PAYMENT_REQUIRED。

    收费前置规则（2026-12 组内拍板）：
        挂号费 → 接诊前必须已缴；
        检查费 → 影像登记 / 上传前必须已缴；
        药费   → 发药前必须已缴。
    """

    paid = (
        db.query(Bill.id)
        .filter(
            func.upper(Bill.item_type) == item_type.upper(),
            Bill.item_id == item_id,
            func.upper(Bill.pay_status) == "PAID",
        )
        .first()
    )
    if paid is None:
        raise api_error(
            status.HTTP_400_BAD_REQUEST,
            "PAYMENT_REQUIRED",
            f"{label}尚未缴费，请先到收费处完成缴费",
            {"item_type": item_type, "item_id": item_id},
        )


def to_china_datetime(value: Optional[datetime]):
    """把数据库中无时区的 UTC 时间转成东八区 ISO 字符串。"""

    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(CHINA_TZ)


def normalize_role(value: str) -> str:
    """校验并归一化角色值。"""

    role = str(value or "").strip().upper()
    if role not in _ROLE_RANK:
        raise api_error(
            status.HTTP_400_BAD_REQUEST,
            "INVALID_ROLE",
            "角色必须是 ADMIN / DOCTOR / TECHNICIAN / PHARMACIST / CASHIER 之一",
        ) from None
    return role


def parse_iso_date(value: Optional[str], field_name: str = "日期") -> Optional[date]:
    """把前端传来的 YYYY-MM-DD 字符串转为 date，空值按 None 处理。"""

    if value is None or not str(value).strip():
        return None
    raw = str(value).strip()
    try:
        return date.fromisoformat(raw)
    except ValueError:
        raise api_error(
            status.HTTP_400_BAD_REQUEST,
            "INVALID_VALUE",
            f"{field_name} 必须是 YYYY-MM-DD 格式",
            {"value": raw},
        ) from None


def normalize_enum(
    value: str,
    allowed: set[str],
    field_name: str,
    default: Optional[str] = None,
) -> str:
    """校验枚举字段。"""

    raw = str(value or "").strip().upper()
    if not raw and default is not None:
        return default
    if raw not in allowed:
        raise api_error(
            status.HTTP_400_BAD_REQUEST,
            "INVALID_VALUE",
            f"{field_name} 取值不合法",
            {"allowed": sorted(allowed)},
        ) from None
    return raw


def get_or_404(db, model, object_id: int, label: str = "记录"):
    """按主键查询记录，不存在时抛出统一 404 错误。"""

    item = db.get(model, object_id)
    if item is None:
        raise api_error(
            status.HTTP_404_NOT_FOUND,
            "NOT_FOUND",
            f"{label}不存在",
            {"id": object_id},
        ) from None
    return item


def next_number(db, model, column, prefix: str, width: int = 5) -> str:
    """按前缀生成不重复的业务编号，例如 P20260001。"""

    last = db.query(func.max(column)).filter(column.like(f"{prefix}%")).scalar()
    sequence = 1
    if last:
        raw = str(last)
        tail = raw[len(prefix) :] if raw.startswith(prefix) else raw
        match = re.search(r"(\d+)$", tail)
        if match:
            sequence = int(match.group(1)) + 1
    return f"{prefix}{sequence:0{width}d}"
