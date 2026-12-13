"""SQLite 数据库配置、ORM 基类及业务表定义。"""

from __future__ import annotations

import logging
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Generator

from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    create_engine,
    event,
    inspect,
    text,
)
from sqlalchemy.orm import Session, declarative_base, relationship, sessionmaker

logger = logging.getLogger(__name__)

# 数据库文件统一放在项目根目录的 data 目录中，避免受启动目录影响。
PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DB_PATH = PROJECT_ROOT / "data" / "app.db"
DEFAULT_DATABASE_URL = f"sqlite:///{DEFAULT_DB_PATH.as_posix()}"
DATABASE_URL = os.getenv("DATABASE_URL", DEFAULT_DATABASE_URL)

if DATABASE_URL.startswith("sqlite"):
    DEFAULT_DB_PATH.parent.mkdir(parents=True, exist_ok=True)

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False},
    pool_pre_ping=True,
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


@event.listens_for(engine, "connect")
def _enable_sqlite_foreign_keys(dbapi_connection, _connection_record) -> None:
    """SQLite 默认不强制外键，连接建立后显式开启。"""

    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


def _utc_now_naive() -> datetime:
    """SQLite 不保留时区，统一存储无时区的 UTC 时间。"""

    return datetime.now(timezone.utc).replace(tzinfo=None)


class User(Base):
    """系统用户表。"""

    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(64), unique=True, index=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)
    full_name = Column(String(64), nullable=True)
    title = Column(String(64), nullable=True)
    department = Column(String(128), nullable=True)
    hospital = Column(String(255), nullable=True)
    license_no = Column(String(64), nullable=True)
    phone = Column(String(32), nullable=True)
    # D0 契约：角色与科室关联，is_active 用于禁用登录。
    # department_id 物理外键仅在新建库时由 create_all 创建；
    # 老库通过 _ensure_user_rbac_columns 以普通 INTEGER 列补加，避免 SQLite 重建表。
    role = Column(String(16), nullable=False, default="DOCTOR", index=True)
    department_id = Column(Integer, ForeignKey("departments.id"), nullable=True)
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, nullable=False, default=_utc_now_naive)

    history_records = relationship(
        "HistoryRecord",
        back_populates="user",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class HistoryRecord(Base):
    """一次 AI 辅助筛查的历史记录。"""

    __tablename__ = "history_records"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    filename = Column(String(255), nullable=False)
    prediction = Column(String(16), nullable=False, index=True)
    confidence = Column(Float, nullable=False)
    prob_pneumonia = Column(Float, nullable=False)
    age = Column(Integer, nullable=True)
    gender = Column(String(16), nullable=True)
    temperature = Column(Float, nullable=True)
    cough_days = Column(Integer, nullable=True)
    original_url = Column(String(512), nullable=True)
    heatmap_url = Column(String(512), nullable=True)
    doctor_label = Column(String(16), nullable=True)
    use_ai_judgement = Column(Boolean, nullable=True)
    # D0 契约：关联检查与患者；不加物理外键，保证历史 AI 记录不因业务删除而丢失。
    study_id = Column(Integer, nullable=True, index=True)
    patient_id = Column(Integer, nullable=True, index=True)
    created_at = Column(DateTime, nullable=False, default=_utc_now_naive, index=True)

    user = relationship("User", back_populates="history_records")


# ---------------------------------------------------------------------------
# D0 契约：智慧医院业务表。字段与枚举严格按 docs/D0_接口契约.md 第三节。
# 时间统一用 UTC naive；状态字段用字符串存枚举值，便于 SQLite 兼容。
# ---------------------------------------------------------------------------


class Department(Base):
    """科室表（门诊 / 医技 / 药房 / 行政）。"""

    __tablename__ = "departments"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(128), nullable=False)
    code = Column(String(32), nullable=False, unique=True, index=True)
    type = Column(String(16), nullable=False, default="OUTPATIENT")
    created_at = Column(DateTime, nullable=False, default=_utc_now_naive)


class Patient(Base):
    """患者主索引（就诊卡号 + 脱敏姓名）。"""

    __tablename__ = "patients"

    id = Column(Integer, primary_key=True, index=True)
    patient_no = Column(String(32), nullable=False, unique=True, index=True)
    name_masked = Column(String(64), nullable=False)
    gender = Column(String(16), nullable=True)
    birth_date = Column(Date, nullable=True)
    phone = Column(String(32), nullable=True)
    address = Column(String(255), nullable=True)
    created_at = Column(DateTime, nullable=False, default=_utc_now_naive)


class Registration(Base):
    """挂号记录。状态机：WAITING → IN_PROGRESS → DONE，任意状态可 CANCELLED。"""

    __tablename__ = "registrations"

    id = Column(Integer, primary_key=True, index=True)
    reg_no = Column(String(32), nullable=False, unique=True, index=True)
    patient_id = Column(
        Integer, ForeignKey("patients.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    doctor_id = Column(
        Integer, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    department_id = Column(
        Integer, ForeignKey("departments.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    status = Column(String(16), nullable=False, default="WAITING", index=True)
    reg_time = Column(DateTime, nullable=False, default=_utc_now_naive)
    created_at = Column(DateTime, nullable=False, default=_utc_now_naive)


class Visit(Base):
    """就诊记录（一次挂号对应唯一就诊）。"""

    __tablename__ = "visits"

    id = Column(Integer, primary_key=True, index=True)
    registration_id = Column(
        Integer,
        ForeignKey("registrations.id", ondelete="RESTRICT"),
        nullable=False,
        unique=True,
        index=True,
    )
    doctor_id = Column(
        Integer, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    chief_complaint = Column(String(255), nullable=True)
    present_illness = Column(String(1000), nullable=True)
    diagnosis = Column(String(1000), nullable=True)
    status = Column(String(16), nullable=False, default="IN_PROGRESS", index=True)
    created_at = Column(DateTime, nullable=False, default=_utc_now_naive)


class ExamOrder(Base):
    """检查申请单（影像 / 检验）。"""

    __tablename__ = "exam_orders"

    id = Column(Integer, primary_key=True, index=True)
    order_no = Column(String(32), nullable=False, unique=True, index=True)
    visit_id = Column(
        Integer, ForeignKey("visits.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    exam_type = Column(String(16), nullable=False, default="IMAGE", index=True)
    item = Column(String(128), nullable=False)
    doctor_id = Column(
        Integer, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    status = Column(String(16), nullable=False, default="ORDERED", index=True)
    pay_status = Column(String(16), nullable=False, default="UNPAID", index=True)
    created_at = Column(DateTime, nullable=False, default=_utc_now_naive)


class Study(Base):
    """影像科检查（技师登记、影像上传、AI 结果落点）。"""

    __tablename__ = "studies"

    id = Column(Integer, primary_key=True, index=True)
    order_id = Column(
        Integer, ForeignKey("exam_orders.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    technician_id = Column(
        Integer, ForeignKey("users.id", ondelete="RESTRICT"), nullable=True, index=True
    )
    image_url = Column(String(512), nullable=True)
    exam_time = Column(DateTime, nullable=True)
    status = Column(String(16), nullable=False, default="PENDING", index=True)
    created_at = Column(DateTime, nullable=False, default=_utc_now_naive)


class LabResult(Base):
    """检验科结果录入。"""

    __tablename__ = "lab_results"

    id = Column(Integer, primary_key=True, index=True)
    order_id = Column(
        Integer, ForeignKey("exam_orders.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    technician_id = Column(
        Integer, ForeignKey("users.id", ondelete="RESTRICT"), nullable=True, index=True
    )
    item = Column(String(128), nullable=False)
    result = Column(String(255), nullable=True)
    reference_range = Column(String(128), nullable=True)
    status = Column(String(16), nullable=False, default="DONE", index=True)
    created_at = Column(DateTime, nullable=False, default=_utc_now_naive)


class Drug(Base):
    """药品目录与库存。"""

    __tablename__ = "drugs"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(128), nullable=False, index=True)
    spec = Column(String(128), nullable=True)
    price = Column(Float, nullable=False, default=0.0)
    stock = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime, nullable=False, default=_utc_now_naive)


class Prescription(Base):
    """处方明细。"""

    __tablename__ = "prescriptions"

    id = Column(Integer, primary_key=True, index=True)
    visit_id = Column(
        Integer, ForeignKey("visits.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    doctor_id = Column(
        Integer, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    drug_id = Column(
        Integer, ForeignKey("drugs.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    quantity = Column(Integer, nullable=False, default=1)
    usage = Column(String(128), nullable=True)
    status = Column(String(16), nullable=False, default="ORDERED", index=True)
    pay_status = Column(String(16), nullable=False, default="UNPAID", index=True)
    created_at = Column(DateTime, nullable=False, default=_utc_now_naive)


class Bill(Base):
    """收费账单（挂号 / 检查 / 药品）。item_id 为多态关联，不设物理外键。"""

    __tablename__ = "bills"

    id = Column(Integer, primary_key=True, index=True)
    patient_id = Column(
        Integer, ForeignKey("patients.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    item_type = Column(String(16), nullable=False, index=True)
    item_id = Column(Integer, nullable=False, index=True)
    amount = Column(Float, nullable=False, default=0.0)
    pay_status = Column(String(16), nullable=False, default="UNPAID", index=True)
    paid_at = Column(DateTime, nullable=True)
    cashier_id = Column(
        Integer, ForeignKey("users.id", ondelete="RESTRICT"), nullable=True, index=True
    )
    created_at = Column(DateTime, nullable=False, default=_utc_now_naive)


class Report(Base):
    """检查报告（影像 / 检验），含 AI 标签与医生审核发布。"""

    __tablename__ = "reports"

    id = Column(Integer, primary_key=True, index=True)
    order_id = Column(
        Integer, ForeignKey("exam_orders.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    report_no = Column(String(32), nullable=False, unique=True, index=True)
    ai_label = Column(String(16), nullable=True)
    doctor_label = Column(String(16), nullable=True)
    conclusion = Column(String(1000), nullable=True)
    status = Column(String(16), nullable=False, default="DRAFT", index=True)
    report_doctor_id = Column(
        Integer, ForeignKey("users.id", ondelete="RESTRICT"), nullable=True, index=True
    )
    reviewed_by_id = Column(
        Integer, ForeignKey("users.id", ondelete="RESTRICT"), nullable=True, index=True
    )
    reviewed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, nullable=False, default=_utc_now_naive)


class AuditLog(Base):
    """操作审计日志（P1，预留表）。"""

    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, nullable=True, index=True)
    action = Column(String(64), nullable=False)
    resource = Column(String(128), nullable=True)
    created_at = Column(DateTime, nullable=False, default=_utc_now_naive, index=True)


def _migrate_legacy_history_table() -> None:
    """处理旧版 history_records 表结构，避免启动后查询缺列。

    旧表为空时直接重建；旧表有数据时先重命名备份，绝不静默删除历史数据。
    """

    inspector = inspect(engine)
    if not inspector.has_table(HistoryRecord.__tablename__):
        return

    existing_columns = {
        column["name"]
        for column in inspector.get_columns(HistoryRecord.__tablename__)
    }
    required_columns = {
        "id",
        "user_id",
        "filename",
        "prediction",
        "confidence",
        "prob_pneumonia",
        "created_at",
    }
    if required_columns.issubset(existing_columns):
        return

    with engine.begin() as connection:
        row_count = connection.execute(
            text("SELECT COUNT(*) FROM history_records")
        ).scalar_one()

        if row_count == 0:
            connection.execute(text("DROP TABLE history_records"))
            logger.warning("已删除空的旧版 history_records 表，将按新结构重建")
        else:
            backup_name = (
                "history_records_legacy_"
                + datetime.now().strftime("%Y%m%d%H%M%S")
            )
            connection.execute(
                text(f'ALTER TABLE history_records RENAME TO "{backup_name}"')
            )
            logger.warning(
                "检测到不兼容的旧版 history_records 表，已备份为 %s；"
                "新表将重新创建，旧数据未删除",
                backup_name,
            )


def _ensure_optional_history_columns() -> None:
    """为已有的 history_records 表补加新增临床字段，保留历史数据。"""

    inspector = inspect(engine)
    if not inspector.has_table(HistoryRecord.__tablename__):
        return

    existing_columns = {
        column["name"]
        for column in inspector.get_columns(HistoryRecord.__tablename__)
    }
    additions = {
        "age": "INTEGER",
        "gender": "VARCHAR(16)",
        "temperature": "FLOAT",
        "cough_days": "INTEGER",
        "original_url": "VARCHAR(512)",
        "heatmap_url": "VARCHAR(512)",
        "doctor_label": "VARCHAR(16)",
        "use_ai_judgement": "BOOLEAN",
    }

    with engine.begin() as connection:
        for column_name, column_type in additions.items():
            if column_name in existing_columns:
                continue
            connection.execute(
                text(
                    f"ALTER TABLE history_records "
                    f"ADD COLUMN {column_name} {column_type}"
                )
            )
            logger.info("已为 history_records 补充字段：%s", column_name)


def _ensure_user_profile_columns() -> None:
    """为已有的 users 表补加医生个人资料字段，保留既有账号。"""

    inspector = inspect(engine)
    if not inspector.has_table(User.__tablename__):
        return

    existing_columns = {
        column["name"]
        for column in inspector.get_columns(User.__tablename__)
    }
    additions = {
        "full_name": "VARCHAR(64)",
        "title": "VARCHAR(64)",
        "department": "VARCHAR(128)",
        "hospital": "VARCHAR(255)",
        "license_no": "VARCHAR(64)",
        "phone": "VARCHAR(32)",
    }

    with engine.begin() as connection:
        for column_name, column_type in additions.items():
            if column_name in existing_columns:
                continue
            connection.execute(
                text(
                    f"ALTER TABLE users ADD COLUMN {column_name} {column_type}"
                )
            )
            logger.info("已为 users 补充字段：%s", column_name)


def _ensure_user_rbac_columns() -> None:
    """为已有 users 表补加角色与科室字段，保留既有账号。

    注意：SQLite 无法用 ALTER TABLE ADD COLUMN 添加带外键约束的列，
    这里只加普通 INTEGER 列（department_id），物理外键仅在新建库时生效。
    """

    inspector = inspect(engine)
    if not inspector.has_table(User.__tablename__):
        return

    existing_columns = {
        column["name"]
        for column in inspector.get_columns(User.__tablename__)
    }
    additions = {
        "role": "VARCHAR(16) NOT NULL DEFAULT 'DOCTOR'",
        "department_id": "INTEGER",
        "is_active": "BOOLEAN NOT NULL DEFAULT 1",
    }

    with engine.begin() as connection:
        for column_name, column_type in additions.items():
            if column_name in existing_columns:
                continue
            connection.execute(
                text(f"ALTER TABLE users ADD COLUMN {column_name} {column_type}")
            )
            logger.info("已为 users 补充字段：%s", column_name)


def _ensure_history_link_columns() -> None:
    """为已有 history_records 补加关联列。只加列，不重建，历史 AI 数据零丢失。"""

    inspector = inspect(engine)
    if not inspector.has_table(HistoryRecord.__tablename__):
        return

    existing_columns = {
        column["name"]
        for column in inspector.get_columns(HistoryRecord.__tablename__)
    }
    additions = {
        "study_id": "INTEGER",
        "patient_id": "INTEGER",
    }

    with engine.begin() as connection:
        for column_name, column_type in additions.items():
            if column_name in existing_columns:
                continue
            connection.execute(
                text(
                    f"ALTER TABLE history_records "
                    f"ADD COLUMN {column_name} {column_type}"
                )
            )
            logger.info("已为 history_records 补充字段：%s", column_name)


def _ensure_report_review_columns() -> None:
    """为已有 reports 表补加审核人字段，保留既有报告数据。

    D0 契约原有 `report_doctor_id` 仅表示报告归属医生；报告中心在发布时
    需要单独记录「审核人」，因此补加 `reviewed_by_id`，只加列不重建。
    """

    inspector = inspect(engine)
    if not inspector.has_table(Report.__tablename__):
        return

    existing_columns = {
        column["name"]
        for column in inspector.get_columns(Report.__tablename__)
    }
    if "reviewed_by_id" in existing_columns:
        return

    with engine.begin() as connection:
        connection.execute(
            text("ALTER TABLE reports ADD COLUMN reviewed_by_id INTEGER")
        )
        logger.info("已为 reports 补充字段：reviewed_by_id")


def init_db() -> None:
    """迁移旧表并创建当前版本所需数据库表。"""

    _migrate_legacy_history_table()
    Base.metadata.create_all(bind=engine)
    _ensure_optional_history_columns()
    _ensure_user_profile_columns()
    _ensure_user_rbac_columns()
    _ensure_history_link_columns()
    _ensure_report_review_columns()


def get_db() -> Generator[Session, None, None]:
    """为每个请求提供独立的 SQLAlchemy 会话。"""

    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()