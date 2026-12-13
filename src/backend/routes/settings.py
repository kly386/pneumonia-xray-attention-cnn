"""系统设置路由（只读）：角色权限矩阵与基础字典。

D0 契约：系统设置采用轻量只读方案，不新增表、不做 CRUD，
角色矩阵与枚举字典以代码常量形式返回，供前端「系统设置」页展示。
"""

from __future__ import annotations

from fastapi import APIRouter, Depends

from src.backend.auth import require_roles

router = APIRouter(
    prefix="/api/settings",
    tags=["医院管理-系统设置"],
    dependencies=[Depends(require_roles("ADMIN"))],
)

ROLE_MATRIX = [
    {
        "role": "ADMIN",
        "label": "管理员",
        "menus": [
            "工作台首页",
            "数据看板",
            "挂号管理",
            "患者管理",
            "病历管理",
            "检查申请",
            "检验检查",
            "报告中心",
            "统计看板",
            "收费管理",
            "药房管理",
            "影像检查",
            "处方发药",
            "辅助筛查",
            "历史记录",
            "全息人体",
            "模型信息",
            "系统设置",
            "用户管理",
            "科室管理",
        ],
    },
    {
        "role": "DOCTOR",
        "label": "医生",
        "menus": [
            "工作台首页",
            "数据看板",
            "挂号管理",
            "患者管理",
            "病历管理",
            "检查申请",
            "检验检查（仅本人申请）",
            "报告中心（仅本人申请）",
            "影像检查（仅本人申请）",
            "辅助筛查",
            "历史记录",
            "全息人体",
            "模型信息",
        ],
    },
    {
        "role": "TECHNICIAN",
        "label": "技师",
        "menus": [
            "工作台首页",
            "数据看板",
            "检验检查",
            "报告中心",
            "影像检查",
            "辅助筛查",
            "历史记录",
            "全息人体",
            "模型信息",
        ],
    },
    {
        "role": "PHARMACIST",
        "label": "药师",
        "menus": [
            "工作台首页",
            "数据看板",
            "药房管理",
            "处方发药",
            "辅助筛查",
            "历史记录",
            "全息人体",
            "模型信息",
        ],
    },
    {
        "role": "CASHIER",
        "label": "收费员",
        "menus": [
            "工作台首页",
            "数据看板",
            "收费管理",
            "辅助筛查",
            "历史记录",
            "全息人体",
            "模型信息",
        ],
    },
]

DICTIONARIES = {
    "roles": [
        {"value": "ADMIN", "label": "管理员"},
        {"value": "DOCTOR", "label": "医生"},
        {"value": "TECHNICIAN", "label": "技师"},
        {"value": "PHARMACIST", "label": "药师"},
        {"value": "CASHIER", "label": "收费员"},
    ],
    "department_types": [
        {"value": "OUTPATIENT", "label": "门诊"},
        {"value": "MEDTECH", "label": "医技"},
        {"value": "PHARMACY", "label": "药房"},
        {"value": "ADMIN", "label": "行政"},
    ],
    "registration_statuses": [
        {"value": "WAITING", "label": "候诊"},
        {"value": "IN_PROGRESS", "label": "接诊中"},
        {"value": "DONE", "label": "已完成"},
        {"value": "CANCELLED", "label": "已取消"},
    ],
    "exam_types": [
        {"value": "IMAGE", "label": "影像检查"},
        {"value": "LAB", "label": "检验检查"},
    ],
    "exam_order_statuses": [
        {"value": "ORDERED", "label": "已申请"},
        {"value": "EXECUTED", "label": "已执行"},
        {"value": "REPORTED", "label": "已出报告"},
    ],
    "pay_statuses": [
        {"value": "UNPAID", "label": "未缴费"},
        {"value": "PAID", "label": "已缴费"},
    ],
}


@router.get("/roles")
def get_roles() -> dict:
    """返回角色权限矩阵（只读）。"""

    return {"items": ROLE_MATRIX}


@router.get("/dictionaries")
def get_dictionaries() -> dict:
    """返回基础枚举字典（只读）。"""

    return DICTIONARIES
