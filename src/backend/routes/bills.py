"""收费管理路由（D0 契约：ADMIN / CASHIER）。"""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import String, func
from sqlalchemy.orm import Session

from src.backend.database import (
    Bill,
    Drug,
    ExamOrder,
    Patient,
    Prescription,
    Registration,
    User,
    get_db,
)
from src.backend.hospital_common import (
    api_error,
    get_or_404,
    normalize_enum,
    require_roles,
    to_china_datetime,
)
from src.backend.schemas import BillCreate, BillUpdate

router = APIRouter(
    prefix="/api/bills",
    tags=["医院管理-收费"],
    dependencies=[Depends(require_roles("ADMIN", "CASHIER"))],
)

ITEM_TYPES = {"REGISTRATION", "EXAM", "DRUG"}
PAY_STATUSES = {"UNPAID", "PAID"}


def _utc_now_naive() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _item_desc(db: Session, item_type: str, item_id: int) -> str | None:
    if item_type == "REGISTRATION":
        item = db.get(Registration, item_id)
        return item.reg_no if item else None
    if item_type == "EXAM":
        item = db.get(ExamOrder, item_id)
        return item.order_no if item else None
    if item_type == "DRUG":
        item = db.get(Prescription, item_id)
        if item:
            drug = db.get(Drug, item.drug_id)
            return f"处方 #{item.id}" + (f" · {drug.name}" if drug else "")
        drug = db.get(Drug, item_id)
        return drug.name if drug else None
    return None


def _to_dict(item: Bill, db: Session) -> dict:
    patient = db.get(Patient, item.patient_id)
    cashier = db.get(User, item.cashier_id) if item.cashier_id else None
    return {
        "id": item.id,
        "patient_id": item.patient_id,
        "patient_name": patient.name_masked if patient else None,
        "patient_no": patient.patient_no if patient else None,
        "item_type": item.item_type,
        "item_id": item.item_id,
        "item_desc": _item_desc(db, item.item_type, item.item_id),
        "amount": round(float(item.amount), 2),
        "pay_status": item.pay_status,
        "paid_at": to_china_datetime(item.paid_at),
        "cashier_id": item.cashier_id,
        "cashier_name": (cashier.full_name or cashier.username) if cashier else None,
        "created_at": to_china_datetime(item.created_at),
    }


def _validate_item(db: Session, item_type: str, item_id: int) -> None:
    if item_type == "REGISTRATION" and db.get(Registration, item_id) is None:
        raise api_error(
            status.HTTP_400_BAD_REQUEST,
            "ITEM_NOT_FOUND",
            "挂号项目不存在",
        ) from None
    if item_type == "EXAM" and db.get(ExamOrder, item_id) is None:
        raise api_error(
            status.HTTP_400_BAD_REQUEST,
            "ITEM_NOT_FOUND",
            "检查项目不存在",
        ) from None
    if item_type == "DRUG":
        if db.get(Prescription, item_id) is None and db.get(Drug, item_id) is None:
            raise api_error(
                status.HTTP_400_BAD_REQUEST,
                "ITEM_NOT_FOUND",
                "药品或处方项目不存在",
            ) from None


def _check_duplicate(
    db: Session, *, patient_id: int, item_type: str, item_id: int, exclude_id: int | None = None
) -> None:
    query = db.query(Bill).filter(
        Bill.patient_id == patient_id,
        Bill.item_type == item_type,
        Bill.item_id == item_id,
    )
    if exclude_id is not None:
        query = query.filter(Bill.id != exclude_id)
    if query.first():
        raise api_error(
            status.HTTP_400_BAD_REQUEST,
            "BILL_EXISTS",
            "该项目已存在收费记录，请勿重复创建",
        ) from None


@router.get("/summary")
def bill_summary(db: Session = Depends(get_db)) -> dict:
    """收费汇总，用于收费页 KPI。"""

    total = db.query(func.count(Bill.id)).scalar() or 0
    paid_count = (
        db.query(func.count(Bill.id)).filter(Bill.pay_status == "PAID").scalar() or 0
    )
    unpaid_count = (
        db.query(func.count(Bill.id)).filter(Bill.pay_status == "UNPAID").scalar() or 0
    )
    paid_amount = (
        db.query(func.coalesce(func.sum(Bill.amount), 0.0))
        .filter(Bill.pay_status == "PAID")
        .scalar()
        or 0.0
    )
    unpaid_amount = (
        db.query(func.coalesce(func.sum(Bill.amount), 0.0))
        .filter(Bill.pay_status == "UNPAID")
        .scalar()
        or 0.0
    )
    by_type_rows = db.query(Bill.item_type, func.count(Bill.id)).group_by(Bill.item_type).all()
    return {
        "total": total,
        "paid_count": paid_count,
        "unpaid_count": unpaid_count,
        "paid_amount": round(float(paid_amount), 2),
        "unpaid_amount": round(float(unpaid_amount), 2),
        "by_type": {str(key): count for key, count in by_type_rows},
    }


@router.get("")
def list_bills(
    keyword: str = Query(default="", max_length=64),
    pay_status: str = Query(default="", max_length=16),
    item_type: str = Query(default="", max_length=16),
    patient_id: int | None = Query(default=None),
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=50),
    db: Session = Depends(get_db),
) -> dict:
    """分页查询收费流水。"""

    query = db.query(Bill)
    if keyword.strip():
        pattern = f"%{keyword.strip()}%"
        patient_ids = db.query(Patient.id).filter(
            Patient.patient_no.like(pattern) | Patient.name_masked.like(pattern)
        )
        query = query.filter(
            func.cast(Bill.id, String).like(pattern)
            | (
                (Bill.item_type == "REGISTRATION")
                & Bill.item_id.in_(
                    db.query(Registration.id).filter(Registration.reg_no.like(pattern))
                )
            )
            | (
                (Bill.item_type == "EXAM")
                & Bill.item_id.in_(
                    db.query(ExamOrder.id).filter(ExamOrder.order_no.like(pattern))
                )
            )
            | Bill.patient_id.in_(patient_ids)
        )
    if pay_status.strip():
        query = query.filter(
            func.upper(Bill.pay_status) == pay_status.strip().upper()
        )
    if item_type.strip():
        query = query.filter(func.upper(Bill.item_type) == item_type.strip().upper())
    if patient_id is not None:
        query = query.filter(Bill.patient_id == patient_id)

    total = query.count()
    items = (
        query.order_by(Bill.created_at.desc(), Bill.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return {
        "page": page,
        "page_size": page_size,
        "total": total,
        "items": [_to_dict(item, db) for item in items],
    }


@router.get("/{bill_id}")
def get_bill(bill_id: int, db: Session = Depends(get_db)) -> dict:
    return _to_dict(get_or_404(db, Bill, bill_id, "账单"), db)


@router.post("", status_code=status.HTTP_201_CREATED)
def create_bill(payload: BillCreate, db: Session = Depends(get_db)) -> dict:
    """创建账单，状态强制为 UNPAID。"""

    if db.get(Patient, payload.patient_id) is None:
        raise api_error(
            status.HTTP_400_BAD_REQUEST,
            "PATIENT_NOT_FOUND",
            "患者不存在",
        ) from None

    item_type = normalize_enum(payload.item_type, ITEM_TYPES, "收费类型")
    _validate_item(db, item_type, payload.item_id)
    _check_duplicate(
        db,
        patient_id=payload.patient_id,
        item_type=item_type,
        item_id=payload.item_id,
    )

    item = Bill(
        patient_id=payload.patient_id,
        item_type=item_type,
        item_id=payload.item_id,
        amount=round(float(payload.amount), 2),
        pay_status="UNPAID",
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return _to_dict(item, db)


@router.put("/{bill_id}")
def update_bill(bill_id: int, payload: BillUpdate, db: Session = Depends(get_db)) -> dict:
    """仅未缴费账单可修改。"""

    item = get_or_404(db, Bill, bill_id, "账单")
    if item.pay_status == "PAID":
        raise api_error(
            status.HTTP_400_BAD_REQUEST,
            "BILL_ALREADY_PAID",
            "已缴费账单不能修改",
        ) from None

    updates = payload.model_dump(exclude_unset=True)
    patient_id = updates.get("patient_id") or item.patient_id
    item_type = normalize_enum(
        str(updates.get("item_type") or item.item_type), ITEM_TYPES, "收费类型"
    )
    item_id = updates.get("item_id") or item.item_id
    amount = updates.get("amount")

    if db.get(Patient, patient_id) is None:
        raise api_error(
            status.HTTP_400_BAD_REQUEST,
            "PATIENT_NOT_FOUND",
            "患者不存在",
        ) from None
    _validate_item(db, item_type, item_id)
    _check_duplicate(
        db,
        patient_id=patient_id,
        item_type=item_type,
        item_id=item_id,
        exclude_id=bill_id,
    )

    item.patient_id = patient_id
    item.item_type = item_type
    item.item_id = item_id
    if amount is not None:
        item.amount = round(float(amount), 2)

    db.commit()
    db.refresh(item)
    return _to_dict(item, db)


@router.post("/{bill_id}/pay")
def pay_bill(
    bill_id: int,
    current_user: User = Depends(require_roles("ADMIN", "CASHIER")),
    db: Session = Depends(get_db),
) -> dict:
    """缴费：幂等保护，同时回写检查单 / 处方的支付状态。"""

    item = get_or_404(db, Bill, bill_id, "账单")
    if item.pay_status == "PAID":
        raise api_error(
            status.HTTP_400_BAD_REQUEST,
            "BILL_ALREADY_PAID",
            "该账单已缴费，请勿重复操作",
            {"bill_id": bill_id},
        ) from None

    item.pay_status = "PAID"
    item.paid_at = _utc_now_naive()
    item.cashier_id = current_user.id

    if item.item_type == "EXAM":
        order = db.get(ExamOrder, item.item_id)
        if order:
            order.pay_status = "PAID"
    elif item.item_type == "DRUG":
        prescription = db.get(Prescription, item.item_id)
        if prescription:
            prescription.pay_status = "PAID"

    db.commit()
    db.refresh(item)
    return {
        "message": "缴费成功",
        "bill": _to_dict(item, db),
    }


@router.delete("/{bill_id}")
def delete_bill(bill_id: int, db: Session = Depends(get_db)) -> dict:
    """仅未缴费账单可删除。"""

    item = get_or_404(db, Bill, bill_id, "账单")
    if item.pay_status == "PAID":
        raise api_error(
            status.HTTP_400_BAD_REQUEST,
            "BILL_ALREADY_PAID",
            "已缴费账单不能删除",
        ) from None

    db.delete(item)
    db.commit()
    return {"message": "账单已删除"}
