"""患者管理路由（D0 契约：ADMIN / DOCTOR）。"""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from src.backend.auth import get_current_user
from src.backend.database import Bill, HistoryRecord, Patient, Registration, User, get_db
from src.backend.hospital_common import (
    api_error,
    get_or_404,
    next_number,
    normalize_enum,
    parse_iso_date,
    require_roles,
    to_china_datetime,
)
from src.backend.schemas import PatientCreate, PatientUpdate

router = APIRouter(
    prefix="/api/patients",
    tags=["医院管理-患者"],
    dependencies=[Depends(require_roles("ADMIN", "DOCTOR"))],
)

GENDERS = {"MALE", "FEMALE", "OTHER"}


def _to_dict(item: Patient) -> dict:
    return {
        "id": item.id,
        "patient_no": item.patient_no,
        "name_masked": item.name_masked,
        "gender": item.gender,
        "birth_date": item.birth_date,
        "phone": item.phone,
        "address": item.address,
        "created_at": to_china_datetime(item.created_at),
    }


def _mask_name(name: str) -> str:
    """把真实姓名转为脱敏展示名，避免主索引保存明文姓名。"""

    cleaned = name.strip()
    if not cleaned:
        raise api_error(
            status.HTTP_400_BAD_REQUEST,
            "INVALID_NAME",
            "患者姓名不能为空",
        ) from None
    if len(cleaned) == 1:
        return f"{cleaned}*"
    return f"{cleaned[0]}{'*' * (len(cleaned) - 1)}"


def _normalize_gender(value: str | None) -> str | None:
    if value is None or not str(value).strip():
        return None
    return normalize_enum(str(value), GENDERS, "性别")


def _is_admin(current_user: User) -> bool:
    return str(getattr(current_user, "role", "DOCTOR") or "DOCTOR").upper() == "ADMIN"


def _require_patient_scope(
    db: Session, patient_id: int, current_user: User
) -> Patient:
    """医生只能查看自己挂号过的患者，管理员可查看全部。"""

    item = get_or_404(db, Patient, patient_id, "患者")
    if not _is_admin(current_user):
        owns = (
            db.query(Registration.id)
            .filter(
                Registration.patient_id == patient_id,
                Registration.doctor_id == current_user.id,
            )
            .first()
        )
        if owns is None:
            raise api_error(
                status.HTTP_403_FORBIDDEN,
                "FORBIDDEN",
                "只能查看自己名下的患者",
                {"patient_id": patient_id},
            ) from None
    return item


@router.get("")
def list_patients(
    keyword: str = Query(default="", max_length=64),
    gender: str = Query(default="", max_length=16),
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=50),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """分页检索脱敏患者；医生只看到自己挂号过的患者。"""

    query = db.query(Patient)
    if not _is_admin(current_user):
        patient_ids = db.query(Registration.patient_id).filter(
            Registration.doctor_id == current_user.id
        )
        query = query.filter(Patient.id.in_(patient_ids))
    if keyword.strip():
        pattern = f"%{keyword.strip()}%"
        query = query.filter(
            Patient.patient_no.like(pattern)
            | Patient.name_masked.like(pattern)
            | func.coalesce(Patient.phone, "").like(pattern)
        )
    if gender.strip():
        query = query.filter(Patient.gender == gender.strip().upper())

    total = query.count()
    items = (
        query.order_by(Patient.id)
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


@router.get("/{patient_id}")
def get_patient(
    patient_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    return _to_dict(_require_patient_scope(db, patient_id, current_user))


@router.post("", status_code=status.HTTP_201_CREATED)
def create_patient(payload: PatientCreate, db: Session = Depends(get_db)) -> dict:
    """新建患者，就诊卡号缺省时自动生成。"""

    name_masked = _mask_name(payload.name_masked)
    patient_no = payload.patient_no.strip().upper() if payload.patient_no else ""
    if not patient_no:
        year = datetime.now(timezone.utc).year
        patient_no = next_number(db, Patient, Patient.patient_no, f"P{year}", width=4)

    if db.query(Patient).filter(Patient.patient_no == patient_no).first():
        raise api_error(
            status.HTTP_400_BAD_REQUEST,
            "PATIENT_NO_EXISTS",
            "就诊卡号已存在",
            {"patient_no": patient_no},
        ) from None

    item = Patient(
        patient_no=patient_no,
        name_masked=name_masked,
        gender=_normalize_gender(payload.gender),
        birth_date=parse_iso_date(payload.birth_date, "出生日期"),
        phone=payload.phone.strip() if payload.phone else None,
        address=payload.address.strip() if payload.address else None,
    )
    db.add(item)
    try:
        db.commit()
        db.refresh(item)
    except IntegrityError:
        db.rollback()
        raise api_error(
            status.HTTP_400_BAD_REQUEST,
            "PATIENT_NO_EXISTS",
            "就诊卡号已存在",
        ) from None
    return _to_dict(item)


@router.put("/{patient_id}")
def update_patient(
    patient_id: int,
    payload: PatientUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """更新患者脱敏档案。"""

    item = _require_patient_scope(db, patient_id, current_user)
    updates = payload.model_dump(exclude_unset=True)

    if "patient_no" in updates and updates["patient_no"]:
        patient_no = str(updates["patient_no"]).strip().upper()
        duplicate = (
            db.query(Patient)
            .filter(Patient.patient_no == patient_no, Patient.id != patient_id)
            .first()
        )
        if duplicate:
            raise api_error(
                status.HTTP_400_BAD_REQUEST,
                "PATIENT_NO_EXISTS",
                "就诊卡号已存在",
            ) from None
        item.patient_no = patient_no

    if "name_masked" in updates and updates["name_masked"]:
        item.name_masked = _mask_name(str(updates["name_masked"]))

    if "gender" in updates:
        item.gender = _normalize_gender(updates["gender"])

    if "birth_date" in updates:
        item.birth_date = parse_iso_date(updates["birth_date"], "出生日期")

    for field in ("phone", "address"):
        if field in updates and updates[field] is not None:
            value = updates[field]
            setattr(item, field, str(value).strip() or None)

    try:
        db.commit()
        db.refresh(item)
    except IntegrityError:
        db.rollback()
        raise api_error(
            status.HTTP_400_BAD_REQUEST,
            "PATIENT_NO_EXISTS",
            "就诊卡号已存在",
        ) from None
    return _to_dict(item)


@router.delete("/{patient_id}")
def delete_patient(
    patient_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """删除前确认没有挂号、收费或 AI 历史引用，避免历史数据丢失。"""

    item = _require_patient_scope(db, patient_id, current_user)

    if db.query(Registration).filter(Registration.patient_id == patient_id).first():
        raise api_error(
            status.HTTP_400_BAD_REQUEST,
            "PATIENT_IN_USE",
            "该患者已有挂号记录，不能删除",
        ) from None
    if db.query(Bill).filter(Bill.patient_id == patient_id).first():
        raise api_error(
            status.HTTP_400_BAD_REQUEST,
            "PATIENT_IN_USE",
            "该患者已有收费记录，不能删除",
        ) from None
    if db.query(HistoryRecord).filter(HistoryRecord.patient_id == patient_id).first():
        raise api_error(
            status.HTTP_400_BAD_REQUEST,
            "PATIENT_IN_USE",
            "该患者已有关联 AI 筛查记录，不能删除",
        ) from None

    db.delete(item)
    db.commit()
    return {"message": "患者档案已删除"}
