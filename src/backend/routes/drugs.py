"""药房管理路由（D0 契约：ADMIN / PHARMACIST）。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from src.backend.database import Drug, Prescription, get_db
from src.backend.hospital_common import (
    api_error,
    get_or_404,
    require_roles,
    to_china_datetime,
)
from src.backend.schemas import DrugCreate, DrugUpdate

router = APIRouter(
    prefix="/api/drugs",
    tags=["医院管理-药房"],
    dependencies=[Depends(require_roles("ADMIN", "PHARMACIST"))],
)

LOW_STOCK_THRESHOLD = 10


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
def dispense_drug(drug_id: int) -> dict:
    """已停用：发药必须由医生处方发起，禁止手填就诊 ID / 直接标记已缴费。"""

    raise api_error(
        status.HTTP_400_BAD_REQUEST,
        "DISPENSE_REQUIRES_PRESCRIPTION",
        "请在「处方发药」页面按医生处方发药，药房不再支持直接发药",
        {"drug_id": drug_id, "endpoint": "/api/prescriptions/{id}/dispense"},
    ) from None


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
