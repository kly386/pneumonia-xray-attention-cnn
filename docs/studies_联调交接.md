# 影像科检查（studies）联调交接说明

> 维护人：闵娟 ｜ 更新：2026-12-12（杨思彤补充缴费策略决策、前端影像检查页与接口测试） ｜ 适用分支：`feat/studies-minjuan`
> 关联：`docs/D0_接口契约.md`、`src/backend/routes/studies.py`、`docs/需求分析.md`

本文档给 **杨思彤（检查申请/架构）** 与 **伍梦圆（报告/统计）** 对接用，记录已联调验证的字段、状态机与待确认事项。

---

## 一、检查申请 → 影像检查顺接（杨思彤）

### 1.1 已验证链路（真实 API，2026-12-10）

```
POST /api/exam-orders                 （杨思彤，医生开 IMAGE/ORDERED + 生成 UNPAID 检查费账单）
  → POST /api/studies/from-order/{id} （闵娟，登记 Study/PENDING）
  → POST /api/studies/{id}/upload     （闵娟，上传→AI→写回）
  → Study=DONE, ExamOrder=EXECUTED, Report=DRAFT, HistoryRecord(study_id)
```

验证结果：创建 `201` → 登记 `201` → 上传 `200`，写回全部正确。

### 1.2 接口输入/输出契约

| 接口 | 角色 | 关键约束 |
|---|---|---|
| `POST /api/studies/from-order/{order_id}` | ADMIN/TECHNICIAN | `exam_type=IMAGE` 且 `status=ORDERED`；一申请仅一条检查；返回 `201` |
| `POST /api/studies/{study_id}/upload` | ADMIN/TECHNICIAN | `Study` 未 `DONE`；仅 IMAGE；成功后 `Study→DONE`、`ExamOrder→EXECUTED` |

错误码：`EXAM_TYPE_INVALID` / `EXAM_ORDER_STATUS_INVALID` / `STUDY_ALREADY_REGISTERED` / `STUDY_ALREADY_DONE` / `MODEL_UNAVAILABLE` / `PAYMENT_REQUIRED`（未缴检查费时）。

### 1.3 ✅ 已拍板：先缴费后检查（2026-12-13，全组统一）

- **决策**：收费是业务动作的硬前置条件。`POST /api/studies/from-order/{id}` 与
  `POST /api/studies/{id}/upload` 在登记/上传前统一校验检查费已缴，未缴费返回
  `400 PAYMENT_REQUIRED`；不再提供“默认不强制”的开关。
- **单一校验**：复用 `hospital_common.require_paid_bill`，避免路由内重复判断 `pay_status`。
- **文案**：开单提示为“请患者缴费后到相应科室检查”，前端同步提示先缴费。
- **对闵娟**：`studies.py` 无需自行判断缴费状态，统一走 `require_paid_bill`。
- **对伍梦圆**：`/api/system/config` 不再返回 `study_require_payment`；报告/统计按收费前置后的数据口径取数。

### 1.4 前端影像检查页与测试（2026-12-12，杨思彤）

- 页面：`frontend/src/views/StudiesView.vue`，路由 `/studies`，菜单“门诊业务 → 影像检查”。
- 角色：`ADMIN` / `TECHNICIAN` 可登记、上传；`DOCTOR` 只读且仅看到自己申请对应的检查；`CASHIER` 无权限。
- 页面能力：待登记/待上传申请、检查记录筛选分页、登记、胸片上传、AI 结果与 Grad-CAM、报告草稿状态、缴费策略提示。
- 测试：`tests/test_api_integration.py`，用临时 SQLite 启动真实 uvicorn，覆盖收费前置（未缴拦截 → 缴费后放行）、登记上传、重复操作与 RBAC。
- 运行：`& ".venv\Scripts\python.exe" -m unittest discover -s tests -v`（11 项通过；含 LAB/非 ORDERED 拒绝、404、非法文件、越权开单、筛选）。
- 手工验收：真实前端已走通“开单 → 登记 → 上传 → AI 结果 → 报告草稿”，医生只读、收费员重定向 `/home`；检查详情 `ai` 现返回 `threshold`，避免重开结果弹窗阈值显示为空。

---

## 二、报告中心 / 统计看板（伍梦圆）

上传成功后，`studies` 已保证以下字段可直接被 `/api/reports`、`/api/stats/hospital` 读取：

### 2.1 `Report`（order 维度，状态 `DRAFT`）

| 字段 | 上传后取值 | 说明 |
|---|---|---|
| `order_id` | 检查申请 id | 1:1 关联 |
| `report_no` | `RPT{YYYYMMDD}{NNNN}` | 自动生成 |
| `status` | `DRAFT` | 待医生复核发布 |
| `ai_label` | `NORMAL` / `PNEUMONIA` | AI 标签 |
| `conclusion` | 含概率/阈值/免责说明 | 可直接展示草稿 |
| `report_doctor_id` | 申请医生 id | 报告归属 |
| `reviewed_at` | `NULL` | 发布时由报告中心写入 |

### 2.2 `HistoryRecord`（AI 结果，按 `study_id` 关联）

| 字段 | 上传后取值 | 统计用途 |
|---|---|---|
| `study_id` | 检查 id | AI 使用量、阳性率按检查聚合 |
| `patient_id` | 患者 id | 按患者/科室聚合 |
| `user_id` | **申请医生 id** | 医生维度 AI 使用统计 |
| `prediction` | `NORMAL` / `PNEUMONIA` | 阳性率 = PNEUMONIA 占比 |
| `prob_pneumonia` | `[0,1]` | 概率分布 |
| `confidence` | `[0,1]` | 置信度 |
| `original_url` / `heatmap_url` | 影像地址 | 报告内嵌图 |

### 2.3 统计示例 SQL（可直接用于 `/api/stats/hospital`）

```sql
-- AI 使用量与阳性率（影像科）
SELECT COUNT(*) AS ai_total,
       SUM(CASE WHEN prediction='PNEUMONIA' THEN 1 ELSE 0 END) AS ai_positive
FROM history_records
WHERE study_id IS NOT NULL;

-- AI 采纳率（报告已发布且 doctor_label=ai_label）
SELECT SUM(CASE WHEN r.doctor_label = r.ai_label THEN 1 ELSE 0 END) * 1.0
       / COUNT(*) AS ai_adoption
FROM reports r
WHERE r.status='PUBLISHED' AND r.ai_label IS NOT NULL;
```

> 注：当前仓库尚未出现 `routes/reports.py`、`routes/stats.py`，以上为字段级联调约定；伍梦圆落地后可直接按此读取。

---

## 三、ONNX 口径回归

| 项 | 结果 |
|---|---|
| 对比对象 | `models/checkpoints/resnet50_baseline.pt`（PT） vs `models/onnx/resnet50_baseline.onnx` |
| 同一张真实胸片 | `prob_pneumonia` delta = **1.81e-8**；`label` 一致（NORMAL） |
| 结论 | ONNX 与 PT 完全同口径，链路可信 |

**注意：** 当前 `models/onnx/resnet50_baseline.onnx` 是闵娟 2026-12-08 为本地自测从冻结 `.pt` 临时导出的（`models/onnx/` 被 gitignore，不入库），**不是伍梦圆正式交付件**。
伍梦圆交付正式 FP32 ONNX 后，直接替换该文件并重跑上传即可，无需改代码。

---

## 四、交接联系人

| 事项 | 对接人 |
|---|---|
| 检查申请状态/缴费口径、前端影像科页面 | 杨思彤 |
| 报告读取、统计口径、AI 采纳率 | 伍梦圆 |
| `studies` 接口/写回逻辑 | 闵娟 |
