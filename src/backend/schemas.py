"""后端 API 使用的 Pydantic 请求与响应模型。"""

from __future__ import annotations

from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


class UserCreate(BaseModel):
    """注册请求。"""

    username: str = Field(min_length=3, max_length=64)
    password: str = Field(min_length=6, max_length=72)
    full_name: Optional[str] = Field(default=None, max_length=64)
    title: Optional[str] = Field(default=None, max_length=64)
    department: Optional[str] = Field(default=None, max_length=128)
    hospital: Optional[str] = Field(default=None, max_length=255)
    license_no: Optional[str] = Field(default=None, max_length=64)
    phone: Optional[str] = Field(default=None, max_length=32)


class UserProfileUpdate(BaseModel):
    """医生个人资料更新请求。"""

    full_name: Optional[str] = Field(default=None, max_length=64)
    title: Optional[str] = Field(default=None, max_length=64)
    department: Optional[str] = Field(default=None, max_length=128)
    hospital: Optional[str] = Field(default=None, max_length=255)
    license_no: Optional[str] = Field(default=None, max_length=64)
    phone: Optional[str] = Field(default=None, max_length=32)


class LoginRequest(BaseModel):
    """登录请求。"""

    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=72)
    captcha_id: Optional[str] = Field(default=None, max_length=64)
    captcha_code: Optional[str] = Field(default=None, max_length=16)


class CaptchaResponse(BaseModel):
    """图形验证码响应。"""

    captcha_id: str
    image: str
    expires_in: int


class UserResponse(BaseModel):
    """返回给前端的用户公开信息。"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    full_name: Optional[str] = None
    title: Optional[str] = None
    department: Optional[str] = None
    hospital: Optional[str] = None
    license_no: Optional[str] = None
    phone: Optional[str] = None
    role: str = "DOCTOR"
    department_id: Optional[int] = None
    created_at: datetime


class Token(BaseModel):
    """登录成功后的 JWT 响应。"""

    access_token: str
    token_type: str = "Bearer"
    expires_in: int
    user: UserResponse


class ClinicalInfo(BaseModel):
    """可选临床信息，用于影像概率的晚期融合。"""

    model_config = ConfigDict(extra="forbid")

    age: Optional[int] = Field(default=None, ge=0, le=120)
    gender: Optional[Literal["MALE", "FEMALE"]] = None
    temperature: Optional[float] = Field(default=None, ge=30.0, le=45.0)
    cough_days: Optional[int] = Field(default=None, ge=0, le=365)


class Probabilities(BaseModel):
    """两类别的概率。"""

    NORMAL: float = Field(ge=0.0, le=1.0)
    PNEUMONIA: float = Field(ge=0.0, le=1.0)


class PredictionInfo(BaseModel):
    """单次模型预测结果。"""

    probs: Probabilities
    label: str
    threshold: float
    confidence: float = Field(ge=0.0, le=1.0)


class GradCAMInfo(BaseModel):
    """Grad-CAM 可视化信息。"""

    status: str
    original_url: str = ""
    heatmap_url: str = ""
    overlay_url: str = ""


class ImageResult(BaseModel):
    """多图筛查中单张影像的预测结果。"""

    filename: str
    label: str
    final_label: str = ""
    confidence: float = Field(ge=0.0, le=1.0)
    prob_pneumonia: float = Field(ge=0.0, le=1.0)
    final_prob: float = Field(default=0.0, ge=0.0, le=1.0)
    clinical_risk: str = ""
    age: Optional[int] = None
    gender: Optional[str] = None
    temperature: Optional[float] = None
    cough_days: Optional[int] = None
    original_url: str = ""
    heatmap_url: str = ""


class PredictResponse(BaseModel):
    """预测接口响应。"""

    request_id: str
    record_id: int
    filename: str
    prediction: PredictionInfo
    gradcam: GradCAMInfo
    heatmap_url: str = ""
    original_url: str = ""
    images: list[ImageResult] = []
    primary_index: int = 0
    image_prob: float = Field(ge=0.0, le=1.0)
    clinical_risk: str
    final_prob: float = Field(ge=0.0, le=1.0)
    model_version: str
    inference_ms: int
    created_at: datetime


class HistoryItem(BaseModel):
    """历史记录列表项。"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    filename: str
    prediction: str
    confidence: float
    prob_pneumonia: float
    age: Optional[int] = None
    gender: Optional[str] = None
    temperature: Optional[float] = None
    cough_days: Optional[int] = None
    original_url: Optional[str] = ""
    heatmap_url: Optional[str] = ""
    doctor_label: Optional[Literal["NORMAL", "PNEUMONIA"]] = None
    use_ai_judgement: Optional[bool] = None
    patient_id: Optional[int] = None
    study_id: Optional[int] = None
    created_at: datetime


class JudgementUpdate(BaseModel):
    """医生初步评判：是否采用 AI 判定或改为医生判定。"""

    use_ai_judgement: bool
    doctor_label: Optional[Literal["NORMAL", "PNEUMONIA"]] = None


class HistoryResponse(BaseModel):
    """分页历史记录响应。"""

    page: int
    page_size: int
    total: int
    items: list[HistoryItem]


class TrendPoint(BaseModel):
    """近 7 天趋势中的单日数据。"""

    date: str
    normal: int
    pneumonia: int
    total: int


class AgeBucket(BaseModel):
    """按年龄段聚合的阴阳性人数。"""

    age_group: str
    normal: int
    pneumonia: int
    total: int


class GenderBucket(BaseModel):
    """按性别聚合的阴阳性人数。"""

    gender: str
    normal: int
    pneumonia: int
    total: int


class DashboardResponse(BaseModel):
    """数据看板响应。"""

    total_diagnoses: int
    pneumonia_count: int
    normal_count: int
    pneumonia_rate: float
    last_7_days: list[TrendPoint]
    age_distribution: list[AgeBucket]
    gender_distribution: list[GenderBucket]


class ModelInfoResponse(BaseModel):
    """模型信息看板响应。"""

    model_name: str
    architecture: str
    deployment_format: str
    accuracy: float
    auc: float
    threshold: float
    input_shape: list[int]
    class_order: list[str]


class MessageResponse(BaseModel):
    """通用消息响应。"""

    message: str


# ---------------------------------------------------------------------------
# 医院业务模块请求模型（D0 契约）
# ---------------------------------------------------------------------------


class DepartmentCreate(BaseModel):
    """新建科室。"""

    name: str = Field(min_length=1, max_length=64)
    code: str = Field(min_length=1, max_length=32)
    type: str = Field(default="OUTPATIENT", max_length=16)


class DepartmentUpdate(BaseModel):
    """更新科室。"""

    name: Optional[str] = Field(default=None, min_length=1, max_length=64)
    code: Optional[str] = Field(default=None, min_length=1, max_length=32)
    type: Optional[str] = Field(default=None, min_length=1, max_length=16)


class AdminUserCreate(BaseModel):
    """管理员创建医院账号。"""

    username: str = Field(min_length=3, max_length=64)
    password: str = Field(min_length=6, max_length=72)
    role: str = Field(default="DOCTOR", max_length=16)
    department_id: Optional[int] = None
    full_name: Optional[str] = Field(default=None, max_length=64)
    title: Optional[str] = Field(default=None, max_length=64)
    department: Optional[str] = Field(default=None, max_length=128)
    hospital: Optional[str] = Field(default=None, max_length=255)
    license_no: Optional[str] = Field(default=None, max_length=64)
    phone: Optional[str] = Field(default=None, max_length=32)


class AdminUserUpdate(BaseModel):
    """管理员更新医院账号。"""

    username: Optional[str] = Field(default=None, min_length=3, max_length=64)
    password: Optional[str] = Field(default=None, min_length=6, max_length=72)
    role: Optional[str] = Field(default=None, max_length=16)
    department_id: Optional[int] = None
    full_name: Optional[str] = Field(default=None, max_length=64)
    title: Optional[str] = Field(default=None, max_length=64)
    department: Optional[str] = Field(default=None, max_length=128)
    hospital: Optional[str] = Field(default=None, max_length=255)
    license_no: Optional[str] = Field(default=None, max_length=64)
    phone: Optional[str] = Field(default=None, max_length=32)
    is_active: Optional[bool] = None


class PatientCreate(BaseModel):
    """新建脱敏患者。"""

    name_masked: str = Field(min_length=1, max_length=64)
    patient_no: Optional[str] = Field(default=None, max_length=32)
    gender: Optional[str] = Field(default=None, max_length=16)
    birth_date: Optional[str] = Field(default=None, max_length=16)
    phone: Optional[str] = Field(default=None, max_length=32)
    address: Optional[str] = Field(default=None, max_length=255)


class PatientUpdate(BaseModel):
    """更新脱敏患者。"""

    name_masked: Optional[str] = Field(default=None, min_length=1, max_length=64)
    patient_no: Optional[str] = Field(default=None, min_length=1, max_length=32)
    gender: Optional[str] = Field(default=None, max_length=16)
    birth_date: Optional[str] = Field(default=None, max_length=16)
    phone: Optional[str] = Field(default=None, max_length=32)
    address: Optional[str] = Field(default=None, max_length=255)


class RegistrationCreate(BaseModel):
    """新建挂号。"""

    patient_id: int = Field(gt=0)
    doctor_id: int = Field(gt=0)
    department_id: Optional[int] = None


class RegistrationUpdate(BaseModel):
    """修改挂号基础信息（仅候诊状态可改）。"""

    patient_id: Optional[int] = Field(default=None, gt=0)
    doctor_id: Optional[int] = Field(default=None, gt=0)
    department_id: Optional[int] = Field(default=None, gt=0)


class BillCreate(BaseModel):
    """新建收费项目。"""

    patient_id: int = Field(gt=0)
    item_type: str = Field(min_length=1, max_length=16)
    item_id: int = Field(gt=0)
    amount: float = Field(gt=0)


class BillUpdate(BaseModel):
    """修改未缴费账单。"""

    patient_id: Optional[int] = Field(default=None, gt=0)
    item_type: Optional[str] = Field(default=None, min_length=1, max_length=16)
    item_id: Optional[int] = Field(default=None, gt=0)
    amount: Optional[float] = Field(default=None, gt=0)


class DrugCreate(BaseModel):
    """新建药品。"""

    name: str = Field(min_length=1, max_length=128)
    spec: Optional[str] = Field(default=None, max_length=64)
    price: float = Field(default=0.0, ge=0)
    stock: int = Field(default=0, ge=0)


class DrugUpdate(BaseModel):
    """更新药品目录与库存。"""

    name: Optional[str] = Field(default=None, min_length=1, max_length=128)
    spec: Optional[str] = Field(default=None, max_length=64)
    price: Optional[float] = Field(default=None, ge=0)
    stock: Optional[int] = Field(default=None, ge=0)


class DrugDispense(BaseModel):
    """药房发药。"""

    quantity: int = Field(gt=0)
    visit_id: int = Field(gt=0)
    patient_id: Optional[int] = Field(default=None, gt=0)
    usage: Optional[str] = Field(default=None, max_length=255)
    pay_status: str = Field(default="UNPAID", max_length=16)


class VisitRecordUpdate(BaseModel):
    """医生在接诊抽屉里书写电子病历。"""

    chief_complaint: Optional[str] = Field(default=None, max_length=255)
    present_illness: Optional[str] = Field(default=None, max_length=1000)
    diagnosis: Optional[str] = Field(default=None, max_length=255)


class PrescriptionOrderCreate(BaseModel):
    """医生开具处方，药房后续发药扣库存。"""

    drug_id: int = Field(gt=0)
    quantity: int = Field(gt=0)
    usage: Optional[str] = Field(default=None, max_length=255)


class ExamOrderCreate(BaseModel):
    """医生在就诊中开具影像 / 检验检查申请。"""

    visit_id: int = Field(gt=0)
    exam_type: str = Field(default="IMAGE", max_length=16)
    item: str = Field(min_length=1, max_length=128)


class ExamOrderUpdate(BaseModel):
    """修改尚未执行的检查申请。"""

    exam_type: Optional[str] = Field(default=None, min_length=1, max_length=16)
    item: Optional[str] = Field(default=None, min_length=1, max_length=128)


class LabResultCreate(BaseModel):
    """技师为检验申请录入检验结果。"""

    order_id: int = Field(gt=0)
    item: str = Field(min_length=1, max_length=128)
    result: Optional[str] = Field(default=None, max_length=255)
    reference_range: Optional[str] = Field(default=None, max_length=128)


class LabResultUpdate(BaseModel):
    """修改检验结果。"""

    item: Optional[str] = Field(default=None, min_length=1, max_length=128)
    result: Optional[str] = Field(default=None, max_length=255)
    reference_range: Optional[str] = Field(default=None, max_length=128)


class ReportUpdate(BaseModel):
    """医生在报告草稿阶段填写结论与复核标签。"""

    doctor_label: Optional[Literal["NORMAL", "PNEUMONIA"]] = None
    conclusion: Optional[str] = Field(default=None, max_length=1000)


class ReportPublish(BaseModel):
    """报告审核发布：可覆盖医生复核标签与结论。"""

    doctor_label: Optional[Literal["NORMAL", "PNEUMONIA"]] = None
    conclusion: Optional[str] = Field(default=None, max_length=1000)
