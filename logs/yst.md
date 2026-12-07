# yst - 工作日志（成员4：杨思彤）

- **创建日期：** 2026-11-20
- **更新日期：** 2026-12-07
- **项目名称：** 智慧医院管理系统（含 AI 肺炎影像辅助诊断）
- **身份：** 成员4 / 全栈开发（前后端） / 系统架构整合 / 系统测试
- **工作地点：** `E:\2026pneumonia-xray-attention-cnn Public\`
- **今日状态：** ✅ **杨思彤负责部分全部交付** —— 完成系统架构整合（`visits` 就诊/病历、`exam_orders` 检查申请、`settings` 系统设置三个模块）+ 前端路由/菜单集成 + 挂号接诊状态机统一，`docs/系统设计说明.md` 已产出。代码**尚未推送**，待其他组员（闵娟 `studies`、伍梦圆 `reports/stats`）模块就绪后统一联调。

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
  - 杨思彤负责部分（架构整合 + `visits`/`exam_orders`/`settings` + 前端集成 + `docs/系统设计说明.md`）已全部完成，**代码尚未推送**，等全员模块齐备后统一提交。
  - `database.py` 全表 + 迁移、`auth.py` 多角色 + `require_roles` 已作为 D0 底座交付，全组可直接 import，勿自行建表。
- **给闵娟（studies）**：`exam_orders` 已就绪，`study.order_id` 关联 `exam_orders.id`，可从 `/api/exam-orders?status=ORDERED` 取待执行申请做影像登记。
- **给伍梦圆（reports/stats）**：`report.order_id` 关联 `exam_orders.id`；`/api/settings/dictionaries` 提供枚举字典可复用。

## 六、接下来（按优先级）

| 优先级 | 事项 | 目标 | 阻塞点 |
|---|---|---|---|
| **P0** | **分阶段联调** | 先联「挂号→接诊→病历→开检查→收费」（开璐瑶+杨思彤，已可进行）；再联完整主线「…→影像 AI→报告→看板」 | 完整主线需闵娟 `studies`、伍梦圆 `reports/stats` 就绪 |
| **P0** | **系统综合功能测试** | 编写并执行 `tests/` 测试用例，覆盖越权（403）、重复缴费（400）、库存不足、状态机红线 | 前端联调稳定后 |
| **P1** | **答辩展示录屏与环境准备** | 录制完整演示视频，准备稳定启动环境 | 待其他同学确认展示流程 |
| **P2** | **配合组长完成最终 PPT** | 提供前后端架构图、核心功能截图 | 等待测试完成 |

## 七、今日心得

架构整合最核心的是**“契约先行、状态机单点”**：全表结构与 `require_roles` 一旦定稿，各人就能并行写自己的模块而不互相踩脚；把接诊这类关键状态机收敛到一个函数，比各自复制一份逻辑要可靠得多。另一个体会是：**“完成”不等于“推送”**——本轮所有改动仍在本地，需等其他组员的 `studies`/`reports`/`stats` 就绪后才能端到端联调、再统一提交，避免主线半成品被误认为已跑通。期待联调阶段把「挂号 → 接诊 → 开检查 → 影像 AI → 报告 → 收费 → 看板」这条主线彻底打通。
