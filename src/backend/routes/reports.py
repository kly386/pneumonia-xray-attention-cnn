"""报告中心路由（D0 契约：报告草稿 → 医生审核发布）。

业务主线：
    影像 / 检验检查完成后生成 ``Report(status=DRAFT)``
    → 医生在报告中心复核（可改结论与医生标签）
    → 发布后 ``Report(status=PUBLISHED)``、写入审核人 / 审核时间
    → 对应检查申请推进到 ``REPORTED``。

角色约定：
    - ADMIN / DOCTOR：复核并发布报告（写操作）
    - ADMIN / DOCTOR / TECHNICIAN：查看报告列表与详情
    - 医生只看到本人申请对应的报告；技师与管理员查看全部。
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from src.backend.auth import get_current_user
from src.backend.database import (
    ExamOrder,
    HistoryRecord,
    Patient,
    Registration,
    Report,
    Study,
    User,
    Visit,
    _utc_now_naive,
    get_db,
)
from src.backend.hospital_common import (
    api_error,
    get_or_404,
    require_roles,
    to_china_datetime,
)
from src.backend.schemas import ReportPublish, ReportUpdate

router = APIRouter(
    prefix="/api/reports",
    tags=["医院管理-报告中心"],
    dependencies=[Depends(require_roles("ADMIN", "DOCTOR", "TECHNICIAN"))],
)

REPORT_STATUSES = {"DRAFT", "PUBLISHED"}


def _role(current_user: User) -> str:
    return str(getattr(current_user, "role", "DOCTOR") or "DOCTOR").upper()


def _is_reviewer(current_user: User) -> bool:
    """仅管理员与医生可复核、发布报告；技师只读。"""

    return _role(current_user) in {"ADMIN", "DOCTOR"}


def _require_reviewer(current_user: User) -> None:
    if not _is_reviewer(current_user):
        raise api_error(
            status.HTTP_403_FORBIDDEN,
            "FORBIDDEN",
            "仅医生或管理员可复核发布报告",
        ) from None


def _resolve_order_chain(
    db: Session,
    order: ExamOrder | None,
) -> tuple[Visit | None, Registration | None, Patient | None]:
    if order is None:
        return None, None, None
    visit = db.get(Visit, order.visit_id)
    registration = db.get(Registration, visit.registration_id) if visit else None
    patient = db.get(Patient, registration.patient_id) if registration else None
    return visit, registration, patient


def _latest_ai_record(db: Session, order_id: int) -> HistoryRecord | None:
    """影像报告通过 study_id 关联最近一次 AI 结果（检验报告没有 AI 结果）。"""

    study = (
        db.query(Study)
        .filter(Study.order_id == order_id)
        .order_by(Study.id.desc())
        .first()
    )
    if study is None:
        return None
    return (
        db.query(HistoryRecord)
        .filter(HistoryRecord.study_id == study.id)
        .order_by(HistoryRecord.created_at.desc(), HistoryRecord.id.desc())
        .first()
    )


def _to_report_dict(report: Report, db: Session) -> dict:
    """把报告展开为前端可直接渲染的字段（含患者、检查、审核与 AI 结果）。"""

    order = db.get(ExamOrder, report.order_id)
    _visit, _registration, patient = _resolve_order_chain(db, order)
    report_doctor = (
        db.get(User, report.report_doctor_id) if report.report_doctor_id else None
    )
    reviewer = db.get(User, report.reviewed_by_id) if report.reviewed_by_id else None
    record = _latest_ai_record(db, report.order_id) if order else None

    ai = None
    if record is not None:
        ai = {
            "record_id": record.id,
            "label": record.prediction,
            "confidence": round(float(record.confidence), 6),
            "prob_pneumonia": round(float(record.prob_pneumonia), 6),
            "heatmap_url": record.heatmap_url or "",
            "original_url": record.original_url or "",
            "created_at": to_china_datetime(record.created_at),
        }

    return {
        "id": report.id,
        "report_no": report.report_no,
        "order_id": report.order_id,
        "order_no": order.order_no if order else None,
        "exam_type": order.exam_type if order else None,
        "item": order.item if order else None,
        "order_status": order.status if order else None,
        "patient_id": patient.id if patient else None,
        "patient_no": patient.patient_no if patient else None,
        "patient_name": patient.name_masked if patient else None,
        "patient_gender": patient.gender if patient else None,
        "ai_label": report.ai_label,
        "doctor_label": report.doctor_label,
        "conclusion": report.conclusion or "",
        "status": report.status,
        "report_doctor_id": report.report_doctor_id,
        "report_doctor_name": (
            (report_doctor.full_name or report_doctor.username)
            if report_doctor
            else None
        ),
        "reviewed_by_id": report.reviewed_by_id,
        "reviewed_by_name": (
            (reviewer.full_name or reviewer.username) if reviewer else None
        ),
        "reviewed_at": to_china_datetime(report.reviewed_at),
        "created_at": to_china_datetime(report.created_at),
        "ai": ai,
        "ai_adopted": (
            report.doctor_label == report.ai_label
            if report.ai_label and report.doctor_label
            else None
        ),
    }


def _require_visible(
    report: Report,
    order: ExamOrder | None,
    current_user: User,
) -> None:
    """医生只能查看本人申请对应的报告，管理员与技师可查看全部。"""

    if _role(current_user) != "DOCTOR" or order is None:
        return
    if order.doctor_id != current_user.id:
        raise api_error(
            status.HTTP_403_FORBIDDEN,
            "FORBIDDEN",
            "只能查看本人申请对应的报告",
            {"report_id": report.id},
        ) from None


@router.get("/summary")
def report_summary(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """报告中心 KPI：总数、草稿、已发布、AI 采纳率。"""

    query = db.query(Report)
    if _role(current_user) == "DOCTOR":
        query = query.filter(
            Report.order_id.in_(
                db.query(ExamOrder.id).filter(ExamOrder.doctor_id == current_user.id)
            )
        )

    total = query.count()
    draft = query.filter(func.upper(Report.status) == "DRAFT").count()
    published = query.filter(func.upper(Report.status) == "PUBLISHED").count()

    published_ai = query.filter(
        func.upper(Report.status) == "PUBLISHED",
        Report.ai_label.isnot(None),
    ).all()
    adopted = sum(
        1
        for item in published_ai
        if item.ai_label and item.doctor_label == item.ai_label
    )
    adoption_rate = (adopted / len(published_ai)) if published_ai else 0.0

    return {
        "total": total,
        "draft": draft,
        "published": published,
        "ai_published": len(published_ai),
        "ai_adopted": adopted,
        "ai_adoption_rate": round(adoption_rate, 4),
    }


@router.get("")
def list_reports(
    keyword: str = Query(default="", max_length=64),
    report_status: str = Query(default="", alias="status", max_length=16),
    exam_type: str = Query(default="", max_length=16),
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=50),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """分页查询报告；医生仅看到本人申请对应的报告。"""

    query = db.query(Report)
    if _role(current_user) == "DOCTOR":
        query = query.filter(
            Report.order_id.in_(
                db.query(ExamOrder.id).filter(ExamOrder.doctor_id == current_user.id)
            )
        )
    if report_status.strip():
        query = query.filter(
            func.upper(Report.status) == report_status.strip().upper()
        )
    if exam_type.strip():
        query = query.filter(
            Report.order_id.in_(
                db.query(ExamOrder.id).filter(
                    func.upper(ExamOrder.exam_type) == exam_type.strip().upper()
                )
            )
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
        patient_order_ids = db.query(ExamOrder.id).filter(
            ExamOrder.visit_id.in_(visit_ids)
        )
        query = query.filter(
            or_(
                Report.report_no.like(pattern),
                Report.order_id.in_(order_ids),
                Report.order_id.in_(patient_order_ids),
            )
        )

    total = query.count()
    items = (
        query.order_by(Report.created_at.desc(), Report.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return {
        "page": page,
        "page_size": page_size,
        "total": total,
        "items": [_to_report_dict(item, db) for item in items],
    }


@router.get("/{report_id}")
def get_report(
    report_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """返回单条报告详情（含 AI 结果、原图与热力图）。"""

    report = get_or_404(db, Report, report_id, "报告")
    order = db.get(ExamOrder, report.order_id)
    _require_visible(report, order, current_user)
    return _to_report_dict(report, db)


@router.put("/{report_id}")
def update_report(
    report_id: int,
    payload: ReportUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """医生在草稿阶段填写医生标签与结论；已发布报告不可改。"""

    _require_reviewer(current_user)
    report = get_or_404(db, Report, report_id, "报告")
    order = db.get(ExamOrder, report.order_id)
    _require_visible(report, order, current_user)
    if str(report.status).upper() == "PUBLISHED":
        raise api_error(
            status.HTTP_400_BAD_REQUEST,
            "REPORT_ALREADY_PUBLISHED",
            "报告已发布，不能直接修改，请重新走审核流程",
            {"report_id": report_id},
        ) from None

    updates = payload.model_dump(exclude_unset=True)
    if "doctor_label" in updates:
        report.doctor_label = updates["doctor_label"]
    if "conclusion" in updates:
        report.conclusion = (updates["conclusion"] or "").strip() or None

    db.commit()
    db.refresh(report)
    return {"message": "报告草稿已保存", "report": _to_report_dict(report, db)}


@router.post("/{report_id}/publish")
def publish_report(
    report_id: int,
    payload: ReportPublish | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """审核发布报告：写入审核人 / 审核时间，推进检查申请为已出报告。"""

    _require_reviewer(current_user)
    report = get_or_404(db, Report, report_id, "报告")
    order = db.get(ExamOrder, report.order_id)
    _require_visible(report, order, current_user)
    if str(report.status).upper() == "PUBLISHED":
        raise api_error(
            status.HTTP_400_BAD_REQUEST,
            "REPORT_ALREADY_PUBLISHED",
            "报告已发布，请勿重复操作",
            {"report_id": report_id},
        ) from None

    if payload is not None:
        if payload.doctor_label is not None:
            report.doctor_label = payload.doctor_label
        if payload.conclusion is not None and payload.conclusion.strip():
            report.conclusion = payload.conclusion.strip()

    # 影像报告默认采用 AI 标签作为医生标签，保证「AI 采纳率」口径可统计。
    if report.doctor_label is None and report.ai_label is not None:
        report.doctor_label = report.ai_label
    if not report.conclusion:
        raise api_error(
            status.HTTP_400_BAD_REQUEST,
            "REPORT_CONCLUSION_REQUIRED",
            "发布前请填写报告结论",
            {"report_id": report_id},
        )

    report.status = "PUBLISHED"
    report.reviewed_at = _utc_now_naive()
    report.reviewed_by_id = current_user.id
    if report.report_doctor_id is None:
        report.report_doctor_id = current_user.id
    if order is not None:
        order.status = "REPORTED"

    db.commit()
    db.refresh(report)
    return {"message": "报告已发布", "report": _to_report_dict(report, db)}
