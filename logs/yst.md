# yst - 工作日志（成员4：杨思彤）

- **创建日期：** 2026-11-20
- **更新日期：** 2026-12-13
- **项目名称：** 智慧医院管理系统（含 AI 肺炎影像辅助诊断）
- **身份：** 成员4 / 全栈开发（前后端） / 系统架构整合 / 系统测试
- **工作地点：** `E:\2026pneumonia-xray-attention-cnn Public\`
- **最新状态（2026-12-13）：** 架构底座（`database.py` 全表+迁移、`auth.py` RBAC）、`visits`/`exam_orders`/`settings` 三模块、前端路由/菜单集成与 `docs/系统设计说明.md` 已完成并合入 `main`（`3b7b78c`、`4e6e36c`）。12-13 已完成伍梦圆 `lab_results`/`reports`/`stats` 三模块接入，补首页三角色快捷入口与三页面 `driver.js` 引导，新增 `LabReportStatsTests` 3 项；全量 22 项测试通过，前端 `build`、目标 ESLint、后端 `compileall` 均通过。`docs/系统设计说明.md` 与 `期末文档/02_系统设计说明书.docx` 已同步接入状态、22 项测试与环境结论；当前代码侧功能性任务已完成，剩余演示录屏、答辩 PPT 与最终材料归档，未提交。

---

## 一、总体进度与核心贡献

作为全栈与架构整合负责人，前期完成了从底层 ONNX 模型推理接入、SQLite 数据库持久化，到前端 Vue3 页面构建、ECharts 可视化、Three.js 3D 交互的全流程开发。本轮（智慧医院管理系统改造）承担**系统架构整合 + 角色权限 + 门诊医生工作站（就诊/病历）+ 检查申请 + 前端集成**，并统一维护 `database.py` 全表结构与路由契约。

## 二、今日完成事项（智慧医院管理系统改造 · 2026-12-07）

| 序号 | 模块 | 事项 | 状态 | 备注 |
|---|---|---|---|---|
| 1 | **后端** | **`routes/visits.py` 就诊/病历模块** | ✅ 完成 | `/api/visits`：列表/详情/接诊(`from-registration`)/写病历(`PUT /record`)/完成就诊；核心函数 `create_visit_from_registration` 供挂号 check-in 复用，就诊状态机单点实现。 |
| 2 | **后端** | **`routes/exam_orders.py` 检查申请模块** | ✅ 完成 | `/api/exam-orders`：开具影像/检验申请 + 自动生成 `EXAM` 检查费账单；状态机 ORDERED→EXECUTED→REPORTED，未执行未缴费才可改/删。 |
| 3 | **后端** | **`routes/settings.py` 系统设置（只读）** | ✅ 完成 | `/api/settings/roles`（角色权限矩阵）+ `/api/settings/dictionaries`（基础枚举字典），不新增表、不做 CRUD。 |
| 4 | **后端** | **路由整合与挂载** | ✅ 完成 | `routes/__init__.py` 集中导出；`main.py` 挂载 3 个新 router；CORS 已含 PUT/PATCH/DELETE。 |
| 5 | **后端** | **挂号接诊重构** | ✅ 完成 | `registrations.py` 的 `check-in` 改为调用 `visits.create_visit_from_registration`，消除两处接诊逻辑重复。 |
| 6 | **后端** | **`schemas.py` 补充模型** | ✅ 完成 | 新增 `ExamOrderCreate` / `ExamOrderUpdate` 请求模型。 |
| 7 | **前端** | **`ExamOrdersView.vue` 检查申请页** | ✅ 完成 | 基于 `ResourcePage.vue`，支持列表/筛选/开具（选就诊记录+类型+项目）/改/删。 |
| 8 | **前端** | **`settings/SettingsView.vue` 系统设置页** | ✅ 完成 | 只读展示角色矩阵、基础字典与免责声明。 |
| 9 | **前端** | **病历详情页补「开检查申请」** | ✅ 完成 | `MedicalRecordsView.vue` 新增开检查区块，接诊后即可开检查、开处方，核心闭环打通。 |
| 10 | **前端** | **路由与菜单集成** | ✅ 完成 | `router/index.js` 新增 `exam-orders`/`settings` 路由（含 `meta.roles`）；`AppLayout.vue` 按角色过滤菜单、按业务分组。 |
| 11 | **文档** | **`docs/系统设计说明.md`** | ✅ 完成 | 架构、模块划分、全表结构、角色权限与接口设计。 |

**验证**：后端全模块 import 通过，11 个新路径注册到 openapi；`create_visit_from_registration` 接诊→重复接诊被拒、开检查+账单逻辑实测通过；前端 `npm run build` 成功。

## 三、近期完成事项（AI 诊断系统 · 前期）

| 序号 | 模块 | 事项 | 状态 | 备注 |
|---|---|---|---|---|
| 1 | **后端** | **FastAPI 框架搭建与 ONNX 接入** | ✅ 完成 | 编写 `main.py`、`model_loader.py`，解析 `resnet50_baseline.onnx`（FP32），实现图像预处理与推理，严格遵循 JSON 返回约定。 |
| 2 | **后端** | **JWT 鉴权与数据库持久化** | ✅ 完成 | 使用 SQLAlchemy + SQLite 建表（`User` / `HistoryRecord`），实现登录签发 Token 及历史记录持久化落盘。 |
| 3 | **后端** | **多模态晚期融合（Late Fusion）** | ✅ 完成 | 在推理接口中加入年龄、体温、咳嗽天数等临床特征，利用规则引擎实现概率加权，输出联合预测风险 `final_prob`。 |
| 4 | **前端** | **Vue3 + Vite 框架初始化** | ✅ 完成 | 配置 Element Plus、Pinia、Vue Router、Axios 拦截器（自动携带 Token，401 拦截跳转登录）。 |
| 5 | **前端** | **辅助筛查工作台开发** | ✅ 完成 | 实现多图上传（最多 3 张）、多图同步扫描线动画、Grad-CAM 透明度叠加滑块、阈值动态调节滑块、窗宽窗位基础调节（CSS Filter）。 |
| 6 | **前端** | **历史记录与数据看板** | ✅ 完成 | 历史记录支持分页、筛选、详情弹窗（含热力图展示）与“AI判错了”反馈闭环；看板实现 ECharts 阴阳性比例、近 7 天趋势、人群特征分析（年龄段/性别）及系统性能实时监控模拟。 |
| 7 | **前端** | **全息人体 3D 交互模块** | ✅ 完成 | 引入 `Three.js` / `model-viewer` 加载 `.glb` 模型，实现拖拽旋转、缩放、视角控制、解剖分层切换及热点点击科普（气管/肺部/胸廓）。 |
| 8 | **前端** | **UI/UX 全局适配与优化** | ✅ 完成 | 修复明暗主题切换时的图表文字对比度问题；实现新手引导（`driver.js`）；修复 PDF/图片导出时的资源加载跨域与异步问题。 |
| 9 | **测试** | **接口测试与异常处理** | ✅ 完成 | 使用 Swagger 与 Postman 测试了鉴权、预测、历史查询接口；前端针对非图片格式、超大文件、Token 过期等边界情况进行了拦截与提示。 |

## 四、踩坑与避坑记录（给全组）

1. **环境依赖与编码坑**：在 Windows 下用 pip 安装依赖时，`requirements.txt` 如果包含中文注释会报 `UnicodeDecodeError (GBK)`。**解决方案**：将 `requirements.txt` 改为纯英文注释，并使用清华源进行安装。
2. **Git 合并踩坑**：从 main 分支拉取更新并 merge 到个人分支时，终端自动弹出了 Vim 编辑器要求输入 commit message。小白极易卡死。**解决方案**：按 `Esc` 键，输入 `:wq` 回车保存退出，或直接使用 `git merge main -m "merge main"` 命令跳过编辑器。
3. **ONNX 模型路径报错**：后端启动时出现 `ModuleNotFoundError` 或找不到模型文件。**解决方案**：必须在项目根目录下运行 `uvicorn src.backend.main:app`，且模型文件必须严格放在 `models/onnx/` 目录下。
4. **前端 3D 模型显示问题**：3D 人体模型在白色主题下完全看不清，材质油腻。**解决方案**：弃用纯透明发光材质，改为通过 Three.js 添加 `EdgesGeometry` 线框，并使用 CSS 滤镜根据主题动态调整模型亮度与色相。
5. **PDF 导出失败**：导出 PNG/PDF 时报“资源未加载”。**解决方案**：`html2canvas` 截图前必须确保所有图片加载完成（使用 `Promise.all` 等待 `img.complete`），并添加 `useCORS: true` 及 `allowTaint: true`。
6. **SQLite 外键 ADD COLUMN 坑**：老库 `users` 表无法用 `ALTER TABLE ... ADD COLUMN ... REFERENCES departments(id)` 补外键。**解决方案**：模型层照常声明外键，迁移层只 `ADD COLUMN department_id INTEGER`（无约束）；新建库由 `create_all` 建出完整外键，老库退化为逻辑关联。
7. **就诊状态机重复**：挂号 check-in 与就诊模块各写一份接诊逻辑易出 bug。**解决方案**：抽 `create_visit_from_registration` 为唯一入口，挂号 check-in 与 `/api/visits/from-registration/{id}` 共用。

## 五、交接与协作说明

- **给 kly（组长/统筹）**：
  - 杨思彤负责部分（架构整合 + `visits`/`exam_orders`/`settings` + 前端集成 + `docs/系统设计说明.md`）已全部完成并合入 `main`（`3b7b78c`、`4e6e36c`）；`studies` 已由闵娟合入（`833415c`、`9fcee15`）。
  - `database.py` 全表 + 迁移、`auth.py` 多角色 + `require_roles` 已作为 D0 底座交付，全组可直接 import，勿自行建表。
- **给闵娟（studies）**：`exam_orders` 已就绪，`study.order_id` 关联 `exam_orders.id`，可从 `/api/exam-orders?status=ORDERED` 取待执行申请做影像登记。
- **给伍梦圆（reports/stats）**：`report.order_id` 关联 `exam_orders.id`；`/api/settings/dictionaries` 提供枚举字典可复用。

## 六、接下来（按优先级）

| 优先级 | 事项 | 目标 | 阻塞点 |
|---|---|---|---|
| **P0** | **分阶段联调** | ✅ 已完成（2026-12-13）：完整主线「挂号→接诊→病历→开检查→缴费→影像 AI→报告→收费→统计看板」已打通 | 无 |
| **P0** | **系统综合功能测试** | ✅ 已完成：22 项自动化测试覆盖越权（403）、重复缴费（400）、库存不足、状态机红线与检验/报告/统计末端联调 | 无 |
| **P1** | **答辩展示录屏与环境准备** | ⏳ 待准备：录制完整演示视频，复核稳定启动环境 | 待确认最终展示流程 |
| **P2** | **配合组长完成最终 PPT** | ⏳ 待准备：提供前后端架构图、核心功能截图与测试口径 | 待截图与材料定稿 |

## 七、今日心得

架构整合最核心的是**“契约先行、状态机单点”**：全表结构与 `require_roles` 一旦定稿，各人就能并行写自己的模块而不互相踩脚；把接诊这类关键状态机收敛到一个函数，比各自复制一份逻辑要可靠得多。另一个体会是：**“完成”不等于“推送”**——本轮所有改动仍在本地，需等其他组员的 `studies`/`reports`/`stats` 就绪后才能端到端联调、再统一提交，避免主线半成品被误认为已跑通。期待联调阶段把「挂号 → 接诊 → 开检查 → 影像 AI → 报告 → 收费 → 看板」这条主线彻底打通。

---

## 八、2026-12-12 今日完成：影像检查缴费策略拍板（回复闵娟）

### 8.1 结论

- **决策**：默认**不强制**“先缴费后检查”，保持 D0 演示主线
  “开检查 → 影像科 AI 筛查 → 出报告 → 收费”顺畅；检查费账单仍在开单时自动生成。
- **可切换**：需要严格前置收费时，设置环境变量 `STUDY_REQUIRE_PAYMENT=true` 重启后端即可，
  未缴费登记/上传会返回 `400 EXAM_UNPAID`。
- **对闵娟**：`studies.py` 业务逻辑无需改动，默认演示按非强制模式即可。
- **对伍梦圆**：`/api/system/config` 已返回 `study_require_payment`，前端可按需展示提示。

### 8.2 代码改动

| 文件 | 改动 |
|---|---|
| `src/backend/config.py` | 新增 `STUDY_REQUIRE_PAYMENT`（默认 `false`）；`/api/system/config` 增加 `study_require_payment` |
| `src/backend/routes/studies.py` | 新增统一校验 `_ensure_payment_allowed`，在登记 `from-order` 与上传 `upload` 两处调用；开启强制后未缴费返回 `EXAM_UNPAID` |
| `src/backend/routes/exam_orders.py` | 开单提示随策略同步：默认“可到相应科室登记检查；检查费用请在收费处缴纳”，强制模式仍提示“缴费后检查” |

### 8.3 文档同步

- `docs/studies_联调交接.md` 1.3：由“待确认”改为“已拍板”，写明对闵娟/伍梦圆的结论。
- `docs/D0_接口契约.md` 第六节状态机：新增影像检查缴费策略第 6 条。
- `docs/系统设计说明.md` 第七节统一约定：补充 `STUDY_REQUIRE_PAYMENT` 策略。
- `docs/项目进度总览.md`：更新杨思彤 P0 状态、决策记录与修订记录。

### 8.4 验证与当前状态

- 后端 import 通过，仍为 27 条路由；默认模式未缴费可正常登记/上传。
- `STUDY_REQUIRE_PAYMENT=true` 时未缴费被拦截为 `400 EXAM_UNPAID`（已本地验证）。
- **当时阻塞（已于 2026-12-13 解除）**：伍梦圆的 `lab_results` / `reports` / `stats` 当时尚未入库，完整主线
  “AI → 报告 → 收费 → 统计看板”等待交付后联调；三模块已于 12-13 接入并通过 22 项测试，见第十四节。
- **后续（已完成）**：接入伍梦圆三模块 → 补 `tests/` 用例 → 验证演示环境一致性 → 同步设计文档与期末 docx。

---

## 九、2026-12-12 今日完成：影像检查前端页 + 接口集成测试

### 9.1 前端 `影像检查` 页

| 文件 | 改动 |
|---|---|
| `frontend/src/views/StudiesView.vue` | 新增：待登记/待上传申请、检查记录分页筛选、登记、胸片上传、AI 结果与 Grad-CAM 弹窗、缴费策略提示、医生只读控制 |
| `frontend/src/router/index.js` | 新增 `/studies`，`meta.roles = ADMIN / DOCTOR / TECHNICIAN` |
| `frontend/src/layouts/AppLayout.vue` | “门诊业务”新增“影像检查”菜单项（`Camera` 图标） |

页面按 `/api/system/config.study_require_payment` 显示“默认无需先缴费 / 强制缴费模式”提示；医生可查看本人申请对应检查，技师/管理员可登记与上传。

### 9.2 接口集成测试

| 文件 | 改动 |
|---|---|
| `tests/test_api_integration.py` | 新增 stdlib `unittest` + `requests` 集成测试；临时 SQLite + 临时端口启动真实 uvicorn，自动解析 SVG 验证码登录 |

覆盖：默认缴费策略、开检查→登记→上传→AI 写回、重复登记/重复上传、医生只读/上传 403 与可见范围、收费员 403、技师待执行申请、强制缴费模式 `EXAM_UNPAID`、缴费后登记上传；补充 LAB 申请拒绝、非 ORDERED 申请拒绝、404、非法文件类型/内容/空文件、技师越权开单、检查状态与关键词筛选。

验证命令与结果：

```powershell
cd frontend
npm run build          # 成功
npx eslint src/views/StudiesView.vue src/layouts/AppLayout.vue src/router/index.js --cache  # 通过

cd ..
& ".backend-venv\python.exe" -m unittest discover -s tests -v
# Ran 12 tests in 17.762s — OK
```

> `npm run lint` 仍会报 3 个既有未使用变量（`ResourcePage.vue`、`LoginView.vue`、`SettingsView.vue`），不属于本次改动，未越权修改。

### 9.3 手工验收（真实前端 + 真实后端，2026-12-12）

- 使用临时 SQLite 播种演示数据后，通过真实前端 `http://127.0.0.1:15173` + 后端 `http://127.0.0.1:18080` 验收。
- 角色：
  - `technician` / `admin`：`/studies` 正常打开，菜单、缴费提示、待登记申请、5 条检查记录、KPI 均正常。
  - `physician`：显示“医生账号为只读”，无登记/上传操作。
  - `cashier`：直接访问 `/studies` 被路由守卫重定向到 `/home`。
- 真实操作链路：医生开单 `E202612120011` → 技师点击“登记检查” → 上传 `IM-0001-0001.jpeg` → AI 结果弹窗显示 `正常 / 99.46% / 肺炎概率 0.54% / 阈值 0.5101`、原图与 Grad-CAM、报告草稿。
- 写回验证：`ExamOrder=EXECUTED`、`Study=DONE`、`Report=DRAFT`，刷新后记录进入“已完成”列表。
- 验收中发现并修复：检查详情接口原先不返回模型阈值，重新打开结果弹窗显示“判定阈值 —”；已在 `_to_study_dict` 的 `ai` 中补 `threshold`，前端优先读取该字段。
- 验收后当前 `data/app.db` 为演示数据（6 条检查记录，其中 1 条为本次 UI 验收生成，已改为正常项目名）；如需完全复位可删除 `data/app.db` 后重跑 `seed_demo`。

---

## 十、2026-12-13 收费前置口径统一（对齐 12-13 全组拍板）

- 12-12 的“影像检查默认不强制缴费（`STUDY_REQUIRE_PAYMENT`）”已被 12-13 “先缴费后业务”覆盖。
- 代码：移除 `routes/studies.py` 的 `_ensure_payment_allowed` 与 `config.STUDY_REQUIRE_PAYMENT` / `get_system_config.study_require_payment`；保留 `require_paid_bill` 单一校验（未缴返回 `400 PAYMENT_REQUIRED`）；`routes/exam_orders.py` 恢复“缴费后检查”文案；保留 `_to_study_dict` 的阈值修复。
- 测试：`tests/test_api_integration.py` 转为收费前置口径（未缴拦截 → 缴费后登记/上传），并支持 `.venv` / `.backend-venv` 自动探测。
- 环境：`requirements.txt` 注释英文化并补 `requests`；`run_backend.ps1/.bat` 优先 `.venv`、兼容 `.backend-venv`。
- 文档：`studies_联调交接.md`、`系统设计说明.md`、`项目进度总览.md` 同步为收费前置口径。

---

## 十一、2026-12-13 系统测试补全：红线用例 + 全链路回归

> 隔离说明：本轮只新增测试文件与更新本日志，**未修改任何组员业务代码**；所有用例使用临时 SQLite + 临时端口，**不读写 `data/app.db`**，不影响演示数据与他人联调。

### 11.1 新增 `tests/test_hospital_flows.py`

| 类 | 用例 | 覆盖红线 |
|---|---|---|
| `RedLineTests` | `test_check_in_requires_payment_then_blocks_repeat` | 未缴挂号费接诊 `400 PAYMENT_REQUIRED`；缴费后接诊成功；重复接诊 `REGISTRATION_STATUS_INVALID` |
| `RedLineTests` | `test_bill_cannot_repeat_pay_or_change_after_paid` | 重复缴费、已缴账单改金额/删除均 `400 BILL_ALREADY_PAID` |
| `RedLineTests` | `test_legacy_drug_dispense_is_disabled` | 旧直接发药接口固定 `400 DISPENSE_REQUIRES_PRESCRIPTION` |
| `RedLineTests` | `test_prescription_rejects_insufficient_stock_on_order` | 开处方时库存不足 `400 INSUFFICIENT_STOCK` |
| `RedLineTests` | `test_dispense_guards_stock_then_blocks_duplicate` | 发药时库存不足 `INSUFFICIENT_STOCK`（原子扣减）；重复发药 `PRESCRIPTION_ALREADY_DISPENSED` |
| `RedLineTests` | `test_registration_delete_and_record_state_guards` | 未接诊写病历 `VISIT_NOT_FOUND`；已生成就诊的挂号删除 `REGISTRATION_HAS_VISIT` |
| `RedLineTests` | `test_rbac_matrix_blocks_wrong_roles` | 收费/药师/技师/医生/管理员跨角色访问统一 `403 FORBIDDEN` |
| `FullChainTests` | `test_full_outpatient_chain` | 挂号→缴费→接诊→病历→检查→缴费→登记→AI 上传（DRAFT 报告）→处方→缴费→发药→完成 |

### 11.2 验证结果

```powershell
cd "E:\2026pneumonia-xray-attention-cnn Public"
& ".venv\Scripts\python.exe" -m unittest discover -s tests -v
# Ran 19 tests in 32.873s — OK
# （studies 11 项 + 医院业务红线/全链路 8 项）
```

### 11.3 收尾

- `tests/test_api_integration.py`：studies 专项 11 项仍全绿。
- `tests/test_hospital_flows.py`：新增 8 项全绿。
- 伍梦圆 `lab_results`/`reports`/`stats` 已于 2026-12-13 接入；「检验→报告→收费→看板」末段用例已补入同一文件，见第十四节。

---

## 十二、2026-12-13 测试环境与演示环境一致性确认

> 方式：只读核对。未启动种子写入、未修改 `data/app.db`、未改任何业务代码。

### 12.1 一致项（✅）

| 项 | 结果 |
|---|---|
| Python | 系统 / `.venv` 均为 3.12.3；`.backend-venv` 已不存在，脚本与 README 的 `.venv` 优先探测仍正确 |
| Python 依赖 | `pip check` 无冲突；fastapi / uvicorn / sqlalchemy / onnxruntime / torch / PyJWT / passlib / bcrypt / requests 均已安装 |
| 演示账号 | `admin/doctor/physician/technician/pharmacist/cashier` 全部可登录，角色与 D0 契约一致（doctor=DOCTOR、admin=ADMIN…） |
| 数据库 | `data/app.db` 表结构与 ORM 元数据**零漂移**；users / departments / bills 等数据完整 |
| ONNX | `models/onnx/*.onnx` 三件套均可加载，输入 `images (B,3,224,224)`、输出 `logits (B,2)`，与 `model_loader` 契约一致；FP32 体积与 E7 报告一致 |
| 后端运行态 | 18080 `/api/health`、`/api/model/info`、`/docs` 均 200；`threshold=0.5101`、`data_mode=demo` |
| 前端 | Node 20.20.2 满足 engines；dev 端口 15173、代理 `/api → 127.0.0.1:18080` 与 README 一致；无 `.env` 覆盖，默认 `/api` |
| 构建产物 | `frontend/dist`（12-13 13:37）晚于最新源码（13:33），index 引用的资源全部存在 |
| 忽略规则 | `data/*.db`、`models/onnx/`、`frontend/dist`、`.venv/` 均正确 gitignore；`tests/` 可入库 |

### 12.2 遗留项（需伍梦圆 / 联调确认）

1. **Grad-CAM 真图权重缺失**：`models/checkpoints/resnet50_baseline.pt` 不存在（全仓无 `.pt`）。上传时 Grad-CAM 会自动回退到 ONNX occlusion 近似热力图，功能可用但非真梯度 CAM。需伍梦圆补交 `.pt`，或确认以 ONNX 回退作为演示口径。
2. **正式 FP32 ONNX 出处**：本地 `resnet50_baseline.onnx` 可加载且体积与 E7 一致，但文档仍标注为临时导出件，缺少可核对的 hash / 交付说明；待正式件替换后重跑一次上传即可。
3. **演示库非纯种子态**：`data/app.db` 额外存在本地账号 `yst`（DOCTOR），非 `seed_demo` 产物。如需纯净演示可重建库；不影响功能与权限。
4. `.backend-venv` 目录已移除；`.bat`/`.ps1` 与 README 的回退探测逻辑保留，不影响启动。

### 12.3 结论

测试环境与演示环境在**代码、依赖、账号、表结构、模型 I/O、前端构建与端口**上已一致；仅剩 Grad-CAM 权重与正式 ONNX 两件交付物待伍梦圆确认。`docs/项目进度总览.md` 对应待办已置 ✅。

---

## 十三、2026-12-13 文档补全（系统设计说明）

> 原则：只追加缺失内容，不改写原有正文与图表。

### 13.1 `docs/系统设计说明.md`

- 补 §6.4–§6.13：患者、挂号、收费、药房、处方发药、影像检查、检验 / 报告 / 统计接口与主要错误码（后续第十四节已更新为实际接口并补 22 项测试）。
- 补 §八 系统测试与验收：19 项自动化测试、7 项业务红线、1 条全链路与环境一致性结论（后续第十四节已更新为 22 项）。
- 在模块表下追加 `studies.py` 已接入的说明；原“待接入”标记已在第十四节随三模块接入一并清理。

### 13.2 `期末文档/02_系统设计说明书.md`

- 模块清单补 5 行（影像检查、处方发药、检验、报告、统计）。
- 4.2 协作关系补 3 条，5.3 状态机补检查 / 处方 2 条。
- 6.5 业务接口补 4 行并追加旧发药接口停用说明；6.6 错误码补 19 行。
- 9.1 追加 `.pt` 缺失与 Grad-CAM 回退说明。
- 附录 B 补 `/studies`、`/prescriptions` 两行；新增附录 D（表 D-1 测试汇总、表 D-2 红线覆盖、D.3 环境结论）。

### 13.3 `期末文档/02_系统设计说明书.docx`

- 以追加方式同步上述内容：表 4-1、6-5、6-6、B-1、C.2 增行，新增附录 D 与表 D-1 / D-2。
- 补全前后：段落 354 → 369，表格 37 → 39，内嵌图片 6 张不变；原有正文、图表与样式未改写。
- docx 曾因 Word 占用无法写入，关闭后覆盖成功，SHA256 与生成件一致。

---

## 十四、2026-12-13 检验 / 报告 / 统计末端联调与页面入口

> 本轮只补测试、前端入口/引导与日志，不改后端业务逻辑，未提交。

### 14.1 新增自动化用例

| 用例 | 覆盖 |
|---|---|
| `LabReportStatsTests.test_lab_result_report_publish_and_guards` | 检验单未缴费写入拦截、医生只读、技师录入、待录入列表移除、重复录入拦截、报告草稿生成、发布后订单推进为 `REPORTED`、发布后禁止改/删检验结果与重复发布 |
| `LabReportStatsTests.test_report_center_roles_and_publish_requires_conclusion` | 技师可查看报告但不可编辑/发布；医生清空结论后发布返回 `REPORT_CONCLUSION_REQUIRED`；补结论和医生标签后可正常发布 |
| `LabReportStatsTests.test_hospital_stats_admin_only_and_shape` | 医生/技师/收费员访问统计看板统一 `403 FORBIDDEN`；管理员返回门诊、工作量、收入、检查、AI、报告与 7 日趋势结构；检验结果、报告发布数、科室工作量与已缴检查费均有数据 |

### 14.2 前端入口与页面引导

- `frontend/src/views/HomeView.vue`：医生、管理员、技师三种角色补充「检验检查」「报告中心」，管理员补充「统计看板」快捷入口。
- `frontend/src/views/LabResultsView.vue`：新增 `hasSeenTour_lab_results` 首次引导与手动引导监听。
- `frontend/src/views/ReportsView.vue`：新增 `hasSeenTour_reports` 首次引导与手动引导监听。
- `frontend/src/views/HospitalStatsView.vue`：新增 `hasSeenTour_hospital_stats` 首次引导与手动引导监听，并保留图表 resize/dispose 清理。

### 14.3 验证结果

```powershell
& ".venv\Scripts\python.exe" -m unittest discover -s tests -v
# Ran 22 tests in 30.902s — OK

cd frontend
npm run build
# 2521 modules transformed，构建成功
npx eslint src/views/HomeView.vue src/views/LabResultsView.vue src/views/ReportsView.vue src/views/HospitalStatsView.vue --cache
# 通过
```

### 14.4 文档同步

- `docs/系统设计说明.md`：模块表移除 `studies` / 检验 / 报告 / 统计的“待接入”标记，补实际前端页面；§6.10–§6.12 写明 `/api/lab-results`、`/api/reports`、`/api/stats/hospital` 接口与角色边界；错误码补 `EXAM_TYPE_INVALID`、`LAB_RESULT_ALREADY_EXISTS`、`REPORT_ALREADY_PUBLISHED`、`REPORT_CONCLUSION_REQUIRED`；测试章节同步 22 项。
- `期末文档/02_系统设计说明书.md`：模块清单、协作关系、6.5 接口表、6.6 错误码、附录 D 与 D.3 环境结论同步为已接入状态和 22 项测试。
- `期末文档/02_系统设计说明书.docx`：按上述 Markdown 同步表 4-1、表 6-5、表 6-6、表 D-1、表 D-2 及 D.3 文案，保持原有表格样式、字号与版式。

### 14.5 后续非代码事项

- 演示录屏、答辩 PPT 截图与最终材料汇总仍由 kly / 全员按答辩安排推进。
- Grad-CAM 权重 `.pt` 缺失与正式 ONNX 交付说明仍按第十三节结论保留。
