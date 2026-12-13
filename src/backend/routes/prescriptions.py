"""处方发药路由（D0 契约：药房按医生处方发药）。

业务主线：
    医生在就诊中开具处方（``POST /api/registrations/{id}/prescription``）
    → 处方与药费账单均为 UNPAID
    → 收费处缴清药费（``POST /api/bills/{id}/pay`` 回写处方 pay_status）
    → 药师在「处方发药」页按处方发药
    → 原子扣减库存、处方推进到 DISPENSED，复用原处方与原账单，不新建任何记录。

角色约定（见 docs/D0_接口契约.md）：
    - ADMIN / PHARMACIST：查看处方、发药
    - 医生只需在病历详情查看自己开具的处方，不进入本路由。
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import func, or_, text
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
    require_paid_bill,
    require_roles,
    to_china_datetime,
)

router = APIRouter(
    prefix="/api/prescriptions",
    tags=["医院管理-处方发药"],
    dependencies=[Depends(require_roles("ADMIN", "PHARMACIST"))],
)

PRESCRIPTION_STATUSES = {"ORDERED", "DISPENSED"}


def _bill_for_prescription(db: Session, prescription_id: int) -> Bill | None:
    return (
        db.query(Bill)
        .filter(Bill.item_type == "DRUG", Bill.item_id == prescription_id)
        .first()
    )


def _to_dict(item: Prescription, db: Session) -> dict:
    """展开处方为药师可直接核对的患者 / 药品 / 缴费信息。"""

    visit = db.get(Visit, item.visit_id)
    registration = db.get(Registration, visit.registration_id) if visit else None
    patient = db.get(Patient, registration.patient_id) if registration else None
    doctor = db.get(User, item.doctor_id)
    drug = db.get(Drug, item.drug_id)
    bill = _bill_for_prescription(db, item.id)
    pay_status = "PAID" if bill and str(bill.pay_status).upper() == "PAID" else "UNPAID"

    return {
        "id": item.id,
        "visit_id": item.visit_id,
        "registration_id": registration.id if registration else None,
        "reg_no": registration.reg_no if registration else None,
        "patient_id": patient.id if patient else None,
        "patient_no": patient.patient_no if patient else None,
        "patient_name": patient.name_masked if patient else None,
        "doctor_name": (doctor.full_name or doctor.username) if doctor else None,
        "drug_id": item.drug_id,
        "drug_name": drug.name if drug else None,
        "drug_spec": drug.spec if drug else None,
        "quantity": item.quantity,
        "usage": item.usage,
        "status": item.status,
        "pay_status": pay_status,
        "bill_id": bill.id if bill else None,
        "amount": round(float(bill.amount), 2) if bill else None,
        "stock": drug.stock if drug else None,
        "created_at": to_china_datetime(item.created_at),
        # 前端据此决定「发药」按钮是否可用：待发药 + 药费已缴清。
        "can_dispense": str(item.status).upper() == "ORDERED" and pay_status == "PAID",
    }


@router.get("")
def list_prescriptions(
    keyword: str = Query(default="", max_length=64),
    prescription_status: str = Query(default="", alias="status", max_length=16),
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=50),
    db: Session = Depends(get_db),
) -> dict:
    """分页查询处方；默认按状态筛选（前端默认只看待发药）。"""

    query = (
        db.query(Prescription)
        .join(Visit, Prescription.visit_id == Visit.id)
        .join(Registration, Visit.registration_id == Registration.id)
        .join(Patient, Registration.patient_id == Patient.id)
        .outerjoin(Drug, Prescription.drug_id == Drug.id)
    )

    if keyword.strip():
        pattern = f"%{keyword.strip()}%"
        query = query.filter(
            or_(
                Patient.name_masked.like(pattern),
                Patient.patient_no.like(pattern),
                Registration.reg_no.like(pattern),
                Drug.name.like(pattern),
            )
        )
    if prescription_status.strip():
        query = query.filter(
            func.upper(Prescription.status) == prescription_status.strip().upper()
        )

    total = query.count()
    items = (
        query.order_by(Prescription.created_at.desc(), Prescription.id.desc())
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


@router.get("/{prescription_id}")
def get_prescription(prescription_id: int, db: Session = Depends(get_db)) -> dict:
    """返回单条处方详情。"""

    return _to_dict(
        get_or_404(db, Prescription, prescription_id, "处方"),
        db,
    )


@router.post("/{prescription_id}/dispense")
def dispense_prescription(prescription_id: int, db: Session = Depends(get_db)) -> dict:
    """按医生处方发药：校验已缴费、原子扣库存，复用原处方与原账单。"""

    item = get_or_404(db, Prescription, prescription_id, "处方")
    if str(item.status).upper() not in PRESCRIPTION_STATUSES:
        raise api_error(
            status.HTTP_400_BAD_REQUEST,
            "PRESCRIPTION_STATUS_INVALID",
            "处方状态异常，无法发药",
            {"status": item.status},
        ) from None
    if str(item.status).upper() == "DISPENSED":
        raise api_error(
            status.HTTP_400_BAD_REQUEST,
            "PRESCRIPTION_ALREADY_DISPENSED",
            "该处方已发药，请勿重复操作",
            {"prescription_id": item.id},
        ) from None

    require_paid_bill(db, "DRUG", item.id, label="药费")

    drug = get_or_404(db, Drug, item.drug_id, "药品")
    result = db.execute(
        text(
            "UPDATE drugs SET stock = stock - :quantity "
            "WHERE id = :drug_id AND stock >= :quantity"
        ),
        {"quantity": item.quantity, "drug_id": item.drug_id},
    )
    if result.rowcount == 0:
        db.rollback()
        raise api_error(
            status.HTTP_400_BAD_REQUEST,
            "INSUFFICIENT_STOCK",
            "药品库存不足，无法发药",
            {
                "drug_id": item.drug_id,
                "requested": item.quantity,
                "available": drug.stock,
            },
        ) from None

    item.status = "DISPENSED"
    try:
        db.commit()
        db.refresh(item)
        db.refresh(drug)
    except Exception:
        db.rollback()
        raise

    return {
        "message": "发药成功，已按处方扣减库存",
        "prescription": _to_dict(item, db),
        "stock": drug.stock,
    }
