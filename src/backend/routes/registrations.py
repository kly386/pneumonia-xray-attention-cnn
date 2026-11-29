"""挂号管理路由（D0 契约：ADMIN / DOCTOR）。"""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import func, true
from sqlalchemy.orm import Session

from src.backend.auth import get_current_user
from src.backend.database import (
    Bill,
    Department,
    Drug,
    Patient,
    Prescription,
    Registration,
    User,
    Visit,
    get_db,
)
from src.backend.hospital_common import (
    CHINA_TZ,
    api_error,
    get_or_404,
    next_number,
    normalize_enum,
    require_roles,
    to_china_datetime,
)
from src.backend.schemas import (
    PrescriptionOrderCreate,
    RegistrationCreate,
    RegistrationUpdate,
    VisitRecordUpdate,
)

router = APIRouter(
    prefix="/api/registrations",
    tags=["医院管理-挂号"],
    dependencies=[Depends(require_roles("ADMIN", "DOCTOR"))],
)

REGISTRATION_STATUSES = {"WAITING", "IN_PROGRESS", "DONE", "CANCELLED"}
REGISTRATION_FEE = 25.0


def _to_dict(item: Registration, db: Session) -> dict:
    patient = db.get(Patient, item.patient_id)
    doctor = db.get(User, item.doctor_id)
    department = db.get(Department, item.department_id)
    visit = db.query(Visit).filter(Visit.registration_id == item.id).first()
    bill = (
        db.query(Bill)
        .filter(Bill.item_type == "REGISTRATION", Bill.item_id == item.id)
        .first()
    )
    return {
        "id": item.id,
        "reg_no": item.reg_no,
        "patient_id": item.patient_id,
        "patient_name": patient.name_masked if patient else None,
        "patient_no": patient.patient_no if patient else None,
        "patient_gender": patient.gender if patient else None,
        "patient_birth_date": patient.birth_date if patient else None,
        "patient_phone": patient.phone if patient else None,
        "doctor_id": item.doctor_id,
        "doctor_name": (doctor.full_name or doctor.username) if doctor else None,
        "department_id": item.department_id,
        "department_name": department.name if department else None,
        "status": item.status,
        "reg_time": to_china_datetime(item.reg_time),
        "visit_id": visit.id if visit else None,
        "chief_complaint": visit.chief_complaint if visit else None,
        "present_illness": visit.present_illness if visit else None,
        "diagnosis": visit.diagnosis if visit else None,
        "bill_id": bill.id if bill else None,
        "created_at": to_china_datetime(item.created_at),
    }


def _get_related(
    db: Session, *, patient_id: int, doctor_id: int, department_id: int | None
) -> Department:
    if db.get(Patient, patient_id) is None:
        raise api_error(
            status.HTTP_400_BAD_REQUEST,
            "PATIENT_NOT_FOUND",
            "患者不存在",
            {"patient_id": patient_id},
        ) from None

    doctor = db.get(User, doctor_id)
    if doctor is None or str(doctor.role or "DOCTOR").upper() not in {"DOCTOR", "ADMIN"}:
        raise api_error(
            status.HTTP_400_BAD_REQUEST,
            "DOCTOR_NOT_FOUND",
            "接诊医生不存在或角色不是医生",
            {"doctor_id": doctor_id},
        ) from None

    if department_id is None:
        department_id = doctor.department_id
    department = db.get(Department, department_id) if department_id else None
    if department is None:
        raise api_error(
            status.HTTP_400_BAD_REQUEST,
            "DEPARTMENT_NOT_FOUND",
            "科室不存在，或医生尚未分配科室",
            {"department_id": department_id},
        ) from None
    return department


def _require_visit(db: Session, registration: Registration) -> Visit:
    visit = db.query(Visit).filter(Visit.registration_id == registration.id).first()
    if visit is None:
        raise api_error(
            status.HTTP_400_BAD_REQUEST,
            "VISIT_NOT_FOUND",
            "该挂号尚未接诊，没有就诊记录",
            {"registration_id": registration.id},
        ) from None
    return visit


def _require_visit_owner(
    registration: Registration, current_user: User
) -> None:
    """医生只能查看和处理自己名下的挂号，管理员可处理全部。"""

    role = str(getattr(current_user, "role", "DOCTOR") or "DOCTOR").upper()
    if role != "ADMIN" and registration.doctor_id != current_user.id:
        raise api_error(
            status.HTTP_403_FORBIDDEN,
            "FORBIDDEN",
            "只能处理自己名下的患者",
            {"registration_id": registration.id},
        ) from None


def _china_today_start_naive() -> datetime:
    """返回中国时区今天 00:00 对应的 UTC naive 时间，与库内时间口径一致。"""

    return (
        datetime.now(CHINA_TZ)
        .replace(hour=0, minute=0, second=0, microsecond=0)
        .astimezone(timezone.utc)
        .replace(tzinfo=None)
    )


@router.get("/summary")
def registration_summary(db: Session = Depends(get_db)) -> dict:
    """挂号状态统计。"""

    rows = (
        db.query(func.coalesce(Registration.status, "WAITING"), func.count(Registration.id))
        .group_by(func.coalesce(Registration.status, "WAITING"))
        .all()
    )
    today = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    today_count = (
        db.query(func.count(Registration.id))
        .filter(Registration.reg_time >= today)
        .scalar()
        or 0
    )
    return {
        "total": sum(count for _, count in rows),
        "today": today_count,
        "by_status": {str(key): count for key, count in rows},
    }


@router.get("/my-summary")
def my_registration_summary(
    all_doctors: bool = Query(default=False, alias="all"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """医生个人待办统计；管理员传 all=true 可查看全院口径。"""

    role = str(getattr(current_user, "role", "DOCTOR") or "DOCTOR").upper()
    scoped = all_doctors and role == "ADMIN"
    doctor_filter = Registration.doctor_id == current_user.id if not scoped else true()

    today = _china_today_start_naive()

    def count_status(status_value: str) -> int:
        return (
            db.query(func.count(Registration.id))
            .filter(doctor_filter, func.upper(Registration.status) == status_value)
            .scalar()
            or 0
        )

    # 契约内没有“归档”列，用“已完成但病历结论为空”表示待完善病历。
    pending_record = (
        db.query(func.count(Visit.id))
        .join(Registration, Registration.id == Visit.registration_id)
        .filter(
            (Registration.doctor_id == current_user.id) if not scoped else true(),
            func.upper(Visit.status) == "DONE",
            func.coalesce(Visit.diagnosis, "") == "",
        )
        .scalar()
        or 0
    )

    done_today = (
        db.query(func.count(Registration.id))
        .filter(
            doctor_filter,
            func.upper(Registration.status) == "DONE",
            Registration.reg_time >= today,
        )
        .scalar()
        or 0
    )

    return {
        "waiting": count_status("WAITING"),
        "in_progress": count_status("IN_PROGRESS"),
        "pending_record": pending_record,
        "done_today": done_today,
    }


@router.get("/prescribable-drugs")
def prescribable_drugs(db: Session = Depends(get_db)) -> dict:
    """医生开方用的药品目录只读视图，不开放药房库存管理权限。"""

    items = db.query(Drug).order_by(Drug.id).all()
    return {
        "items": [
            {
                "id": item.id,
                "name": item.name,
                "spec": item.spec,
                "price": round(float(item.price), 2),
                "stock": item.stock,
            }
            for item in items
        ]
    }


@router.get("")
def list_registrations(
    keyword: str = Query(default="", max_length=64),
    registration_status: str = Query(default="", alias="status", max_length=16),
    patient_id: int | None = Query(default=None),
    doctor_id: int | None = Query(default=None),
    department_id: int | None = Query(default=None),
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=50),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """分页查询挂号记录；医生只看到自己名下的患者。"""

    query = db.query(Registration)
    role = str(getattr(current_user, "role", "DOCTOR") or "DOCTOR").upper()
    if role != "ADMIN":
        query = query.filter(Registration.doctor_id == current_user.id)
    if keyword.strip():
        pattern = f"%{keyword.strip()}%"
        patient_ids = db.query(Patient.id).filter(
            Patient.patient_no.like(pattern) | Patient.name_masked.like(pattern)
        )
        query = query.filter(
            Registration.reg_no.like(pattern) | Registration.patient_id.in_(patient_ids)
        )
    if registration_status.strip():
        query = query.filter(
            func.upper(Registration.status) == registration_status.strip().upper()
        )
    if patient_id is not None:
        query = query.filter(Registration.patient_id == patient_id)
    if doctor_id is not None:
        query = query.filter(Registration.doctor_id == doctor_id)
    if department_id is not None:
        query = query.filter(Registration.department_id == department_id)

    total = query.count()
    items = (
        query.order_by(Registration.reg_time.desc(), Registration.id.desc())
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


@router.get("/{registration_id}")
def get_registration(
    registration_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    item = get_or_404(db, Registration, registration_id, "挂号记录")
    _require_visit_owner(item, current_user)
    return _to_dict(item, db)


@router.post("", status_code=status.HTTP_201_CREATED)
def create_registration(
    payload: RegistrationCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """新建挂号，并自动生成一条未缴费的挂号费账单。"""

    role = str(getattr(current_user, "role", "DOCTOR") or "DOCTOR").upper()
    if role != "ADMIN" and payload.doctor_id != current_user.id:
        raise api_error(
            status.HTTP_403_FORBIDDEN,
            "FORBIDDEN",
            "医生只能为自己新建挂号",
            {"doctor_id": payload.doctor_id},
        ) from None

    department = _get_related(
        db,
        patient_id=payload.patient_id,
        doctor_id=payload.doctor_id,
        department_id=payload.department_id,
    )
    today = datetime.now(timezone.utc).strftime("%Y%m%d")
    reg_no = next_number(db, Registration, Registration.reg_no, f"R{today}", width=4)

    item = Registration(
        reg_no=reg_no,
        patient_id=payload.patient_id,
        doctor_id=payload.doctor_id,
        department_id=department.id,
        status="WAITING",
    )
    bill = Bill(
        patient_id=payload.patient_id,
        item_type="REGISTRATION",
        item_id=0,
        amount=REGISTRATION_FEE,
        pay_status="UNPAID",
    )
    db.add(item)
    db.add(bill)
    db.flush()
    bill.item_id = item.id

    try:
        db.commit()
        db.refresh(item)
    except Exception:
        db.rollback()
        raise
    return _to_dict(item, db)


@router.put("/{registration_id}")
def update_registration(
    registration_id: int,
    payload: RegistrationUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """仅候诊状态可修改挂号信息。"""

    item = get_or_404(db, Registration, registration_id, "挂号记录")
    _require_visit_owner(item, current_user)
    if item.status != "WAITING":
        raise api_error(
            status.HTTP_400_BAD_REQUEST,
            "REGISTRATION_STATUS_INVALID",
            "仅候诊状态的挂号可以修改",
            {"status": item.status},
        ) from None

    updates = payload.model_dump(exclude_unset=True)
    patient_id = updates.get("patient_id") or item.patient_id
    doctor_id = updates.get("doctor_id") or item.doctor_id
    role = str(getattr(current_user, "role", "DOCTOR") or "DOCTOR").upper()
    if role != "ADMIN" and doctor_id != current_user.id:
        raise api_error(
            status.HTTP_403_FORBIDDEN,
            "FORBIDDEN",
            "医生不能把挂号转给其他医生",
            {"doctor_id": doctor_id},
        ) from None
    department_id = updates.get("department_id")
    department = _get_related(
        db,
        patient_id=patient_id,
        doctor_id=doctor_id,
        department_id=department_id,
    )

    item.patient_id = patient_id
    item.doctor_id = doctor_id
    item.department_id = department.id

    bill = (
        db.query(Bill)
        .filter(Bill.item_type == "REGISTRATION", Bill.item_id == item.id)
        .first()
    )
    if bill and bill.pay_status == "UNPAID":
        bill.patient_id = patient_id

    db.commit()
    db.refresh(item)
    return _to_dict(item, db)


@router.post("/{registration_id}/check-in")
def check_in(
    registration_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """接诊：创建唯一就诊记录，并把挂号状态推进到 IN_PROGRESS。"""

    item = get_or_404(db, Registration, registration_id, "挂号记录")
    _require_visit_owner(item, current_user)
    if item.status != "WAITING":
        raise api_error(
            status.HTTP_400_BAD_REQUEST,
            "REGISTRATION_STATUS_INVALID",
            "该挂号不能接诊（仅候诊状态可接诊）",
            {"status": item.status},
        ) from None

    visit = db.query(Visit).filter(Visit.registration_id == item.id).first()
    if visit is None:
        visit = Visit(
            registration_id=item.id,
            doctor_id=item.doctor_id,
            status="IN_PROGRESS",
        )
        db.add(visit)
    elif visit.status == "DONE":
        raise api_error(
            status.HTTP_400_BAD_REQUEST,
            "VISIT_ALREADY_DONE",
            "该挂号已有完成的就诊记录",
        ) from None

    item.status = "IN_PROGRESS"
    db.commit()
    db.refresh(item)
    return {
        "message": "接诊成功，已创建就诊记录",
        "registration": _to_dict(item, db),
    }


@router.post("/{registration_id}/record")
def save_medical_record(
    registration_id: int,
    payload: VisitRecordUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """医生书写电子病历；仅接诊中的本人患者可写。"""

    item = get_or_404(db, Registration, registration_id, "挂号记录")
    _require_visit_owner(item, current_user)
    visit = _require_visit(db, item)
    if item.status not in {"IN_PROGRESS", "DONE"}:
        raise api_error(
            status.HTTP_400_BAD_REQUEST,
            "REGISTRATION_STATUS_INVALID",
            "仅已接诊的患者可以书写病历",
            {"status": item.status},
        ) from None

    updates = payload.model_dump(exclude_unset=True)
    for field in ("chief_complaint", "present_illness", "diagnosis"):
        if field in updates and updates[field] is not None:
            setattr(visit, field, updates[field].strip() or None)

    db.commit()
    db.refresh(visit)
    return {"message": "病历已保存", "registration": _to_dict(item, db)}


@router.post("/{registration_id}/prescription", status_code=status.HTTP_201_CREATED)
def order_prescription(
    registration_id: int,
    payload: PrescriptionOrderCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """医生开处方：生成待缴费处方与药费账单，由药房发药时扣库存。"""

    item = get_or_404(db, Registration, registration_id, "挂号记录")
    _require_visit_owner(item, current_user)
    visit = _require_visit(db, item)
    if item.status not in {"IN_PROGRESS", "DONE"}:
        raise api_error(
            status.HTTP_400_BAD_REQUEST,
            "REGISTRATION_STATUS_INVALID",
            "仅已接诊的患者可以开具处方",
            {"status": item.status},
        ) from None

    drug = db.get(Drug, payload.drug_id)
    if drug is None:
        raise api_error(
            status.HTTP_400_BAD_REQUEST,
            "DRUG_NOT_FOUND",
            "药品不存在",
            {"drug_id": payload.drug_id},
        ) from None
    if drug.stock < payload.quantity:
        raise api_error(
            status.HTTP_400_BAD_REQUEST,
            "INSUFFICIENT_STOCK",
            "药品库存不足，无法开具处方",
            {"drug_id": drug.id, "stock": drug.stock, "required": payload.quantity},
        ) from None

    prescription = Prescription(
        visit_id=visit.id,
        doctor_id=current_user.id,
        drug_id=drug.id,
        quantity=payload.quantity,
        usage=payload.usage,
        status="ORDERED",
        pay_status="UNPAID",
    )
    db.add(prescription)
    db.flush()

    bill = Bill(
        patient_id=item.patient_id,
        item_type="DRUG",
        item_id=prescription.id,
        amount=round(float(drug.price) * payload.quantity, 2),
        pay_status="UNPAID",
    )
    db.add(bill)
    db.commit()
    db.refresh(prescription)
    return {
        "message": "处方已开具，请患者缴费后到药房取药",
        "prescription_id": prescription.id,
        "bill_id": bill.id,
    }


@router.post("/{registration_id}/complete")
def complete_registration(
    registration_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """完成就诊：挂号状态推进到 DONE。"""

    item = get_or_404(db, Registration, registration_id, "挂号记录")
    _require_visit_owner(item, current_user)
    if item.status != "IN_PROGRESS":
        raise api_error(
            status.HTTP_400_BAD_REQUEST,
            "REGISTRATION_STATUS_INVALID",
            "仅接诊中的挂号可以完成",
            {"status": item.status},
        ) from None

    item.status = "DONE"
    visit = db.query(Visit).filter(Visit.registration_id == item.id).first()
    if visit:
        visit.status = "DONE"
    db.commit()
    db.refresh(item)
    return {
        "message": "就诊已完成",
        "registration": _to_dict(item, db),
    }


@router.post("/{registration_id}/cancel")
def cancel_registration(
    registration_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """取消挂号；未缴费的挂号费账单同步撤销。"""

    item = get_or_404(db, Registration, registration_id, "挂号记录")
    _require_visit_owner(item, current_user)
    if item.status in {"DONE", "CANCELLED"}:
        raise api_error(
            status.HTTP_400_BAD_REQUEST,
            "REGISTRATION_STATUS_INVALID",
            "已完成或已取消的挂号不能再次取消",
            {"status": item.status},
        ) from None

    item.status = "CANCELLED"
    visit = db.query(Visit).filter(Visit.registration_id == item.id).first()
    if visit and visit.status == "IN_PROGRESS":
        visit.status = "DONE"

    bill = (
        db.query(Bill)
        .filter(Bill.item_type == "REGISTRATION", Bill.item_id == item.id)
        .first()
    )
    cancelled_bill = False
    if bill and bill.pay_status == "UNPAID":
        db.delete(bill)
        cancelled_bill = True

    db.commit()
    db.refresh(item)
    return {
        "message": "挂号已取消" + ("，未缴费账单已撤销" if cancelled_bill else ""),
        "registration": _to_dict(item, db),
    }


@router.delete("/{registration_id}")
def delete_registration(
    registration_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """删除无就诊记录的挂号；已缴费账单不允许随挂号删除。"""

    item = get_or_404(db, Registration, registration_id, "挂号记录")
    _require_visit_owner(item, current_user)
    if db.query(Visit).filter(Visit.registration_id == item.id).first():
        raise api_error(
            status.HTTP_400_BAD_REQUEST,
            "REGISTRATION_HAS_VISIT",
            "该挂号已生成就诊记录，不能删除",
        ) from None

    bill = (
        db.query(Bill)
        .filter(Bill.item_type == "REGISTRATION", Bill.item_id == item.id)
        .first()
    )
    if bill:
        if bill.pay_status == "PAID":
            raise api_error(
                status.HTTP_400_BAD_REQUEST,
                "BILL_ALREADY_PAID",
                "挂号费已缴纳，不能删除挂号记录",
            ) from None
        db.delete(bill)

    db.delete(item)
    db.commit()
    return {"message": "挂号记录已删除"}
