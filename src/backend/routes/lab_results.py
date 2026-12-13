"""检验科检查路由（D0 契约：检验申请 → 结果录入 → 报告草稿）。

业务主线：
    医生开具检验申请（``ExamOrder``，exam_type=LAB）
    → 患者缴费后技师录入检验结果（``LabResult``）
    → 同步生成 / 更新检验报告草稿（``Report``，status=DRAFT）
    → 报告中心复核发布，检查申请推进到 ``REPORTED``。

角色约定（见 docs/D0_接口契约.md）：
    - ADMIN / TECHNICIAN：录入、修改、删除检验结果（写操作）
    - ADMIN / DOCTOR / TECHNICIAN：查看检验结果与待录入申请
    - 医生只看到自己开具的检验申请；技师与管理员查看全部。
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from src.backend.auth import get_current_user
from src.backend.database import (
    ExamOrder,
    LabResult,
    Patient,
    Registration,
    Report,
    User,
    Visit,
    get_db,
)
from src.backend.hospital_common import (
    api_error,
    get_or_404,
    next_number,
    require_paid_bill,
    require_roles,
    to_china_datetime,
)
from src.backend.schemas import LabResultCreate, LabResultUpdate

router = APIRouter(
    prefix="/api/lab-results",
    tags=["医院管理-检验检查"],
    dependencies=[Depends(require_roles("ADMIN", "DOCTOR", "TECHNICIAN"))],
)


def _role(current_user: User) -> str:
    return str(getattr(current_user, "role", "DOCTOR") or "DOCTOR").upper()


def _is_writer(current_user: User) -> bool:
    """仅管理员与技师可录入 / 修改 / 删除检验结果；医生只读。"""

    return _role(current_user) in {"ADMIN", "TECHNICIAN"}


def _require_writer(current_user: User) -> None:
    if not _is_writer(current_user):
        raise api_error(
            status.HTTP_403_FORBIDDEN,
            "FORBIDDEN",
            "仅技师或管理员可录入检验结果",
        ) from None


def _resolve_patient(db: Session, order: ExamOrder | None) -> Patient | None:
    if order is None:
        return None
    visit = db.get(Visit, order.visit_id)
    registration = db.get(Registration, visit.registration_id) if visit else None
    return db.get(Patient, registration.patient_id) if registration else None


def _report_for_order(db: Session, order_id: int) -> Report | None:
    return (
        db.query(Report)
        .filter(Report.order_id == order_id)
        .order_by(Report.id.desc())
        .first()
    )


def _to_lab_dict(item: LabResult, db: Session) -> dict:
    """把检验结果展开为前端可直接渲染的字段。"""

    order = db.get(ExamOrder, item.order_id)
    patient = _resolve_patient(db, order)
    technician = db.get(User, item.technician_id) if item.technician_id else None
    report = _report_for_order(db, item.order_id) if order else None
    return {
        "id": item.id,
        "order_id": item.order_id,
        "order_no": order.order_no if order else None,
        "exam_type": order.exam_type if order else None,
        "order_status": order.status if order else None,
        "pay_status": order.pay_status if order else None,
        "patient_id": patient.id if patient else None,
        "patient_no": patient.patient_no if patient else None,
        "patient_name": patient.name_masked if patient else None,
        "patient_gender": patient.gender if patient else None,
        "doctor_id": order.doctor_id if order else None,
        "technician_id": item.technician_id,
        "technician_name": (
            (technician.full_name or technician.username) if technician else None
        ),
        "item": item.item,
        "result": item.result,
        "reference_range": item.reference_range,
        "status": item.status,
        "created_at": to_china_datetime(item.created_at),
        "report_id": report.id if report else None,
        "report_status": report.status if report else None,
    }


def _to_pending_order_dict(order: ExamOrder, db: Session) -> dict:
    """待录入检验申请卡片：补齐患者、医生与缴费信息。"""

    patient = _resolve_patient(db, order)
    doctor = db.get(User, order.doctor_id)
    return {
        "id": order.id,
        "order_no": order.order_no,
        "exam_type": order.exam_type,
        "item": order.item,
        "status": order.status,
        "pay_status": order.pay_status,
        "patient_id": patient.id if patient else None,
        "patient_no": patient.patient_no if patient else None,
        "patient_name": patient.name_masked if patient else None,
        "patient_gender": patient.gender if patient else None,
        "doctor_id": order.doctor_id,
        "doctor_name": (doctor.full_name or doctor.username) if doctor else None,
        "created_at": to_china_datetime(order.created_at),
    }


def _visible_order_query(db: Session, current_user: User):
    """医生仅能看本人开具的检验申请，其他角色看全部。"""

    query = db.query(ExamOrder).filter(
        func.upper(ExamOrder.exam_type) == "LAB"
    )
    if _role(current_user) == "DOCTOR":
        query = query.filter(ExamOrder.doctor_id == current_user.id)
    return query


def _ensure_report(db: Session, order: ExamOrder, conclusion: str) -> Report:
    """检验结果生成 / 刷新对应的报告草稿（一申请一报告）。"""

    report = _report_for_order(db, order.id)
    if report is None:
        report = Report(
            order_id=order.id,
            report_no=next_number(
                db,
                Report,
                Report.report_no,
                f"LRPT{order.order_no}",
                width=3,
            ),
            status="DRAFT",
            report_doctor_id=order.doctor_id,
        )
        db.add(report)
        db.flush()
    report.ai_label = None
    report.conclusion = conclusion
    return report


@router.get("/summary")
def lab_summary(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """检验科 KPI：结果总数、今日录入、待录入申请。"""

    result_query = db.query(LabResult)
    if _role(current_user) == "DOCTOR":
        result_query = result_query.filter(
            LabResult.order_id.in_(
                db.query(ExamOrder.id).filter(ExamOrder.doctor_id == current_user.id)
            )
        )
    total = result_query.count()

    pending_query = _visible_order_query(db, current_user).filter(
        ~ExamOrder.id.in_(db.query(LabResult.order_id))
    )
    pending = pending_query.count()
    return {
        "total_results": total,
        "pending_orders": pending,
    }


@router.get("/pending")
def list_pending_orders(
    keyword: str = Query(default="", max_length=64),
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=50),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """分页查询尚未录入结果的检验申请。"""

    query = _visible_order_query(db, current_user).filter(
        ~ExamOrder.id.in_(db.query(LabResult.order_id))
    )
    if keyword.strip():
        pattern = f"%{keyword.strip()}%"
        patient_ids = db.query(Patient.id).filter(
            or_(
                Patient.patient_no.like(pattern),
                Patient.name_masked.like(pattern),
            )
        )
        registration_ids = db.query(Registration.id).filter(
            Registration.patient_id.in_(patient_ids)
        )
        visit_ids = db.query(Visit.id).filter(
            Visit.registration_id.in_(registration_ids)
        )
        query = query.filter(
            or_(
                ExamOrder.order_no.like(pattern),
                ExamOrder.item.like(pattern),
                ExamOrder.visit_id.in_(visit_ids),
            )
        )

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
        "items": [_to_pending_order_dict(item, db) for item in items],
    }


@router.get("")
def list_lab_results(
    keyword: str = Query(default="", max_length=64),
    lab_status: str = Query(default="", alias="status", max_length=16),
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=50),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """分页查询检验结果；医生仅看到本人申请对应的结果。"""

    query = db.query(LabResult)
    if _role(current_user) == "DOCTOR":
        query = query.filter(
            LabResult.order_id.in_(
                db.query(ExamOrder.id).filter(ExamOrder.doctor_id == current_user.id)
            )
        )
    if lab_status.strip():
        query = query.filter(
            func.upper(LabResult.status) == lab_status.strip().upper()
        )

    if keyword.strip():
        pattern = f"%{keyword.strip()}%"
        order_ids = db.query(ExamOrder.id).filter(
            or_(
                ExamOrder.order_no.like(pattern),
                ExamOrder.item.like(pattern),
            )
        )
        patient_ids = db.query(Patient.id).filter(
            or_(
                Patient.patient_no.like(pattern),
                Patient.name_masked.like(pattern),
            )
        )
        registration_ids = db.query(Registration.id).filter(
            Registration.patient_id.in_(patient_ids)
        )
        visit_ids = db.query(Visit.id).filter(
            Visit.registration_id.in_(registration_ids)
        )
        order_ids = order_ids.union(
            db.query(ExamOrder.id).filter(ExamOrder.visit_id.in_(visit_ids))
        )
        query = query.filter(
            or_(
                LabResult.item.like(pattern),
                LabResult.order_id.in_(order_ids),
            )
        )

    total = query.count()
    items = (
        query.order_by(LabResult.created_at.desc(), LabResult.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return {
        "page": page,
        "page_size": page_size,
        "total": total,
        "items": [_to_lab_dict(item, db) for item in items],
    }


@router.get("/{lab_id}")
def get_lab_result(
    lab_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """返回单条检验结果详情。"""

    item = get_or_404(db, LabResult, lab_id, "检验结果")
    order = db.get(ExamOrder, item.order_id)
    if (
        _role(current_user) == "DOCTOR"
        and order is not None
        and order.doctor_id != current_user.id
    ):
        raise api_error(
            status.HTTP_403_FORBIDDEN,
            "FORBIDDEN",
            "只能查看本人申请对应的检验结果",
            {"lab_id": lab_id},
        ) from None
    return _to_lab_dict(item, db)


@router.post("", status_code=status.HTTP_201_CREATED)
def create_lab_result(
    payload: LabResultCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """为已缴费的检验申请录入结果，并生成检验报告草稿。"""

    _require_writer(current_user)
    order = get_or_404(db, ExamOrder, payload.order_id, "检验申请")
    if str(order.exam_type).upper() != "LAB":
        raise api_error(
            status.HTTP_400_BAD_REQUEST,
            "EXAM_TYPE_INVALID",
            "仅检验申请可以录入检验结果",
            {"exam_type": order.exam_type},
        ) from None
    if str(order.status).upper() == "REPORTED":
        raise api_error(
            status.HTTP_400_BAD_REQUEST,
            "EXAM_ORDER_STATUS_INVALID",
            "该检验申请已出报告，请勿重复录入",
            {"status": order.status},
        ) from None
    if (
        db.query(LabResult)
        .filter(LabResult.order_id == order.id)
        .first()
        is not None
    ):
        raise api_error(
            status.HTTP_400_BAD_REQUEST,
            "LAB_RESULT_ALREADY_EXISTS",
            "该检验申请已录入结果，请直接修改",
            {"order_id": order.id},
        ) from None
    require_paid_bill(db, "EXAM", order.id, label="检查费")

    item = LabResult(
        order_id=order.id,
        technician_id=current_user.id,
        item=payload.item.strip(),
        result=(payload.result or "").strip() or None,
        reference_range=(payload.reference_range or "").strip() or None,
        status="DONE",
    )
    db.add(item)
    order.status = "EXECUTED" if str(order.status).upper() != "REPORTED" else order.status
    db.flush()

    conclusion = (
        f"检验项目：{item.item}；结果：{item.result or '待补充'}；"
        f"参考范围：{item.reference_range or '—'}。本结果仅作辅助参考，"
        "请医生结合临床复核。"
    )
    _ensure_report(db, order, conclusion)

    db.commit()
    db.refresh(item)
    return {
        "message": "检验结果已录入，报告草稿已生成",
        "lab_result": _to_lab_dict(item, db),
    }


@router.put("/{lab_id}")
def update_lab_result(
    lab_id: int,
    payload: LabResultUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """修改检验结果；已发布报告不允许回改。"""

    _require_writer(current_user)
    item = get_or_404(db, LabResult, lab_id, "检验结果")
    report = _report_for_order(db, item.order_id)
    if report is not None and str(report.status).upper() == "PUBLISHED":
        raise api_error(
            status.HTTP_400_BAD_REQUEST,
            "REPORT_ALREADY_PUBLISHED",
            "报告已发布，不能修改检验结果",
            {"lab_id": lab_id},
        ) from None

    updates = payload.model_dump(exclude_unset=True)
    if "item" in updates and updates["item"] is not None:
        item.item = updates["item"].strip()
    if "result" in updates:
        item.result = (updates["result"] or "").strip() or None
    if "reference_range" in updates:
        item.reference_range = (
            updates["reference_range"] or ""
        ).strip() or None

    order = db.get(ExamOrder, item.order_id)
    if order is not None:
        conclusion = (
            f"检验项目：{item.item}；结果：{item.result or '待补充'}；"
            f"参考范围：{item.reference_range or '—'}。本结果仅作辅助参考，"
            "请医生结合临床复核。"
        )
        _ensure_report(db, order, conclusion)

    db.commit()
    db.refresh(item)
    return {"message": "检验结果已更新", "lab_result": _to_lab_dict(item, db)}


@router.delete("/{lab_id}")
def delete_lab_result(
    lab_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """删除未发布报告对应的检验结果，并把检查申请回退为待执行。"""

    _require_writer(current_user)
    item = get_or_404(db, LabResult, lab_id, "检验结果")
    order = db.get(ExamOrder, item.order_id)
    report = _report_for_order(db, item.order_id)
    if report is not None and str(report.status).upper() == "PUBLISHED":
        raise api_error(
            status.HTTP_400_BAD_REQUEST,
            "REPORT_ALREADY_PUBLISHED",
            "报告已发布，不能删除检验结果",
            {"lab_id": lab_id},
        ) from None

    if report is not None:
        db.delete(report)
    db.delete(item)
    if order is not None and str(order.status).upper() == "EXECUTED":
        order.status = "ORDERED"
    db.commit()
    return {"message": "检验结果已删除"}
