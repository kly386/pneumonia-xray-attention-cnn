"""智慧医院示例数据播种脚本（幂等，可重复执行）。

仅在 DATA_MODE=demo（默认）时允许执行；DATA_MODE=formal 时会拒绝写入。
运行：
    python -m src.backend.seed_demo
"""

from __future__ import annotations

import logging
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path

from src.backend.auth import ensure_demo_user
from src.backend.config import IS_DEMO_MODE
from src.backend.database import (
    Bill,
    Department,
    Drug,
    ExamOrder,
    HistoryRecord,
    LabResult,
    Patient,
    Prescription,
    Registration,
    Report,
    SessionLocal,
    Study,
    User,
    Visit,
    init_db,
)
from src.backend.hospital_common import parse_iso_date
from src.backend.utils import hash_password

logger = logging.getLogger(__name__)

DEMO_PASSWORD = "123456"
REGISTRATION_FEE = 25.0
EXAM_FEE = 120.0

_PROJECT_ROOT = Path(__file__).resolve().parents[2]
_UPLOAD_DIR = Path(__file__).resolve().parent / "uploads"
_ORIGINAL_URL_PREFIX = "/api/files/originals"
_HEATMAP_URL_PREFIX = "/api/files/heatmaps"
_DEMO_IMAGE_SAMPLES = {
    5: (
        _PROJECT_ROOT
        / "data"
        / "processed"
        / "val"
        / "PNEUMONIA"
        / "person1004_virus_1686.jpeg",
        _PROJECT_ROOT
        / "reports"
        / "figures"
        / "gradcam"
        / "person1004_virus_1686_PNEUMONIA__gradcam.png",
    ),
    6: (
        _PROJECT_ROOT
        / "data"
        / "processed"
        / "val"
        / "NORMAL"
        / "IM-0003-0001.jpeg",
        _PROJECT_ROOT
        / "reports"
        / "figures"
        / "gradcam"
        / "IM-0003-0001_NORMAL__gradcam.png",
    ),
    7: (
        _PROJECT_ROOT
        / "data"
        / "processed"
        / "val"
        / "PNEUMONIA"
        / "person1010_bacteria_2941.jpeg",
        _PROJECT_ROOT
        / "reports"
        / "figures"
        / "gradcam"
        / "person1010_bacteria_2941_PNEUMONIA__gradcam.png",
    ),
    8: (
        _PROJECT_ROOT
        / "data"
        / "processed"
        / "val"
        / "NORMAL"
        / "IM-0016-0001.jpeg",
        _PROJECT_ROOT
        / "reports"
        / "figures"
        / "gradcam"
        / "IM-0016-0001_NORMAL__gradcam.png",
    ),
    10: (
        _PROJECT_ROOT
        / "data"
        / "processed"
        / "val"
        / "PNEUMONIA"
        / "person1004_virus_1686.jpeg",
        _PROJECT_ROOT
        / "reports"
        / "figures"
        / "gradcam"
        / "person1004_virus_1686_PNEUMONIA__gradcam.png",
    ),
}


def _utc_now_naive() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _seed_demo_image(source: Path, subdir: str, filename: str) -> str:
    if not source.is_file():
        return ""
    target_dir = _UPLOAD_DIR / subdir
    target = target_dir / filename
    try:
        target_dir.mkdir(parents=True, exist_ok=True)
        if not target.exists():
            shutil.copy2(source, target)
    except OSError:
        logger.exception("示例图片写入失败：%s", source)
        return ""
    prefix = _ORIGINAL_URL_PREFIX if subdir == "originals" else _HEATMAP_URL_PREFIX
    return f"{prefix}/{filename}"


def _ensure_department(db, name: str, code: str, dept_type: str) -> Department:
    item = db.query(Department).filter(Department.code == code).first()
    if item is None:
        item = Department(name=name, code=code, type=dept_type)
        db.add(item)
        db.flush()
    else:
        item.name = name
        item.type = dept_type
    return item


def _ensure_user(
    db,
    username: str,
    role: str,
    department: Department | None,
    full_name: str,
    title: str,
    *,
    keep_existing_profile: bool = False,
) -> User:
    item = db.query(User).filter(User.username == username).first()
    if item is None:
        item = User(
            username=username,
            hashed_password=hash_password(DEMO_PASSWORD),
            role=role,
            department_id=department.id if department else None,
            department=department.name if department else None,
            full_name=full_name,
            title=title,
            is_active=True,
        )
        db.add(item)
        db.flush()
        return item

    item.role = role
    item.is_active = True
    if department:
        item.department_id = department.id
        item.department = department.name
    legacy_name = "演示" in (item.full_name or "") or "（演示）" in (item.full_name or "")
    legacy_title = "演示" in (item.title or "")
    if not keep_existing_profile or legacy_name or legacy_title:
        item.full_name = full_name
        item.title = title
    return item


def _ensure_patient(
    db,
    patient_no: str,
    name_masked: str,
    gender: str,
    birth_date: str,
    phone: str,
) -> Patient:
    item = db.query(Patient).filter(Patient.patient_no == patient_no).first()
    if item is None:
        item = Patient(
            patient_no=patient_no,
            name_masked=name_masked,
            gender=gender,
            birth_date=parse_iso_date(birth_date, "出生日期"),
            phone=phone,
            address="示例地址（非真实信息）",
        )
        db.add(item)
        db.flush()
    return item


def _ensure_drug(db, name: str, spec: str, price: float, stock: int) -> Drug:
    item = db.query(Drug).filter(Drug.name == name).first()
    if item is None:
        item = Drug(name=name, spec=spec, price=price, stock=stock)
        db.add(item)
        db.flush()
    else:
        item.spec = spec
        item.price = price
    return item


def _ensure_bill(
    db,
    patient_id: int,
    item_type: str,
    item_id: int,
    amount: float,
    pay_status: str,
    cashier: User | None,
) -> Bill:
    item = (
        db.query(Bill)
        .filter(
            Bill.patient_id == patient_id,
            Bill.item_type == item_type,
            Bill.item_id == item_id,
        )
        .first()
    )
    if item is None:
        item = Bill(
            patient_id=patient_id,
            item_type=item_type,
            item_id=item_id,
            amount=amount,
            pay_status=pay_status,
            paid_at=_utc_now_naive() if pay_status == "PAID" else None,
            cashier_id=cashier.id if cashier else None,
        )
        db.add(item)
        db.flush()
    else:
        item.patient_id = patient_id
        item.amount = amount
        # 缴费状态单向流转：示例数据只补缴，不把已缴费账单回退为未缴费。
        if pay_status == "PAID" and item.pay_status != "PAID":
            item.pay_status = "PAID"
            item.paid_at = _utc_now_naive()
            if cashier is not None:
                item.cashier_id = cashier.id
    return item


def _ensure_registration(
    db,
    *,
    reg_no: str,
    patient: Patient,
    doctor: User,
    department: Department,
    status: str,
    minutes_ago: int,
    bill_paid: bool,
    cashier: User,
) -> Registration:
    item = db.query(Registration).filter(Registration.reg_no == reg_no).first()
    if item is None:
        item = Registration(
            reg_no=reg_no,
            patient_id=patient.id,
            doctor_id=doctor.id,
            department_id=department.id,
            status=status,
            reg_time=_utc_now_naive() - timedelta(minutes=minutes_ago),
        )
        db.add(item)
        db.flush()
    else:
        item.patient_id = patient.id
        item.doctor_id = doctor.id
        item.department_id = department.id
        item.status = status

    # 先缴费后接诊：IN_PROGRESS / DONE 的演示挂号费必须已缴。
    _ensure_bill(
        db,
        patient.id,
        "REGISTRATION",
        item.id,
        REGISTRATION_FEE,
        "PAID" if bill_paid else "UNPAID",
        cashier if bill_paid else None,
    )
    return item


def _ensure_visit(
    db,
    registration: Registration,
    doctor: User,
    status: str,
) -> Visit:
    item = db.query(Visit).filter(Visit.registration_id == registration.id).first()
    if item is None:
        item = Visit(
            registration_id=registration.id,
            doctor_id=doctor.id,
            chief_complaint="咳嗽（示例数据）",
            present_illness="示例主诉，非真实患者信息",
            diagnosis="待影像科检查结果（示例数据）",
            status=status,
        )
        db.add(item)
        db.flush()
    else:
        item.doctor_id = doctor.id
        item.status = status
    return item


def _ensure_exam_order(
    db,
    *,
    order_no: str,
    visit: Visit,
    doctor: User,
    exam_type: str,
    item_name: str,
    status: str,
    pay_status: str,
    cashier: User | None,
    patient: Patient,
) -> ExamOrder:
    item = db.query(ExamOrder).filter(ExamOrder.order_no == order_no).first()
    if item is None:
        item = ExamOrder(
            order_no=order_no,
            visit_id=visit.id,
            exam_type=exam_type,
            item=item_name,
            doctor_id=doctor.id,
            status=status,
            pay_status=pay_status,
        )
        db.add(item)
        db.flush()
    else:
        item.visit_id = visit.id
        item.exam_type = exam_type
        item.item = item_name
        item.doctor_id = doctor.id
        item.status = status
        item.pay_status = pay_status

    # 无论是否已缴费都生成检查费账单：未缴费账单用于展示收费前置拦截。
    _ensure_bill(
        db,
        patient.id,
        "EXAM",
        item.id,
        EXAM_FEE,
        "PAID" if pay_status == "PAID" else "UNPAID",
        cashier if pay_status == "PAID" else None,
    )
    return item


def _ensure_study(
    db,
    order: ExamOrder,
    technician: User,
    *,
    image_url: str | None = None,
) -> Study:
    item = db.query(Study).filter(Study.order_id == order.id).first()
    if item is None:
        item = Study(
            order_id=order.id,
            technician_id=technician.id,
            image_url=image_url,
            exam_time=_utc_now_naive(),
            status="DONE",
        )
        db.add(item)
        db.flush()
    else:
        item.technician_id = technician.id
        if image_url:
            item.image_url = image_url
    return item


def _ensure_report(
    db,
    order: ExamOrder,
    report_no: str,
    doctor: User,
    *,
    ai_label: str | None = None,
    doctor_label: str | None = None,
    status: str = "DRAFT",
    reviewed_by: User | None = None,
    conclusion: str | None = None,
) -> Report:
    """幂等维护报告：草稿保留待复核，发布报告写入审核人与审核时间。"""

    item = db.query(Report).filter(Report.report_no == report_no).first()
    if item is None:
        item = Report(order_id=order.id, report_no=report_no)
        db.add(item)
        db.flush()

    item.order_id = order.id
    item.report_doctor_id = doctor.id
    item.ai_label = ai_label
    item.doctor_label = doctor_label
    item.status = status
    if conclusion is not None:
        item.conclusion = conclusion
    elif not item.conclusion:
        item.conclusion = "影像检查已完成，AI 结果与报告草稿待医生复核（示例数据）"

    if status == "PUBLISHED":
        reviewer = reviewed_by or doctor
        item.reviewed_by_id = reviewer.id
        if item.reviewed_at is None:
            item.reviewed_at = _utc_now_naive() - timedelta(minutes=30)
    else:
        item.reviewed_by_id = None
        item.reviewed_at = None
    return item


def _ensure_history_record(
    db,
    *,
    doctor: User,
    patient: Patient,
    study: Study,
    prediction: str,
    confidence: float,
    original_url: str = "",
    heatmap_url: str = "",
) -> HistoryRecord:
    """为示例患者关联一条 AI 筛查记录，供医生接诊抽屉展示。"""

    filename = f"demo_{patient.patient_no}_{study.id}.png"
    item = (
        db.query(HistoryRecord)
        .filter(
            HistoryRecord.patient_id == patient.id,
            HistoryRecord.study_id == study.id,
            HistoryRecord.filename == filename,
        )
        .first()
    )
    if item is None:
        item = HistoryRecord(
            user_id=doctor.id,
            filename=filename,
            prediction=prediction,
            confidence=confidence,
            prob_pneumonia=confidence if prediction == "PNEUMONIA" else 1 - confidence,
            age=45,
            gender=patient.gender,
            original_url=original_url or None,
            heatmap_url=heatmap_url or None,
            study_id=study.id,
            patient_id=patient.id,
        )
        db.add(item)
        db.flush()
    else:
        item.user_id = doctor.id
        item.patient_id = patient.id
        item.study_id = study.id
        item.prediction = prediction
        item.confidence = confidence
        item.prob_pneumonia = (
            confidence if prediction == "PNEUMONIA" else 1 - confidence
        )
        if original_url:
            item.original_url = original_url
        if heatmap_url:
            item.heatmap_url = heatmap_url
    return item


def _ensure_lab_result(db, order: ExamOrder, technician: User, item_name: str) -> LabResult:
    item = (
        db.query(LabResult)
        .filter(LabResult.order_id == order.id, LabResult.item == item_name)
        .first()
    )
    if item is None:
        item = LabResult(
            order_id=order.id,
            technician_id=technician.id,
            item=item_name,
            result="示例数据，无临床意义",
            reference_range="—",
            status="DONE",
        )
        db.add(item)
        db.flush()
    else:
        item.technician_id = technician.id
    return item


def _ensure_prescription(
    db,
    *,
    drug: Drug,
    patient: Patient,
    visit: Visit,
    doctor: User,
    cashier: User,
    quantity: int,
    pay_status: str,
) -> Prescription:
    existing = (
        db.query(Prescription)
        .filter(
            Prescription.drug_id == drug.id,
            Prescription.visit_id == visit.id,
            Prescription.quantity == quantity,
        )
        .first()
    )
    if existing is not None:
        existing.doctor_id = doctor.id
        existing.pay_status = pay_status
        existing.status = "DISPENSED" if pay_status == "PAID" else "ORDERED"
        _ensure_bill(
            db,
            patient.id,
            "DRUG",
            existing.id,
            round(float(drug.price) * quantity, 2),
            pay_status,
            cashier if pay_status == "PAID" else None,
        )
        return existing

    item = Prescription(
        visit_id=visit.id,
        doctor_id=doctor.id,
        drug_id=drug.id,
        quantity=quantity,
        usage="示例用药，非真实处方",
        status="DISPENSED" if pay_status == "PAID" else "ORDERED",
        pay_status=pay_status,
    )
    db.add(item)
    db.flush()

    # 仅新处方扣库存；已缴费示例处方视为已完成发药。
    if pay_status == "PAID":
        drug.stock -= quantity
    _ensure_bill(
        db,
        patient.id,
        "DRUG",
        item.id,
        round(float(drug.price) * quantity, 2),
        pay_status,
        cashier if pay_status == "PAID" else None,
    )
    return item


def seed_demo() -> dict:
    """写入幂等示例数据，返回各实体数量；正式模式拒绝执行。"""

    if not IS_DEMO_MODE:
        raise RuntimeError(
            "当前 DATA_MODE=formal，禁止写入示例数据。"
            "如需播种示例数据，请使用 DATA_MODE=demo 启动或执行脚本。"
        )

    init_db()
    db = SessionLocal()
    try:
        # 1. 科室
        outpatient = _ensure_department(db, "呼吸内科", "OUTPATIENT", "OUTPATIENT")
        imaging = _ensure_department(db, "影像科", "MEDTECH", "MEDTECH")
        laboratory = _ensure_department(db, "检验科", "LAB", "MEDTECH")
        pharmacy = _ensure_department(db, "药房", "PHARMACY", "PHARMACY")
        admin_dept = _ensure_department(db, "医务处", "ADMIN", "ADMIN")
        db.commit()

        # 2. D0 契约的 6 个演示账号；doctor 为主医生账号（DOCTOR），physician 仅作兼容别名。
        ensure_demo_user()
        admin = _ensure_user(
            db, "admin", "ADMIN", admin_dept, "系统管理员", "管理员"
        )
        doctor_user = _ensure_user(
            db, "doctor", "DOCTOR", outpatient, "王医生", "主治医师", keep_existing_profile=True
        )
        _ensure_user(
            db, "physician", "DOCTOR", outpatient, "李医生", "主治医师"
        )
        technician = _ensure_user(
            db, "technician", "TECHNICIAN", imaging, "李技师", "影像技师"
        )
        lab_technician = technician
        pharmacist = _ensure_user(
            db, "pharmacist", "PHARMACIST", pharmacy, "赵药师", "药师"
        )
        cashier = _ensure_user(
            db, "cashier", "CASHIER", outpatient, "收费员", "收费员"
        )
        db.commit()

        # 3. 脱敏患者
        patient_seed = [
            ("P20260001", "张*", "MALE", "1985-03-12", "138****0001"),
            ("P20260002", "李*", "FEMALE", "1992-07-08", "138****0002"),
            ("P20260003", "王**", "MALE", "1976-11-23", "138****0003"),
            ("P20260004", "刘*", "FEMALE", "1998-01-15", "138****0004"),
            ("P20260005", "陈**", "MALE", "1968-09-30", "138****0005"),
            ("P20260006", "杨*", "FEMALE", "1989-05-18", "138****0006"),
            ("P20260007", "赵**", "MALE", "1959-12-02", "138****0007"),
            ("P20260008", "黄*", "FEMALE", "2001-04-26", "138****0008"),
            ("P20260009", "周**", "MALE", "1971-08-14", "138****0009"),
            ("P20260010", "吴*", "FEMALE", "1995-02-11", "138****0010"),
            ("P20260011", "徐**", "MALE", "1980-06-19", "138****0011"),
            ("P20260012", "孙*", "FEMALE", "2003-10-05", "138****0012"),
        ]
        patients = [
            _ensure_patient(db, *row) for row in patient_seed
        ]
        db.commit()

        # 4. 挂号 → 接诊 → 检查申请 → 影像/检验 → 报告 → 收费主线
        today = datetime.now(timezone.utc).strftime("%Y%m%d")
        registration_specs = [
            (1, "WAITING", 5, False),
            (2, "WAITING", 12, True),
            (3, "IN_PROGRESS", 25, True),
            (4, "IN_PROGRESS", 31, True),
            (5, "DONE", 75, True),
            (6, "DONE", 96, True),
            (7, "DONE", 140, True),
            (8, "DONE", 180, True),
            (9, "CANCELLED", 210, True),
            (10, "DONE", 260, True),
        ]
        registrations: list[Registration] = []
        visits: dict[int, Visit] = {}
        for index, status, minutes_ago, bill_paid in registration_specs:
            registration = _ensure_registration(
                db,
                reg_no=f"R{today}{index:04d}",
                patient=patients[index - 1],
                doctor=doctor_user,
                department=outpatient,
                status=status,
                minutes_ago=minutes_ago,
                bill_paid=bill_paid,
                cashier=cashier,
            )
            registrations.append(registration)
            if status in {"IN_PROGRESS", "DONE"}:
                # 8、10 的病历结论留空，作为“待完善病历”示例。
                visits[index] = _ensure_visit(
                    db, registration, doctor_user, status
                )

        # 影像报告示例覆盖三种状态，便于演示报告中心与 AI 采纳率：
        #   5 / 6：已发布且采纳 AI 标签；7：已发布但医生否决 AI；
        #   8 / 10：待医生复核的草稿。
        image_report_specs = {
            5: {"prediction": "PNEUMONIA", "confidence": 0.91,
                "status": "PUBLISHED", "doctor_label": "PNEUMONIA"},
            6: {"prediction": "NORMAL", "confidence": 0.86,
                "status": "PUBLISHED", "doctor_label": "NORMAL"},
            7: {"prediction": "PNEUMONIA", "confidence": 0.91,
                "status": "PUBLISHED", "doctor_label": "NORMAL"},
            8: {"prediction": "NORMAL", "confidence": 0.86,
                "status": "DRAFT", "doctor_label": None},
            10: {"prediction": "PNEUMONIA", "confidence": 0.91,
                 "status": "DRAFT", "doctor_label": None},
        }
        for index in (5, 6, 7, 8, 10):
            visit = visits[index]
            patient = patients[index - 1]
            spec = image_report_specs[index]
            image_order = _ensure_exam_order(
                db,
                order_no=f"E{today}{index:04d}",
                visit=visit,
                doctor=doctor_user,
                exam_type="IMAGE",
                item_name="胸部 X 光片（AI 辅助筛查）",
                status="REPORTED" if spec["status"] == "PUBLISHED" else "EXECUTED",
                pay_status="PAID",
                cashier=cashier,
                patient=patient,
            )
            original_url = ""
            heatmap_url = ""
            sample = _DEMO_IMAGE_SAMPLES.get(index)
            if sample:
                original_source, heatmap_source = sample
                original_url = _seed_demo_image(
                    original_source,
                    "originals",
                    f"demo_report_{index}_original{original_source.suffix.lower()}",
                )
                heatmap_url = _seed_demo_image(
                    heatmap_source,
                    "heatmaps",
                    f"demo_report_{index}_gradcam.png",
                )
            study = _ensure_study(
                db,
                image_order,
                technician,
                image_url=original_url or None,
            )
            if spec["status"] == "PUBLISHED":
                conclusion = (
                    "双肺见斑片状实变影，考虑感染性病变（示例数据），"
                    "请结合临床与检验结果复核。"
                    if spec["prediction"] == "PNEUMONIA"
                    else "双肺纹理清晰，未见明显实变影（示例数据），请结合临床复核。"
                )
            else:
                conclusion = "AI 辅助筛查已完成，结果与结论待医生复核（示例数据）。"
            _ensure_report(
                db,
                image_order,
                f"RPT{today}{index:04d}",
                doctor_user,
                ai_label=spec["prediction"],
                doctor_label=spec["doctor_label"],
                status=spec["status"],
                reviewed_by=doctor_user,
                conclusion=conclusion,
            )
            _ensure_history_record(
                db,
                doctor=doctor_user,
                patient=patient,
                study=study,
                prediction=spec["prediction"],
                confidence=spec["confidence"],
                original_url=original_url,
                heatmap_url=heatmap_url,
            )

        lab_order = _ensure_exam_order(
            db,
            order_no=f"L{today}0006",
            visit=visits[6],
            doctor=doctor_user,
            exam_type="LAB",
            item_name="血常规",
            status="REPORTED",
            pay_status="PAID",
            cashier=cashier,
            patient=patients[5],
        )
        _ensure_lab_result(db, lab_order, lab_technician, "白细胞计数")
        _ensure_report(
            db,
            lab_order,
            f"LRPT{today}0006",
            doctor_user,
            ai_label=None,
            doctor_label=None,
            status="PUBLISHED",
            reviewed_by=doctor_user,
            conclusion=(
                "血常规：白细胞计数处于参考范围，未见明显感染征象（示例数据），"
                "请结合影像与临床表现综合判断。"
            ),
        )

        # 一张未缴费检查申请，供收费示例使用。
        _ensure_exam_order(
            db,
            order_no=f"E{today}0004",
            visit=visits[4],
            doctor=doctor_user,
            exam_type="IMAGE",
            item_name="胸部 X 光片（AI 辅助筛查）",
            status="ORDERED",
            pay_status="UNPAID",
            cashier=None,
            patient=patients[3],
        )
        db.commit()

        # 5. 药品目录与发药流水
        drug_specs = [
            ("阿莫西林胶囊", "0.25g × 24粒", 18.5, 80),
            ("布洛芬缓释胶囊", "0.3g × 20粒", 22.0, 65),
            ("氨溴索口服液", "100ml", 28.0, 42),
            ("头孢克肟片", "0.1g × 12片", 35.5, 8),
            ("对乙酰氨基酚片", "0.5g × 20片", 12.0, 120),
            ("生理盐水", "500ml", 9.5, 55),
            ("一次性注射器", "5ml × 10支", 15.0, 90),
            ("医用外科口罩", "50只装", 25.0, 6),
        ]
        drugs = [_ensure_drug(db, *row) for row in drug_specs]
        db.commit()

        _ensure_prescription(
            db,
            drug=drugs[0],
            patient=patients[4],
            visit=visits[5],
            doctor=doctor_user,
            cashier=cashier,
            quantity=2,
            pay_status="PAID",
        )
        _ensure_prescription(
            db,
            drug=drugs[2],
            patient=patients[6],
            visit=visits[7],
            doctor=doctor_user,
            cashier=cashier,
            quantity=1,
            pay_status="UNPAID",
        )
        db.commit()

        counts = {
            "departments": db.query(Department).count(),
            "users": db.query(User).count(),
            "patients": db.query(Patient).count(),
            "registrations": db.query(Registration).count(),
            "visits": db.query(Visit).count(),
            "exam_orders": db.query(ExamOrder).count(),
            "studies": db.query(Study).count(),
            "lab_results": db.query(LabResult).count(),
            "drugs": db.query(Drug).count(),
            "prescriptions": db.query(Prescription).count(),
            "bills": db.query(Bill).count(),
            "reports": db.query(Report).count(),
            "history_records": db.query(HistoryRecord).count(),
        }
        logger.info("示例数据已就绪：%s", counts)
        return counts
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    result = seed_demo()
    print("示例数据播种完成：")
    for key, value in result.items():
        print(f"  {key}: {value}")
