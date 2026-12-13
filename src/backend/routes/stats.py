"""统计看板路由（D0 契约：医院运营看板，含 AI 采纳率）。

重要：老接口 ``GET /api/stats/dashboard``（main.py 中的 AI 历史看板）保持不动，
本模块只新增 ``GET /api/stats/hospital``，两者路径与口径互不影响。

统计口径：
    - 门诊量：按挂号记录与状态汇总；
    - 科室工作量：挂号 / 影像检查 / 检验结果按科室聚合；
    - 收入：按账单类型拆分已缴与未缴；
    - 检查阳性率：影像 AI 结果（history_records.study_id 非空）中 PNEUMONIA 占比；
    - AI 使用量：关联检查的 AI 结果条数；
    - AI 采纳率：已发布且带 AI 标签的报告中 doctor_label = ai_label 的占比；
    - 7 天趋势：挂号量、已缴金额、AI 使用量与阳性数。
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from src.backend.auth import require_roles
from src.backend.database import (
    Bill,
    Department,
    ExamOrder,
    HistoryRecord,
    LabResult,
    Patient,
    Registration,
    Report,
    Study,
    User,
    Visit,
    get_db,
)
from src.backend.hospital_common import CHINA_TZ, to_china_datetime

router = APIRouter(
    prefix="/api/stats",
    tags=["医院管理-统计看板"],
    dependencies=[Depends(require_roles("ADMIN"))],
)

BILL_TYPE_LABELS = {
    "REGISTRATION": "挂号费",
    "EXAM": "检查费",
    "DRUG": "药费",
}


def _local_date(value: datetime | None):
    """把数据库 UTC naive 时间转成东八区自然日。"""

    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(CHINA_TZ).date()


def _registration_summary(db: Session) -> dict:
    rows = (
        db.query(Registration.status, func.count(Registration.id))
        .group_by(Registration.status)
        .all()
    )
    counts = {
        str(key or "").upper(): int(count or 0) for key, count in rows
    }
    today = datetime.now(CHINA_TZ).date()
    today_count = sum(
        1
        for (created_at,) in db.query(Registration.created_at).all()
        if _local_date(created_at) == today
    )
    return {
        "total": sum(counts.values()),
        "today": today_count,
        "waiting": counts.get("WAITING", 0),
        "in_progress": counts.get("IN_PROGRESS", 0),
        "done": counts.get("DONE", 0),
        "cancelled": counts.get("CANCELLED", 0),
    }


def _department_workload(db: Session) -> list[dict]:
    """按科室聚合挂号量、影像检查量与检验结果量。"""

    departments = db.query(Department).order_by(Department.id).all()
    registration_counts: dict[int, int] = {
        department_id: count
        for department_id, count in db.query(
            Registration.department_id, func.count(Registration.id)
        )
        .group_by(Registration.department_id)
        .all()
    }

    registration_department = {
        registration_id: department_id
        for registration_id, department_id in db.query(
            Registration.id, Registration.department_id
        ).all()
    }
    visit_registration = {
        visit_id: registration_id
        for visit_id, registration_id in db.query(
            Visit.id, Visit.registration_id
        ).all()
    }
    order_visit = {
        order_id: visit_id
        for order_id, visit_id in db.query(ExamOrder.id, ExamOrder.visit_id).all()
    }

    def department_of_order(order_id: int) -> int | None:
        visit_id = order_visit.get(order_id)
        registration_id = visit_registration.get(visit_id) if visit_id else None
        return registration_department.get(registration_id)

    study_counts: dict[int, int] = {}
    for (order_id,) in db.query(Study.order_id).all():
        department_id = department_of_order(order_id)
        if department_id is not None:
            study_counts[department_id] = study_counts.get(department_id, 0) + 1

    lab_counts: dict[int, int] = {}
    for (order_id,) in db.query(LabResult.order_id).all():
        department_id = department_of_order(order_id)
        if department_id is not None:
            lab_counts[department_id] = lab_counts.get(department_id, 0) + 1

    return [
        {
            "department_id": department.id,
            "department_name": department.name,
            "department_code": department.code,
            "registrations": registration_counts.get(department.id, 0),
            "studies": study_counts.get(department.id, 0),
            "lab_results": lab_counts.get(department.id, 0),
            "total": (
                registration_counts.get(department.id, 0)
                + study_counts.get(department.id, 0)
                + lab_counts.get(department.id, 0)
            ),
        }
        for department in departments
    ]


def _revenue_summary(db: Session) -> dict:
    rows = (
        db.query(
            Bill.item_type,
            Bill.pay_status,
            func.count(Bill.id),
            func.coalesce(func.sum(Bill.amount), 0.0),
        )
        .group_by(Bill.item_type, Bill.pay_status)
        .all()
    )

    by_type: dict[str, dict] = {}
    for item_type, pay_status, count, amount in rows:
        key = str(item_type or "").upper()
        bucket = by_type.setdefault(
            key,
            {"item_type": key, "label": BILL_TYPE_LABELS.get(key, key),
             "paid": 0.0, "unpaid": 0.0, "count": 0},
        )
        bucket["count"] += int(count or 0)
        if str(pay_status or "").upper() == "PAID":
            bucket["paid"] += float(amount or 0.0)
        else:
            bucket["unpaid"] += float(amount or 0.0)

    items = []
    for key in ("REGISTRATION", "EXAM", "DRUG"):
        if key in by_type:
            items.append(by_type.pop(key))
    items.extend(by_type.values())
    for item in items:
        item["paid"] = round(item["paid"], 2)
        item["unpaid"] = round(item["unpaid"], 2)

    return {
        "paid_amount": round(sum(item["paid"] for item in items), 2),
        "unpaid_amount": round(sum(item["unpaid"] for item in items), 2),
        "paid_count": sum(
            1
            for _t, pay_status, count, _a in rows
            if str(pay_status or "").upper() == "PAID"
            for _ in range(int(count or 0))
        ),
        "unpaid_count": sum(
            1
            for _t, pay_status, count, _a in rows
            if str(pay_status or "").upper() != "PAID"
            for _ in range(int(count or 0))
        ),
        "by_type": items,
    }


def _exam_summary(db: Session) -> dict:
    image_orders = (
        db.query(func.count(ExamOrder.id))
        .filter(func.upper(ExamOrder.exam_type) == "IMAGE")
        .scalar()
        or 0
    )
    lab_orders = (
        db.query(func.count(ExamOrder.id))
        .filter(func.upper(ExamOrder.exam_type) == "LAB")
        .scalar()
        or 0
    )
    image_studies = db.query(func.count(Study.id)).scalar() or 0
    image_done = (
        db.query(func.count(Study.id))
        .filter(func.upper(Study.status) == "DONE")
        .scalar()
        or 0
    )
    lab_results = db.query(func.count(LabResult.id)).scalar() or 0
    return {
        "image_orders": int(image_orders),
        "lab_orders": int(lab_orders),
        "image_studies": int(image_studies),
        "image_done": int(image_done),
        "lab_results": int(lab_results),
    }


def _ai_summary(db: Session) -> dict:
    records = (
        db.query(HistoryRecord.prediction, HistoryRecord.created_at)
        .filter(HistoryRecord.study_id.isnot(None))
        .all()
    )
    total = len(records)
    positive = sum(
        1 for prediction, _ in records
        if str(prediction or "").upper() == "PNEUMONIA"
    )
    today = datetime.now(CHINA_TZ).date()
    today_total = sum(
        1 for _, created_at in records if _local_date(created_at) == today
    )

    published_reports = (
        db.query(Report.ai_label, Report.doctor_label)
        .filter(
            func.upper(Report.status) == "PUBLISHED",
            Report.ai_label.isnot(None),
        )
        .all()
    )
    adopted = sum(
        1
        for ai_label, doctor_label in published_reports
        if ai_label and doctor_label and str(ai_label).upper() == str(doctor_label).upper()
    )
    return {
        "total": total,
        "today": today_total,
        "positive": positive,
        "positive_rate": round(positive / total, 4) if total else 0.0,
        "reports_with_ai": len(published_reports),
        "adopted": adopted,
        "adoption_rate": (
            round(adopted / len(published_reports), 4)
            if published_reports
            else 0.0
        ),
    }


def _report_summary(db: Session) -> dict:
    total = db.query(func.count(Report.id)).scalar() or 0
    draft = (
        db.query(func.count(Report.id))
        .filter(func.upper(Report.status) == "DRAFT")
        .scalar()
        or 0
    )
    published = (
        db.query(func.count(Report.id))
        .filter(func.upper(Report.status) == "PUBLISHED")
        .scalar()
        or 0
    )
    return {
        "total": int(total),
        "draft": int(draft),
        "published": int(published),
        "pending_review": int(draft),
    }


def _trend(db: Session, days: int = 7) -> list[dict]:
    today = datetime.now(CHINA_TZ).date()
    start = today - timedelta(days=days - 1)
    buckets = {
        start + timedelta(days=offset): {
            "date": (start + timedelta(days=offset)).isoformat(),
            "registrations": 0,
            "paid_amount": 0.0,
            "ai_total": 0,
            "ai_positive": 0,
        }
        for offset in range(days)
    }

    for (created_at,) in db.query(Registration.created_at).all():
        day = _local_date(created_at)
        if day in buckets:
            buckets[day]["registrations"] += 1

    for paid_at, amount in db.query(Bill.paid_at, Bill.amount).filter(
        func.upper(Bill.pay_status) == "PAID"
    ).all():
        day = _local_date(paid_at)
        if day in buckets:
            buckets[day]["paid_amount"] += float(amount or 0.0)

    for prediction, created_at in db.query(
        HistoryRecord.prediction, HistoryRecord.created_at
    ).filter(HistoryRecord.study_id.isnot(None)).all():
        day = _local_date(created_at)
        if day in buckets:
            buckets[day]["ai_total"] += 1
            if str(prediction or "").upper() == "PNEUMONIA":
                buckets[day]["ai_positive"] += 1

    result = []
    for day in sorted(buckets):
        item = buckets[day]
        item["paid_amount"] = round(item["paid_amount"], 2)
        result.append(item)
    return result


@router.get("/hospital")
def get_hospital_stats(db: Session = Depends(get_db)) -> dict:
    """医院运营统计看板（区别于老 AI 看板 /api/stats/dashboard）。"""

    return {
        "generated_at": to_china_datetime(datetime.now(timezone.utc)),
        "outpatient": _registration_summary(db),
        "workload": _department_workload(db),
        "revenue": _revenue_summary(db),
        "exams": _exam_summary(db),
        "ai": _ai_summary(db),
        "reports": _report_summary(db),
        "trend": _trend(db),
    }
