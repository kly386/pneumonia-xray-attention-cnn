"""就诊 / 电子病历模块路由（D0 契约：ADMIN / DOCTOR）。

提供独立于挂号模块的就诊记录接口，并作为「接诊」的唯一入口：
挂号 check-in 通过 ``create_visit_from_registration`` 复用本模块逻辑，
避免两处各自维护就诊状态机。
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import func, true
from sqlalchemy.orm import Session

from src.backend.auth import get_current_user
from src.backend.database import (
    Department,
    Patient,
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
from src.backend.schemas import VisitRecordUpdate

router = APIRouter(
    prefix="/api/visits",
    tags=["医院管理-就诊"],
    dependencies=[Depends(require_roles("ADMIN", "DOCTOR"))],
)


def _ensure_owner(registration: Registration, current_user: User) -> None:
    """医生只能查看和处理自己名下的就诊，管理员可处理全部。"""

    role = str(getattr(current_user, "role", "DOCTOR") or "DOCTOR").upper()
    if role != "ADMIN" and registration.doctor_id != current_user.id:
        raise api_error(
            status.HTTP_403_FORBIDDEN,
            "FORBIDDEN",
            "只能处理自己名下的患者",
            {"registration_id": registration.id},
        ) from None


def create_visit_from_registration(
    db: Session,
    registration: Registration,
    current_user: User,
) -> Visit:
    """接诊：为候诊状态的挂号创建唯一就诊记录，并把挂号推进到 IN_PROGRESS。

    挂号 check-in 与 ``POST /api/visits/from-registration/{id}`` 共用此函数，
    保证就诊状态机只有一份实现。
    """

    _ensure_owner(registration, current_user)
    if registration.status != "WAITING":
        raise api_error(
            status.HTTP_400_BAD_REQUEST,
            "REGISTRATION_STATUS_INVALID",
            "该挂号不能接诊（仅候诊状态可接诊）",
            {"status": registration.status},
        ) from None
    require_paid_bill(db, "REGISTRATION", registration.id, label="挂号费")

    visit = db.query(Visit).filter(Visit.registration_id == registration.id).first()
    if visit is None:
        visit = Visit(
            registration_id=registration.id,
            doctor_id=registration.doctor_id,
            status="IN_PROGRESS",
        )
        db.add(visit)
    elif visit.status == "DONE":
        raise api_error(
            status.HTTP_400_BAD_REQUEST,
            "VISIT_ALREADY_DONE",
            "该挂号已有完成的就诊记录",
            {"visit_id": visit.id},
        ) from None

    registration.status = "IN_PROGRESS"
    return visit


def _to_visit_dict(visit: Visit, db: Session) -> dict:
    registration = db.get(Registration, visit.registration_id)
    patient = db.get(Patient, registration.patient_id) if registration else None
    doctor = db.get(User, visit.doctor_id)
    department = db.get(Department, registration.department_id) if registration else None

    return {
        "id": visit.id,
        "registration_id": visit.registration_id,
        "reg_no": registration.reg_no if registration else None,
        "doctor_id": visit.doctor_id,
        "doctor_name": (doctor.full_name or doctor.username) if doctor else None,
        "patient_id": patient.id if patient else None,
        "patient_name": patient.name_masked if patient else None,
        "patient_no": patient.patient_no if patient else None,
        "patient_gender": patient.gender if patient else None,
        "department_name": department.name if department else None,
        "chief_complaint": visit.chief_complaint,
        "present_illness": visit.present_illness,
        "diagnosis": visit.diagnosis,
        "status": visit.status,
        "created_at": to_china_datetime(visit.created_at),
    }


def _require_visit(db: Session, visit_id: int, current_user: User) -> Visit:
    visit = get_or_404(db, Visit, visit_id, "就诊记录")
    registration = db.get(Registration, visit.registration_id)
    if registration is None:
        raise api_error(
            status.HTTP_404_NOT_FOUND,
            "NOT_FOUND",
            "就诊记录关联的挂号不存在",
            {"visit_id": visit_id},
        ) from None
    _ensure_owner(registration, current_user)
    return visit


@router.post("/from-registration/{registration_id}", status_code=status.HTTP_201_CREATED)
def create_visit_from_registration_endpoint(
    registration_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """由挂号直接接诊并生成就诊记录（挂号模块 check-in 的等价入口）。"""

    registration = get_or_404(db, Registration, registration_id, "挂号记录")
    visit = create_visit_from_registration(db, registration, current_user)
    db.commit()
    db.refresh(visit)
    return {
        "message": "接诊成功，已创建就诊记录",
        "visit": _to_visit_dict(visit, db),
    }


@router.get("")
def list_visits(
    keyword: str = Query(default="", max_length=64),
    visit_status: str = Query(default="", alias="status", max_length=16),
    patient_id: int | None = Query(default=None),
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=50),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """分页查询就诊记录；医生只看到自己名下患者的就诊。"""

    role = str(getattr(current_user, "role", "DOCTOR") or "DOCTOR").upper()
    doctor_filter = Visit.doctor_id == current_user.id if role != "ADMIN" else true()

    query = db.query(Visit).filter(doctor_filter)

    if keyword.strip():
        pattern = f"%{keyword.strip()}%"
        patient_ids = db.query(Patient.id).filter(
            Patient.patient_no.like(pattern) | Patient.name_masked.like(pattern)
        )
        query = query.filter(
            Visit.registration_id.in_(
                db.query(Registration.id).filter(Registration.patient_id.in_(patient_ids))
            )
        )
    if visit_status.strip():
        query = query.filter(func.upper(Visit.status) == visit_status.strip().upper())
    if patient_id is not None:
        registration_ids = db.query(Registration.id).filter(
            Registration.patient_id == patient_id
        )
        query = query.filter(Visit.registration_id.in_(registration_ids))

    total = query.count()
    items = (
        query.order_by(Visit.created_at.desc(), Visit.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return {
        "page": page,
        "page_size": page_size,
        "total": total,
        "items": [_to_visit_dict(item, db) for item in items],
    }


@router.get("/{visit_id}")
def get_visit(
    visit_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """返回单条就诊记录详情。"""

    visit = _require_visit(db, visit_id, current_user)
    return _to_visit_dict(visit, db)


@router.put("/{visit_id}/record")
def save_visit_record(
    visit_id: int,
    payload: VisitRecordUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """书写 / 更新电子病历（主诉、现病史、诊断）。"""

    visit = _require_visit(db, visit_id, current_user)
    registration = db.get(Registration, visit.registration_id)
    if registration.status not in {"IN_PROGRESS", "DONE"}:
        raise api_error(
            status.HTTP_400_BAD_REQUEST,
            "REGISTRATION_STATUS_INVALID",
            "仅已接诊的患者可以书写病历",
            {"status": registration.status},
        ) from None

    updates = payload.model_dump(exclude_unset=True)
    for field in ("chief_complaint", "present_illness", "diagnosis"):
        if field in updates and updates[field] is not None:
            setattr(visit, field, updates[field].strip() or None)

    db.commit()
    db.refresh(visit)
    return {"message": "病历已保存", "visit": _to_visit_dict(visit, db)}


@router.post("/{visit_id}/complete")
def complete_visit(
    visit_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """完成就诊：就诊记录与挂号同步推进到 DONE。"""

    visit = _require_visit(db, visit_id, current_user)
    registration = db.get(Registration, visit.registration_id)
    if registration.status != "IN_PROGRESS":
        raise api_error(
            status.HTTP_400_BAD_REQUEST,
            "REGISTRATION_STATUS_INVALID",
            "仅接诊中的挂号可以完成",
            {"status": registration.status},
        ) from None

    visit.status = "DONE"
    registration.status = "DONE"
    db.commit()
    db.refresh(visit)
    return {"message": "就诊已完成", "visit": _to_visit_dict(visit, db)}
