"""业务模块路由包（D0 契约）。

各成员把自己的 routes/<模块>.py 放在本目录下，
由 main.py 统一 include_router 挂载。
所有业务接口必须使用 auth.py 提供的 Depends(get_current_user)
或 Depends(require_roles(*roles)) 做角色守卫。

已落地模块：
- 开璐瑶：departments / users / patients / registrations / bills / drugs
- 杨思彤：visits / exam_orders / settings
- 闵娟：studies（影像检查 + AI 辅助筛查接入）
- 开璐瑶 / 集成：prescriptions（按医生处方发药）
- 伍梦圆：lab_results / reports / stats（检验检查、报告中心、统计看板）
"""

from src.backend.routes import bills as bills
from src.backend.routes import departments as departments
from src.backend.routes import drugs as drugs
from src.backend.routes import exam_orders as exam_orders
from src.backend.routes import lab_results as lab_results
from src.backend.routes import patients as patients
from src.backend.routes import prescriptions as prescriptions
from src.backend.routes import registrations as registrations
from src.backend.routes import reports as reports
from src.backend.routes import settings as settings
from src.backend.routes import stats as stats
from src.backend.routes import studies as studies
from src.backend.routes import users as users
from src.backend.routes import visits as visits

__all__ = [
    "bills",
    "departments",
    "drugs",
    "exam_orders",
    "lab_results",
    "patients",
    "prescriptions",
    "registrations",
    "reports",
    "settings",
    "stats",
    "studies",
    "users",
    "visits",
]
