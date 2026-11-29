"""用户与角色管理路由（D0 契约：ADMIN）。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from src.backend.database import Department, User, get_db
from src.backend.hospital_common import (
    api_error,
    get_or_404,
    normalize_role,
    require_roles,
    to_china_datetime,
)
from src.backend.schemas import AdminUserCreate, AdminUserUpdate
from src.backend.utils import hash_password

router = APIRouter(
    prefix="/api/users",
    tags=["医院管理-用户"],
    dependencies=[Depends(require_roles("ADMIN"))],
)


def _to_dict(item: User) -> dict:
    role = str(item.role or "DOCTOR").upper()
    if role not in {"ADMIN", "DOCTOR", "TECHNICIAN", "PHARMACIST", "CASHIER"}:
        role = "DOCTOR"
    return {
        "id": item.id,
        "username": item.username,
        "full_name": item.full_name,
        "title": item.title,
        "department": item.department,
        "hospital": item.hospital,
        "license_no": item.license_no,
        "phone": item.phone,
        "role": role,
        "department_id": item.department_id,
        "is_active": item.is_active is not False,
        "created_at": to_china_datetime(item.created_at),
    }


def _validate_department(db: Session, department_id: int | None) -> Department | None:
    if department_id is None:
        return None
    department = db.get(Department, department_id)
    if department is None:
        raise api_error(
            status.HTTP_400_BAD_REQUEST,
            "DEPARTMENT_NOT_FOUND",
            "所属科室不存在",
            {"department_id": department_id},
        ) from None
    return department


def _guard_last_admin(db: Session, item: User, *, changing_role: bool, disabling: bool) -> None:
    """防止系统失去最后一个启用状态的管理员。"""

    if item.role != "ADMIN" or not (changing_role or disabling):
        return
    active_admin_count = (
        db.query(func.count(User.id))
        .filter(User.role == "ADMIN", User.is_active.is_(True), User.id != item.id)
        .scalar()
        or 0
    )
    if active_admin_count == 0:
        raise api_error(
            status.HTTP_400_BAD_REQUEST,
            "LAST_ADMIN_PROTECTED",
            "系统必须保留至少一个启用的管理员账号",
        ) from None


@router.get("/summary")
def user_summary(db: Session = Depends(get_db)) -> dict:
    """用户角色分布，用于管理页 KPI。"""

    total = db.query(func.count(User.id)).scalar() or 0
    active = (
        db.query(func.count(User.id)).filter(User.is_active.is_(True)).scalar() or 0
    )
    rows = (
        db.query(func.coalesce(User.role, "DOCTOR"), func.count(User.id))
        .group_by(func.coalesce(User.role, "DOCTOR"))
        .all()
    )
    return {
        "total": total,
        "active": active,
        "by_role": {str(role).upper(): count for role, count in rows},
    }


@router.get("")
def list_users(
    keyword: str = Query(default="", max_length=64),
    role: str = Query(default="", max_length=16),
    department_id: int | None = Query(default=None),
    is_active: bool | None = Query(default=None),
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=50),
    db: Session = Depends(get_db),
) -> dict:
    """分页查询用户。"""

    query = db.query(User)
    if keyword.strip():
        pattern = f"%{keyword.strip()}%"
        query = query.filter(
            User.username.like(pattern)
            | func.coalesce(User.full_name, "").like(pattern)
            | func.coalesce(User.phone, "").like(pattern)
        )
    if role.strip():
        query = query.filter(func.upper(func.coalesce(User.role, "DOCTOR")) == role.strip().upper())
    if department_id is not None:
        query = query.filter(User.department_id == department_id)
    if is_active is not None:
        query = query.filter(User.is_active.is_(is_active))

    total = query.count()
    items = (
        query.order_by(User.id)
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


@router.get("/{user_id}")
def get_user(user_id: int, db: Session = Depends(get_db)) -> dict:
    return _to_dict(get_or_404(db, User, user_id, "用户"))


@router.post("", status_code=status.HTTP_201_CREATED)
def create_user(payload: AdminUserCreate, db: Session = Depends(get_db)) -> dict:
    """管理员创建医院账号。"""

    username = payload.username.strip()
    if db.query(User).filter(User.username == username).first():
        raise api_error(
            status.HTTP_400_BAD_REQUEST,
            "USERNAME_EXISTS",
            "用户名已存在",
        ) from None

    role = normalize_role(payload.role)
    department = _validate_department(db, payload.department_id)
    item = User(
        username=username,
        hashed_password=hash_password(payload.password),
        full_name=payload.full_name.strip() if payload.full_name else None,
        title=payload.title.strip() if payload.title else None,
        department=payload.department.strip()
        if payload.department
        else (department.name if department else None),
        hospital=payload.hospital.strip() if payload.hospital else None,
        license_no=payload.license_no.strip() if payload.license_no else None,
        phone=payload.phone.strip() if payload.phone else None,
        role=role,
        department_id=payload.department_id,
        is_active=True,
    )
    db.add(item)
    try:
        db.commit()
        db.refresh(item)
    except IntegrityError:
        db.rollback()
        raise api_error(
            status.HTTP_400_BAD_REQUEST,
            "USERNAME_EXISTS",
            "用户名已存在",
        ) from None
    return _to_dict(item)


@router.put("/{user_id}")
def update_user(
    user_id: int,
    payload: AdminUserUpdate,
    current_user: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
) -> dict:
    """更新用户信息、角色、科室与启停状态。"""

    item = get_or_404(db, User, user_id, "用户")
    updates = payload.model_dump(exclude_unset=True)

    if user_id == current_user.id and updates.get("is_active") is False:
        raise api_error(
            status.HTTP_400_BAD_REQUEST,
            "CANNOT_DISABLE_SELF",
            "不能禁用当前登录账号",
        ) from None

    new_role = normalize_role(updates["role"]) if updates.get("role") else None
    changing_role = new_role is not None and new_role != item.role
    disabling = updates.get("is_active") is False
    _guard_last_admin(db, item, changing_role=changing_role, disabling=disabling)

    if "username" in updates and updates["username"]:
        username = str(updates["username"]).strip()
        duplicate = (
            db.query(User).filter(User.username == username, User.id != user_id).first()
        )
        if duplicate:
            raise api_error(
                status.HTTP_400_BAD_REQUEST,
                "USERNAME_EXISTS",
                "用户名已存在",
            ) from None
        item.username = username

    if "password" in updates and updates["password"]:
        item.hashed_password = hash_password(str(updates["password"]))

    if new_role is not None:
        item.role = new_role

    if "department_id" in updates:
        department = _validate_department(db, updates["department_id"])
        item.department_id = updates["department_id"]
        if department and not updates.get("department"):
            item.department = department.name

    for field in (
        "full_name",
        "title",
        "department",
        "hospital",
        "license_no",
        "phone",
        "is_active",
    ):
        if field in updates and updates[field] is not None:
            value = updates[field]
            setattr(item, field, value.strip() if isinstance(value, str) else value)

    try:
        db.commit()
        db.refresh(item)
    except IntegrityError:
        db.rollback()
        raise api_error(
            status.HTTP_400_BAD_REQUEST,
            "USERNAME_EXISTS",
            "用户名已存在",
        ) from None
    return _to_dict(item)


@router.post("/{user_id}/toggle-active")
def toggle_active(
    user_id: int,
    current_user: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
) -> dict:
    """启用 / 禁用账号，禁用后现有 token 立即失效。"""

    item = get_or_404(db, User, user_id, "用户")
    if user_id == current_user.id:
        raise api_error(
            status.HTTP_400_BAD_REQUEST,
            "CANNOT_DISABLE_SELF",
            "不能禁用当前登录账号",
        ) from None

    disabling = item.is_active is not False
    _guard_last_admin(db, item, changing_role=False, disabling=disabling)
    item.is_active = not disabling
    db.commit()
    db.refresh(item)
    return {
        "id": item.id,
        "is_active": item.is_active is not False,
        "message": "账号已禁用" if disabling else "账号已启用",
    }


@router.delete("/{user_id}")
def delete_user(
    user_id: int,
    current_user: User = Depends(require_roles("ADMIN")),
    db: Session = Depends(get_db),
) -> dict:
    """用户不允许硬删除，统一转为禁用，保留历史业务与审计痕迹。"""

    item = get_or_404(db, User, user_id, "用户")
    if user_id == current_user.id:
        raise api_error(
            status.HTTP_400_BAD_REQUEST,
            "CANNOT_DISABLE_SELF",
            "不能禁用当前登录账号",
        ) from None

    _guard_last_admin(db, item, changing_role=False, disabling=True)
    item.is_active = False
    db.commit()
    return {"message": "用户已禁用，历史记录已保留"}
