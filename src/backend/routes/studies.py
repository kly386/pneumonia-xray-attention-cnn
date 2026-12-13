"""影像科检查路由（D0 契约：AI 肺炎筛查接入影像科检查流程）。

业务主线：
    医生开具影像检查申请（``ExamOrder``，exam_type=IMAGE）
    → 技师登记检查（``Study``，status=PENDING）
    → 上传胸片，调用 ONNX 模型推理并生成 Grad-CAM
    → 结果写回 ``Study`` / ``Report`` / ``HistoryRecord.study_id``
    → 检查申请推进到 ``EXECUTED``，报告草稿留给报告中心审核发布。

角色约定（见 docs/D0_接口契约.md）：
    - ADMIN / TECHNICIAN：登记检查、上传影像（写操作）
    - ADMIN / DOCTOR：查看检查与 AI 结果（医生只看自己开具的申请）
"""

from __future__ import annotations

import logging
import math
import time
from datetime import date, datetime, timezone

from fastapi import APIRouter, Depends, File, Query, UploadFile, status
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
    next_number,
    require_paid_bill,
    require_roles,
    to_china_datetime,
)
from src.backend.model_loader import (
    PNEUMONIA_THRESHOLD,
    generate_gradcam,
    predict_image,
)

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/studies",
    tags=["医院管理-影像检查"],
    dependencies=[Depends(require_roles("ADMIN", "DOCTOR", "TECHNICIAN"))],
)

LABELS = {"NORMAL", "PNEUMONIA"}


def _role(current_user: User) -> str:
    """读取并归一化当前用户角色。"""

    return str(getattr(current_user, "role", "DOCTOR") or "DOCTOR").upper()


def _is_writer(current_user: User) -> bool:
    """仅管理员与技师可登记检查、上传影像；医生只读。"""

    return _role(current_user) in {"ADMIN", "TECHNICIAN"}


def _require_writer(current_user: User) -> None:
    if not _is_writer(current_user):
        raise api_error(
            status.HTTP_403_FORBIDDEN,
            "FORBIDDEN",
            "仅技师或管理员可登记与上传影像检查",
        ) from None


def _resolve_order_chain(
    db: Session,
    order: ExamOrder,
) -> tuple[Visit | None, Registration | None, Patient | None]:
    """顺着 检查申请 → 就诊 → 挂号 → 患者 取出业务上下文。"""

    visit = db.get(Visit, order.visit_id)
    registration = db.get(Registration, visit.registration_id) if visit else None
    patient = db.get(Patient, registration.patient_id) if registration else None
    return visit, registration, patient


def _latest_ai_record(db: Session, study_id: int) -> HistoryRecord | None:
    """取该检查最近一次 AI 结果（关联冗余保留在 history_records 中）。"""

    return (
        db.query(HistoryRecord)
        .filter(HistoryRecord.study_id == study_id)
        .order_by(HistoryRecord.created_at.desc(), HistoryRecord.id.desc())
        .first()
    )


def _report_for_order(db: Session, order_id: int) -> Report | None:
    return (
        db.query(Report)
        .filter(Report.order_id == order_id)
        .order_by(Report.id.desc())
        .first()
    )


def _age_from_birth(birth_date: date | None) -> int | None:
    """由出生日期计算年龄，缺失时返回 None。"""

    if birth_date is None:
        return None
    today = date.today()
    return max(
        0,
        today.year
        - birth_date.year
        - ((today.month, today.day) < (birth_date.month, birth_date.day)),
    )


def _to_study_dict(study: Study, db: Session) -> dict:
    """把检查记录展开为前端可直接渲染的字段（含患者、AI 结果与报告状态）。"""

    order = db.get(ExamOrder, study.order_id)
    visit, registration, patient = (
        _resolve_order_chain(db, order) if order else (None, None, None)
    )
    technician = db.get(User, study.technician_id) if study.technician_id else None
    record = _latest_ai_record(db, study.id)
    report = _report_for_order(db, study.order_id)

    ai = None
    if record is not None:
        ai = {
            "record_id": record.id,
            "label": record.prediction,
            "confidence": round(float(record.confidence), 6),
            "prob_pneumonia": round(float(record.prob_pneumonia), 6),
            "threshold": PNEUMONIA_THRESHOLD,
            "heatmap_url": record.heatmap_url or "",
            "original_url": record.original_url or "",
            "created_at": to_china_datetime(record.created_at),
        }

    return {
        "id": study.id,
        "order_id": study.order_id,
        "order_no": order.order_no if order else None,
        "exam_type": order.exam_type if order else None,
        "item": order.item if order else None,
        "order_status": order.status if order else None,
        "pay_status": order.pay_status if order else None,
        "patient_id": patient.id if patient else None,
        "patient_no": patient.patient_no if patient else None,
        "patient_name": patient.name_masked if patient else None,
        "patient_gender": patient.gender if patient else None,
        "visit_id": visit.id if visit else None,
        "registration_id": registration.id if registration else None,
        "technician_id": study.technician_id,
        "technician_name": (
            (technician.full_name or technician.username) if technician else None
        ),
        "image_url": study.image_url or "",
        "exam_time": to_china_datetime(study.exam_time),
        "status": study.status,
        "created_at": to_china_datetime(study.created_at),
        "ai": ai,
        "report_id": report.id if report else None,
        "report_status": report.status if report else None,
    }


def _keyword_filter(db: Session, keyword: str):
    """按申请单号 / 项目 / 患者卡号 / 患者姓名模糊筛选检查。"""

    pattern = f"%{keyword}%"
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
    return or_(
        Study.order_id.in_(order_ids),
        Study.order_id.in_(patient_order_ids),
    )


def _require_visible(study: Study, order: ExamOrder | None, current_user: User) -> None:
    """医生只能查看自己开具申请对应的检查，管理员与技师可查看全部。"""

    if _role(current_user) != "DOCTOR" or order is None:
        return
    if order.doctor_id != current_user.id:
        raise api_error(
            status.HTTP_403_FORBIDDEN,
            "FORBIDDEN",
            "只能查看自己开具的影像检查",
            {"study_id": study.id},
        ) from None


@router.get("")
def list_studies(
    keyword: str = Query(default="", max_length=64),
    study_status: str = Query(default="", alias="status", max_length=16),
    order_id: int | None = Query(default=None),
    patient_id: int | None = Query(default=None),
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=50),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """分页查询影像检查；医生仅看到自己开具申请对应的检查。"""

    query = db.query(Study)
    if _role(current_user) == "DOCTOR":
        query = query.filter(
            Study.order_id.in_(
                db.query(ExamOrder.id).filter(
                    ExamOrder.doctor_id == current_user.id
                )
            )
        )
    if keyword.strip():
        query = query.filter(_keyword_filter(db, keyword.strip()))
    if study_status.strip():
        query = query.filter(
            func.upper(Study.status) == study_status.strip().upper()
        )
    if order_id is not None:
        query = query.filter(Study.order_id == order_id)
    if patient_id is not None:
        order_ids = (
            db.query(ExamOrder.id)
            .filter(
                ExamOrder.visit_id.in_(
                    db.query(Visit.id).filter(
                        Visit.registration_id.in_(
                            db.query(Registration.id).filter(
                                Registration.patient_id == patient_id
                            )
                        )
                    )
                )
            )
        )
        query = query.filter(Study.order_id.in_(order_ids))

    total = query.count()
    items = (
        query.order_by(Study.created_at.desc(), Study.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    return {
        "page": page,
        "page_size": page_size,
        "total": total,
        "items": [_to_study_dict(item, db) for item in items],
    }


@router.get("/{study_id}")
def get_study(
    study_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """返回单条影像检查详情（含最近一次 AI 结果与报告状态）。"""

    study = get_or_404(db, Study, study_id, "影像检查")
    order = db.get(ExamOrder, study.order_id)
    _require_visible(study, order, current_user)
    return _to_study_dict(study, db)


@router.post("/from-order/{order_id}", status_code=status.HTTP_201_CREATED)
def register_study(
    order_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """技师为待执行的影像检查申请登记一条检查记录（PENDING）。"""

    _require_writer(current_user)
    order = get_or_404(db, ExamOrder, order_id, "检查申请")

    if str(order.exam_type).upper() != "IMAGE":
        raise api_error(
            status.HTTP_400_BAD_REQUEST,
            "EXAM_TYPE_INVALID",
            "仅影像检查申请可以登记影像检查",
            {"exam_type": order.exam_type},
        ) from None
    if str(order.status).upper() != "ORDERED":
        raise api_error(
            status.HTTP_400_BAD_REQUEST,
            "EXAM_ORDER_STATUS_INVALID",
            "仅待执行（ORDERED）的检查申请可以登记",
            {"status": order.status},
        ) from None
    require_paid_bill(db, "EXAM", order.id, label="检查费")

    existing = db.query(Study).filter(Study.order_id == order.id).first()
    if existing is not None:
        raise api_error(
            status.HTTP_400_BAD_REQUEST,
            "STUDY_ALREADY_REGISTERED",
            "该检查申请已登记过影像检查",
            {"study_id": existing.id},
        ) from None

    study = Study(
        order_id=order.id,
        technician_id=current_user.id,
        exam_time=_utc_now_naive(),
        status="PENDING",
    )
    db.add(study)
    db.commit()
    db.refresh(study)
    return {
        "message": "影像检查已登记，请上传胸片完成 AI 辅助筛查",
        "study": _to_study_dict(study, db),
    }


@router.post("/{study_id}/upload")
def upload_study_image(
    study_id: int,
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict:
    """上传胸片 → ONNX 推理 + Grad-CAM → 写回检查、报告草稿与 AI 历史记录。"""

    _require_writer(current_user)
    study = get_or_404(db, Study, study_id, "影像检查")
    order = get_or_404(db, ExamOrder, study.order_id, "检查申请")
    if str(order.exam_type).upper() != "IMAGE":
        raise api_error(
            status.HTTP_400_BAD_REQUEST,
            "EXAM_TYPE_INVALID",
            "仅影像检查可以上传胸片",
            {"exam_type": order.exam_type},
        ) from None
    if str(study.status).upper() == "DONE":
        raise api_error(
            status.HTTP_400_BAD_REQUEST,
            "STUDY_ALREADY_DONE",
            "该检查已完成影像上传，请勿重复上传",
            {"study_id": study.id},
        ) from None
    require_paid_bill(db, "EXAM", order.id, label="检查费")

    # 延迟导入：复用 main.py 中 /api/predict 已有的文件校验与原图保存逻辑，
    # 避免在路由模块 import 时与 main.py 形成循环依赖。
    from src.backend import main as api_main

    filename, image_bytes = api_main._read_and_validate_image(file)

    started_at = time.perf_counter()
    try:
        label, confidence, prob_pneumonia = predict_image(image_bytes)
    except Exception:
        logger.exception("影像检查 ONNX 推理失败（study_id=%s）", study.id)
        raise api_error(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "MODEL_UNAVAILABLE",
            "模型服务暂不可用，请稍后重试",
        ) from None
    inference_ms = max(0, int(round((time.perf_counter() - started_at) * 1000)))

    label = str(label).strip().upper()
    try:
        if label not in LABELS:
            raise ValueError("未知预测类别")
        if not all(
            math.isfinite(value) and 0.0 <= value <= 1.0
            for value in (confidence, prob_pneumonia)
        ):
            raise ValueError("预测概率超出有效范围")
    except (TypeError, ValueError):
        logger.exception("影像检查模型输出异常（study_id=%s）", study.id)
        raise api_error(
            status.HTTP_500_INTERNAL_SERVER_ERROR,
            "INTERNAL_ERROR",
            "模型输出异常，请稍后重试",
        ) from None

    heatmap_filename = generate_gradcam(image_bytes)
    heatmap_url = (
        f"{api_main.HEATMAP_URL_PREFIX}/{heatmap_filename}"
        if heatmap_filename
        else ""
    )
    original_url = api_main._save_original_image(filename, image_bytes)

    visit, registration, patient = _resolve_order_chain(db, order)

    study.image_url = original_url or study.image_url
    study.status = "DONE"
    if study.exam_time is None:
        study.exam_time = _utc_now_naive()
    if _role(current_user) == "TECHNICIAN" or not study.technician_id:
        study.technician_id = current_user.id

    record = HistoryRecord(
        # AI 结果归属申请医生，医生在历史记录中即可看到该患者的筛查结果；
        # 上传动作本身由 study.technician_id 记录。
        user_id=order.doctor_id or current_user.id,
        filename=filename[:255],
        prediction=label,
        confidence=float(confidence),
        prob_pneumonia=float(prob_pneumonia),
        age=_age_from_birth(patient.birth_date) if patient else None,
        gender=patient.gender if patient else None,
        original_url=original_url,
        heatmap_url=heatmap_url,
        study_id=study.id,
        patient_id=patient.id if patient else None,
    )
    db.add(record)

    report = _report_for_order(db, order.id)
    if report is None:
        today = datetime.now(timezone.utc).strftime("%Y%m%d")
        report = Report(
            order_id=order.id,
            report_no=next_number(
                db,
                Report,
                Report.report_no,
                f"RPT{today}",
                width=4,
            ),
            status="DRAFT",
            report_doctor_id=order.doctor_id,
        )
        db.add(report)
    report.ai_label = label
    report.conclusion = (
        f"AI 辅助筛查提示 {label}（肺炎概率 {prob_pneumonia:.4f}，"
        f"判定阈值 {PNEUMONIA_THRESHOLD}）；本结果仅作辅助参考，"
        "请医生结合病史与影像学表现复核。"
    )

    order.status = "EXECUTED" if str(order.status).upper() != "REPORTED" else order.status

    try:
        db.commit()
        db.refresh(study)
        db.refresh(record)
        db.refresh(report)
    except Exception:
        db.rollback()
        logger.exception("影像检查结果写回失败（study_id=%s）", study.id)
        raise api_error(
            status.HTTP_500_INTERNAL_SERVER_ERROR,
            "INTERNAL_ERROR",
            "检查结果保存失败，请稍后重试",
        ) from None

    return {
        "message": "影像已上传并完成 AI 辅助筛查，报告草稿已生成",
        "study": _to_study_dict(study, db),
        "prediction": {
            "probs": {
                "NORMAL": round(1.0 - float(prob_pneumonia), 6),
                "PNEUMONIA": round(float(prob_pneumonia), 6),
            },
            "label": label,
            "threshold": PNEUMONIA_THRESHOLD,
            "confidence": float(confidence),
        },
        "gradcam": {
            "status": "AVAILABLE" if heatmap_url else "UNAVAILABLE",
            "original_url": original_url,
            "heatmap_url": heatmap_url,
            "overlay_url": heatmap_url,
        },
        "record_id": record.id,
        "report_id": report.id,
        "model_version": api_main.MODEL_VERSION,
        "inference_ms": inference_ms,
    }
