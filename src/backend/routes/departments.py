"""科室管理路由（D0 契约：ADMIN）。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from src.backend.database import Department, Registration, User, get_db
from src.backend.hospital_common import (
    api_error,
    get_or_404,
    normalize_enum,
    require_roles,
    to_china_datetime,
)
from src.backend.schemas import DepartmentCreate, DepartmentUpdate

router = APIRouter(
    prefix="/api/departments",
    tags=["医院管理-科室"],
    dependencies=[Depends(require_roles("ADMIN"))],
)

DEPARTMENT_TYPES = {"OUTPATIENT", "MEDTECH", "PHARMACY", "ADMIN"}


def _to_dict(item: Department) -> dict:
    return {
        "id": item.id,
        "name": item.name,
        "code": item.code,
        "type": item.type,
        "created_at": to_china_datetime(item.created_at),
    }


@router.get("")
def list_departments(
    keyword: str = Query(default="", max_length=64),
    department_type: str = Query(default="", alias="type", max_length=16),
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=50),
    db: Session = Depends(get_db),
) -> dict:
    """分页查询科室。"""

    query = db.query(Department)
    if keyword.strip():
        pattern = f"%{keyword.strip()}%"
        query = query.filter(
            Department.name.like(pattern) | Department.code.like(pattern)
        )
    if department_type.strip():
        query = query.filter(Department.type == department_type.strip().upper())

    total = query.count()
    items = (
        query.order_by(Department.id)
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


@router.get("/{department_id}")
def get_department(department_id: int, db: Session = Depends(get_db)) -> dict:
    """查询科室详情。"""

    return _to_dict(get_or_404(db, Department, department_id, "科室"))


@router.post("", status_code=status.HTTP_201_CREATED)
def create_department(payload: DepartmentCreate, db: Session = Depends(get_db)) -> dict:
    """新建科室，code 不可重复。"""

    code = payload.code.strip().upper()
    if db.query(Department).filter(Department.code == code).first():
        raise api_error(
            status.HTTP_400_BAD_REQUEST,
            "DEPARTMENT_CODE_EXISTS",
            "科室编码已存在",
            {"code": code},
        ) from None

    item = Department(
        name=payload.name.strip(),
        code=code,
        type=normalize_enum(payload.type, DEPARTMENT_TYPES, "科室类型", "OUTPATIENT"),
    )
    db.add(item)
    try:
        db.commit()
        db.refresh(item)
    except IntegrityError:
        db.rollback()
        raise api_error(
            status.HTTP_400_BAD_REQUEST,
            "DEPARTMENT_CODE_EXISTS",
            "科室编码已存在",
        ) from None
    return _to_dict(item)


@router.put("/{department_id}")
def update_department(
    department_id: int,
    payload: DepartmentUpdate,
    db: Session = Depends(get_db),
) -> dict:
    """更新科室信息。"""

    item = get_or_404(db, Department, department_id, "科室")
    updates = payload.model_dump(exclude_unset=True)

    if "code" in updates and updates["code"] is not None:
        code = updates["code"].strip().upper()
        duplicate = (
            db.query(Department)
            .filter(Department.code == code, Department.id != department_id)
            .first()
        )
        if duplicate:
            raise api_error(
                status.HTTP_400_BAD_REQUEST,
                "DEPARTMENT_CODE_EXISTS",
                "科室编码已存在",
            ) from None
        item.code = code
        updates.pop("code")

    if "type" in updates and updates["type"] is not None:
        item.type = normalize_enum(updates["type"], DEPARTMENT_TYPES, "科室类型")
        updates.pop("type")

    for field in ("name",):
        if field in updates and updates[field] is not None:
            setattr(item, field, str(updates[field]).strip())

    try:
        db.commit()
        db.refresh(item)
    except IntegrityError:
        db.rollback()
        raise api_error(
            status.HTTP_400_BAD_REQUEST,
            "DEPARTMENT_CODE_EXISTS",
            "科室编码已存在",
        ) from None
    return _to_dict(item)


@router.delete("/{department_id}")
def delete_department(department_id: int, db: Session = Depends(get_db)) -> dict:
    """删除未被用户或挂号引用的科室。"""

    item = get_or_404(db, Department, department_id, "科室")
    if db.query(User).filter(User.department_id == department_id).first():
        raise api_error(
            status.HTTP_400_BAD_REQUEST,
            "DEPARTMENT_IN_USE",
            "该科室已关联用户，不能删除",
        ) from None
    if db.query(Registration).filter(Registration.department_id == department_id).first():
        raise api_error(
            status.HTTP_400_BAD_REQUEST,
            "DEPARTMENT_IN_USE",
            "该科室已有挂号记录，不能删除",
        ) from None

    db.delete(item)
    db.commit()
    return {"message": "科室已删除"}
