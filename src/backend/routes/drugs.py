"""药房管理路由（D0 契约：ADMIN / PHARMACIST）。"""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import func, text
from sqlalchemy.orm import Session

from src.backend.database import (
    Bill,
    Drug,
    Patient,
    Prescription,
    Registration,
    User,
    Visit,
    get_db,
)
from src.backend.hospital_common import (
    api_error,
    get_or_404,
    normalize_enum,
    require_roles,
    to_china_datetime,
)
from src.backend.schemas import DrugCreate, DrugDispense, DrugUpdate

router = APIRouter(
    prefix="/api/drugs",
    tags=["医院管理-药房"],
    dependencies=[Depends(require_roles("ADMIN", "PHARMACIST"))],
)

LOW_STOCK_THRESHOLD = 10
PAY_STATUSES = {"UNPAID", "PAID"}


def _to_dict(item: Drug) -> dict:
    return {
        "id": item.id,
        "name": item.name,
        "spec": item.spec,
        "price": round(float(item.price), 2),
        "stock": item.stock,
        "is_low_stock": item.stock <= LOW_STOCK_THRESHOLD,
        "created_at": to_china_datetime(item.created_at),
    }


@router.get("/summary")
def drug_summary(db: Session = Depends(get_db)) -> dict:
    """药房库存汇总。"""

    total = db.query(func.count(Drug.id)).scalar() or 0
    low_stock = (
        db.query(func.count(Drug.id))
        .filter(Drug.stock <= LOW_STOCK_THRESHOLD, Drug.stock > 0)
        .scalar()
        or 0
    )
    out_of_stock = (
        db.query(func.count(Drug.id)).filter(Drug.stock <= 0).scalar() or 0
    )
    stock_value = (
        db.query(func.coalesce(func.sum(Drug.price * Drug.stock), 0.0)).scalar() or 0.0
    )
    return {
        "total": total,
        "low_stock": low_stock,
        "out_of_stock": out_of_stock,
        "stock_value": round(float(stock_value), 2),
        "threshold": LOW_STOCK_THRESHOLD,
    }


@router.get("")
def list_drugs(
    keyword: str = Query(default="", max_length=64),
    low_stock: bool = Query(default=False),
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=50),
    db: Session = Depends(get_db),
) -> dict:
    """分页查询药品目录，支持库存预警筛选。"""

    query = db.query(Drug)
    if keyword.strip():
        pattern = f"%{keyword.strip()}%"
        query = query.filter(Drug.name.like(pattern) | func.coalesce(Drug.spec, "").like(pattern))
    if low_stock:
        query = query.filter(Drug.stock <= LOW_STOCK_THRESHOLD)

    total = query.count()
    items = (
        query.order_by(Drug.id)
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return {
        "page": page,
        "page_size": page_size,
        "total": total,
        "items": [_to_dict(item) for item in items],
    }


@router.get("/{drug_id}")
def get_drug(drug_id: int, db: Session = Depends(get_db)) -> dict:
    return _to_dict(get_or_404(db, Drug, drug_id, "药品"))


@router.post("", status_code=status.HTTP_201_CREATED)
def create_drug(payload: DrugCreate, db: Session = Depends(get_db)) -> dict:
    item = Drug(
        name=payload.name.strip(),
        spec=payload.spec.strip() if payload.spec else None,
        price=round(float(payload.price), 2),
        stock=payload.stock,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return _to_dict(item)


@router.put("/{drug_id}")
def update_drug(drug_id: int, payload: DrugUpdate, db: Session = Depends(get_db)) -> dict:
    item = get_or_404(db, Drug, drug_id, "药品")
    updates = payload.model_dump(exclude_unset=True)
    for field in ("name", "spec", "price", "stock"):
        if field in updates and updates[field] is not None:
            value = updates[field]
            if field in ("name", "spec"):
                value = str(value).strip() or None
            elif field == "price":
                value = round(float(value), 2)
            setattr(item, field, value)

    db.commit()
    db.refresh(item)
    return _to_dict(item)


@router.post("/{drug_id}/dispense")
def dispense_drug(
    drug_id: int,
    payload: DrugDispense,
    current_user: User = Depends(require_roles("ADMIN", "PHARMACIST")),
    db: Session = Depends(get_db),
) -> dict:
    """发药：原子扣库存，库存不足立即拒绝，并写入处方与账单。"""

    drug = get_or_404(db, Drug, drug_id, "药品")
    visit = db.get(Visit, payload.visit_id)
    if visit is None:
        raise api_error(
            status.HTTP_400_BAD_REQUEST,
            "VISIT_NOT_FOUND",
            "发药必须关联有效的就诊记录",
            {"visit_id": payload.visit_id},
        ) from None

    pay_status = normalize_enum(payload.pay_status, PAY_STATUSES, "支付状态", "UNPAID")

    result = db.execute(
        text(
            "UPDATE drugs SET stock = stock - :quantity "
            "WHERE id = :drug_id AND stock >= :quantity"
        ),
        {"quantity": payload.quantity, "drug_id": drug_id},
    )
    if result.rowcount == 0:
        db.rollback()
        raise api_error(
            status.HTTP_400_BAD_REQUEST,
            "INSUFFICIENT_STOCK",
            "药品库存不足，无法发药",
            {"drug_id": drug_id, "requested": payload.quantity, "available": drug.stock},
        ) from None

    prescription = Prescription(
        visit_id=visit.id,
        doctor_id=visit.doctor_id,
        drug_id=drug_id,
        quantity=payload.quantity,
        usage=payload.usage.strip() if payload.usage else None,
        status="DISPENSED",
        pay_status=pay_status,
    )
    db.add(prescription)
    db.flush()

    amount = round(float(drug.price) * payload.quantity, 2)
    bill = Bill(
        patient_id=None,
        item_type="DRUG",
        item_id=prescription.id,
        amount=amount,
        pay_status=pay_status,
        paid_at=datetime.now(timezone.utc).replace(tzinfo=None) if pay_status == "PAID" else None,
        cashier_id=current_user.id if pay_status == "PAID" else None,
    )
    # 账单必须绑定患者：优先使用请求中的 patient_id，其次从就诊反查挂号。
    registration = (
        db.get(Registration, visit.registration_id) if visit is not None else None
    )
    patient_id = payload.patient_id or (registration.patient_id if registration else None)
    if patient_id is None or db.get(Patient, patient_id) is None:
        db.rollback()
        raise api_error(
            status.HTTP_400_BAD_REQUEST,
            "PATIENT_REQUIRED",
            "发药必须提供有效患者（patient_id 或可追溯的 visit_id）",
        ) from None
    bill.patient_id = patient_id

    db.add(bill)
    try:
        db.commit()
        db.refresh(drug)
    except Exception:
        db.rollback()
        raise
    return {
        "message": "发药成功",
        "drug": _to_dict(drug),
        "prescription_id": prescription.id,
        "bill_id": bill.id,
    }


@router.delete("/{drug_id}")
def delete_drug(drug_id: int, db: Session = Depends(get_db)) -> dict:
    """删除未被处方引用的药品。"""

    item = get_or_404(db, Drug, drug_id, "药品")
    if db.query(Prescription).filter(Prescription.drug_id == drug_id).first():
        raise api_error(
            status.HTTP_400_BAD_REQUEST,
            "DRUG_IN_USE",
            "该药品已有发药记录，不能删除",
        ) from None

    db.delete(item)
    db.commit()
    return {"message": "药品已删除"}
