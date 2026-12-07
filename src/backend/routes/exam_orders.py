"""检查申请管理路由（D0 契约：影像 / 检验申请单）。

医生在就诊中开具检查申请，自动生成待缴费的检查费账单；
技师可查看待执行申请。状态机：ORDERED → EXECUTED → REPORTED。
"""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import func, true
from sqlalchemy.orm import Session

from src.backend.auth import get_current_user
from src.backend.database import (
    Bill,
    ExamOrder,
    Patient,
    Registration,
    User,
    Visit,
    get_db,
)
from src.backend.hospital_common import (
    api_error,
    get_or_404,
    next_number,
    normalize_enum,
    require_roles,
    to_china_datetime,
)
from src.backend.schemas import ExamOrderCreate, ExamOrderUpdate

router = APIRouter(
    prefix="/api/exam-orders",
    tags=["医院管理-检查申请"],
    dependencies=[Depends(require_roles("ADMIN", "DOCTOR", "TECHNICIAN"))],
)

EXAM_TYPES = {"IMAGE", "LAB"}
EXAM_STATUSES = {"ORDERED", "EXECUTED", "REPORTED"}
EXAM_FEE = 120.0


def _is_writer(current_user: User) -> bool:
    """仅管理员与医生可开具 / 修改 / 删除检查申请，技师只读。"""

    role = str(getattr(current_user, "role", "DOCTOR") or "DOCTOR").upper()
    return role in {"ADMIN", "DOCTOR"}


def _require_writer(current_user: User) -> None:
    if not _is_writer(current_user):
        raise api_error(
            status.HTTP_403_FORBIDDEN,
            "FORBIDDEN",
            "仅医生或管理员可操作检查申请",
        ) from None


def _resolve_patient(db: Session, visit: Visit) -> Patient | None:
    registration = db.get(Registration, visit.registration_id)
    if registration is None:
        return None
    return db.get(Patient, registration.patient_id)


def _to_order_dict(order: ExamOrder, db: Session) -> dict:
    visit = db.get(Visit, order.visit_id)
    doctor = db.get(User, order.doctor_id)
    patient = _resolve_patient(db, visit) if visit else None
    bill = (
        db.query(Bill)
        .filter(Bill.item_type == "EXAM", Bill.item_id == order.id)
        .first()
    )
    return {
        "id": order.id,
        "order_no": order.order_no,
        "visit_id": order.visit_id,
        "patient_id": patient.id if patient else None,
        "patient_name": patient.name_masked if patient else None,
        "patient_no": patient.patient_no if patient else None,
        "doctor_id": order.doctor_id,
        "doctor_name": (doctor.full_name or doctor.username) if doctor else None,
        "exam_type": order.exam_type,
        "item": order.item,
        "status": order.status,
        "pay_status": order.pay_status,
        "bill_id": bill.id if bill else None,
        "amount": round(float(bill.amount), 2) if bill else None,
        "created_at": to_china_datetime(order.created_at),
    }


@router.get("")
def list_exam_orders(
    keyword: str = Query(default="", max_length=64),
    exam_type: str = Query(default="", max_length=16),
    order_status: str = Query(default="", alias="status", max_length=16),
    visit_id: int | None = Query(default=None),
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=50),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """分页查询检查申请；医生只看到自己开具的，技师查看全部待执行。"""

    role = str(getattr(current_user, "role", "DOCTOR") or "DOCTOR").upper()
    query = db.query(ExamOrder)
    if role == "DOCTOR":
        query = query.filter(ExamOrder.doctor_id == current_user.id)

    if keyword.strip():
        pattern = f"%{keyword.strip()}%"
        query = query.filter(
            ExamOrder.order_no.like(pattern) | ExamOrder.item.like(pattern)
        )
    if exam_type.strip():
        query = query.filter(func.upper(ExamOrder.exam_type) == exam_type.strip().upper())
    if order_status.strip():
        query = query.filter(func.upper(ExamOrder.status) == order_status.strip().upper())
    if visit_id is not None:
        query = query.filter(ExamOrder.visit_id == visit_id)

    total = query.count()
    items = (
        query.order_by(ExamOrder.created_at.desc(), ExamOrder.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return {
        "page": page,
        "page_size": page_size,
        "total": total,
        "items": [_to_order_dict(item, db) for item in items],
    }


@router.get("/{order_id}")
def get_exam_order(
    order_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """返回单条检查申请详情。"""

    order = get_or_404(db, ExamOrder, order_id, "检查申请")
    role = str(getattr(current_user, "role", "DOCTOR") or "DOCTOR").upper()
    if role == "DOCTOR" and order.doctor_id != current_user.id:
        raise api_error(
            status.HTTP_403_FORBIDDEN,
            "FORBIDDEN",
            "只能查看自己开具的检查申请",
            {"order_id": order_id},
        ) from None
    return _to_order_dict(order, db)


@router.post("", status_code=status.HTTP_201_CREATED)
def create_exam_order(
    payload: ExamOrderCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """开具检查申请，并自动生成待缴费的检查费账单。"""

    _require_writer(current_user)

    visit = get_or_404(db, Visit, payload.visit_id, "就诊记录")
    registration = db.get(Registration, visit.registration_id)
    role = str(getattr(current_user, "role", "DOCTOR") or "DOCTOR").upper()
    if role != "ADMIN" and registration and registration.doctor_id != current_user.id:
        raise api_error(
            status.HTTP_403_FORBIDDEN,
            "FORBIDDEN",
            "只能为本人接诊的患者开具检查申请",
            {"visit_id": visit.id},
        ) from None

    exam_type = normalize_enum(payload.exam_type, EXAM_TYPES, "检查类型", default="IMAGE")
    patient = _resolve_patient(db, visit)
    if patient is None:
        raise api_error(
            status.HTTP_400_BAD_REQUEST,
            "PATIENT_NOT_FOUND",
            "就诊记录缺少患者信息",
            {"visit_id": visit.id},
        ) from None

    today = datetime.now(timezone.utc).strftime("%Y%m%d")
    prefix = "E" if exam_type == "IMAGE" else "L"
    order_no = next_number(db, ExamOrder, ExamOrder.order_no, f"{prefix}{today}", width=4)

    order = ExamOrder(
        order_no=order_no,
        visit_id=visit.id,
        exam_type=exam_type,
        item=payload.item.strip(),
        doctor_id=current_user.id,
        status="ORDERED",
        pay_status="UNPAID",
    )
    db.add(order)
    db.flush()

    bill = Bill(
        patient_id=patient.id,
        item_type="EXAM",
        item_id=order.id,
        amount=EXAM_FEE,
        pay_status="UNPAID",
    )
    db.add(bill)
    db.commit()
    db.refresh(order)

    return {
        "message": "检查申请已开具，请患者缴费后到相应科室检查",
        "order": _to_order_dict(order, db),
    }


@router.put("/{order_id}")
def update_exam_order(
    order_id: int,
    payload: ExamOrderUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """修改尚未执行的检查申请。"""

    _require_writer(current_user)
    order = get_or_404(db, ExamOrder, order_id, "检查申请")
    if order.status != "ORDERED":
        raise api_error(
            status.HTTP_400_BAD_REQUEST,
            "EXAM_ORDER_STATUS_INVALID",
            "仅未执行的检查申请可以修改",
            {"status": order.status},
        ) from None

    updates = payload.model_dump(exclude_unset=True)
    if "exam_type" in updates and updates["exam_type"] is not None:
        order.exam_type = normalize_enum(updates["exam_type"], EXAM_TYPES, "检查类型")
    if "item" in updates and updates["item"] is not None:
        order.item = updates["item"].strip()

    db.commit()
    db.refresh(order)
    return {"message": "检查申请已更新", "order": _to_order_dict(order, db)}


@router.delete("/{order_id}")
def delete_exam_order(
    order_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """删除未执行且未缴费的检查申请。"""

    _require_writer(current_user)
    order = get_or_404(db, ExamOrder, order_id, "检查申请")
    if order.status != "ORDERED":
        raise api_error(
            status.HTTP_400_BAD_REQUEST,
            "EXAM_ORDER_STATUS_INVALID",
            "仅未执行的检查申请可以删除",
            {"status": order.status},
        ) from None

    bill = (
        db.query(Bill)
        .filter(Bill.item_type == "EXAM", Bill.item_id == order.id)
        .first()
    )
    if bill and bill.pay_status == "PAID":
        raise api_error(
            status.HTTP_400_BAD_REQUEST,
            "BILL_ALREADY_PAID",
            "检查费已缴纳，不能删除检查申请",
        ) from None

    if bill:
        db.delete(bill)
    db.delete(order)
    db.commit()
    return {"message": "检查申请已删除"}
