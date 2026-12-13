# kly - 工作日志

- **日期：** 2026-10-24
- **项目名称：** 基于注意力机制增强 CNN 的肺炎 X 光片智能辅助诊断系统
- **身份：** 组长 / 项目统筹 / 数据工程
- **工作地点：** `D:\QQ\肺炎X光片智能辅助诊断系统\`
- **今日状态：** 数据工程阶段已基本收尾，准备转入接口约定与文档整理

## 一、今日完成事项

| 序号 | 事项 | 状态 | 备注 |
|---|---|---|---|
| 1 | **项目目录搭建** | ✅ 完成 | 新建 `data/raw/`、`data/interim/`、`data/processed/`、`src/data/`、`notebooks/`、`reports/` 等目录结构 |
| 2 | **数据集查找与确认** | ✅ 完成 | 在 `data/raw/chest_xray/` 找到 Kermany 团队提供的 Chest X-Ray Images (Pneumonia) 数据集，确认结构为 `train/val/test` 且分类文件夹为 `NORMAL/`、`PNEUMONIA/` |
| 3 | **原始数据统计** | ✅ 完成 | 编写并运行 `src/data/check_raw.py`，统计官方划分分布，确认官方 `val` 仅 16 张（NORMAL 8 / PNEUMONIA 8），**不可直接使用** |
| 4 | **数据清洗与划分** | ✅ 完成 | 编写 `src/data/make_split.py`，实现完整性校验（PIL.verify/load）、MD5 精确去重、分层抽样（Stratified）按 **8:1:1** 重新划分，固定随机种子 `1234` 保证可复现 |
| 5 | **生成最终数据集** | ✅ 完成 | 将划分后的图像复制至 `data/processed/train/val/test/`，并生成 `data/splits/split_manifest.csv`、`data/splits/cleaning_log.csv` |
| 6 | **数据统计与可视化** | ✅ 完成 | 编写并运行 `src/data/data_stats.py`，生成 `reports/data_stats.md` 及 `reports/figures/` 下的 `class_dist.png`、`size_dist.png`、`aspect_dist.png`、`samples.png` |
| 7 | **数据管道验证** | ✅ 完成 | 编写并运行 `src/data/verify_loader.py`，验证 `torchvision.datasets.ImageFolder` 可正常加载，batch 形状 `(8,3,224,224)` 正确，且已计算训练集类别权重 `[1.8444, 0.6860]` |
| 8 | **合规与交接文档** | ✅ 完成 | 编写 `docs/数据合规说明.md`、`data/README.md`，并补充 `requirements.txt`、`.gitignore` |

## 二、今日关键数据结论

| 项目 | 结果 |
|---|---|
| **原始总数** | 5856 张（合并 train/val/test） |
| **损坏图像** | 0 张（全部可正常解码） |
| **重复图像（MD5去重）** | **32 张**（已剔除） |
| **最终有效样本** | **5824 张** |
| **重新划分（8:1:1）** | `train: 4659`（1263 NORMAL / 3396 PNEUMONIA） \| `val: 582`（158 NORMAL / 424 PNEUMONIA） \| `test: 583`（158 NORMAL / 425 PNEUMONIA） |
| **类别比例** | **NORMAL : PNEUMONIA ≈ 1 : 2.69**（存在类别不平衡） |
| **数据泄漏** | **通过 ✅**（各划分间 MD5 无重叠） |
| **图像尺寸** | 极不统一，范围 `384×127` ~ `2916×2713`，需统一 Resize 至 `224×224` |
| **划分可复现性** | 固定 `random_state=1234`，分层抽样，完全可复现 |

## 三、今日产出文件清单

```text
├── data/
│   ├── raw/chest_xray/        # 原始数据（只读）
│   ├── processed/             # ★ 最终训练集（train/val/test）
│   ├── splits/                # split_manifest.csv、cleaning_log.csv
│   └── README.md              # 数据说明
├── src/data/
│   ├── check_raw.py
│   ├── make_split.py
│   ├── data_stats.py
│   ├── make_samples.py
│   └── verify_loader.py
├── reports/
│   ├── data_stats.md          # ★ 数据统计报告（可直接写进总结报告）
│   └── figures/               # 可视化图表 + 样本预览（class_dist、size_dist、aspect_dist、samples）
├── docs/
│   ├── 01_选题与技术方案书.md
│   └── 数据合规说明.md         # 合规声明
├── requirements.txt
├── .gitignore
└── kly.md                     # 本工作日志
```

## 四、明天/接下来需要做的事（优先级排序）

| 优先级 | 事项 | 目标 | 备注 |
|---|---|---|---|
| **P0（最紧急）** | **数据交接** | 将 `data/processed/`、`data/README.md`、`reports/data_stats.md` 发至组群，告知算法组（闵娟、伍梦圆）可直接用 `ImageFolder` 加载数据 | 建议重点强调：**别用官方 val、注意类别不平衡 1:2.7、增强只做在训练集、评估要用 Recall/F1/AUC** |
| **P0（最紧急）** | **编写需求分析文档** | 新建 `docs/需求分析.md`，梳理用户需求、功能需求、非功能需求、界面需求以及系统定位（**仅辅助参考，不替代医生诊断**） | 对应交付物清单里的《系统文档》部分 |
| **P0（最紧急）** | **编写 REST API 接口文档** | 新建 `docs/API接口文档.md`，统一定义前后端接口（上传影像、AI推理、历史记录、用户登录等） | 按照技术方案书第4.1、4.3节来定，优先定好路径、请求体、响应体，方便杨思彤（全栈）并行开发 |
| **P1（重要）** | **整理进项目总结报告** | 将 `reports/data_stats.md` 的内容（数据来源、清洗、划分、泄漏检查、类别不平衡）整合到项目总结报告的「数据集与预处理」章节 | 节省后续汇总时间 |
| **P1（重要）** | **更新里程碑进度** | 对照第七章里程碑计划，标记「第1周」「第2周-数据预处理与划分」已完成，更新组内进度表 | 保持进度可视，便于组长统筹 |
| **P2（后续）** | **跟进联调预案** | 提前想好数据与后端的对接细节（模型输入格式、返回字段），为后续系统联调做准备 | 等算法组交出首版模型再细化即可 |

## 五、今日心得与避坑提醒

- **别被官方划分迷惑。** `chest-xray-pneumonia` 官方的 `val` 只有 16 张，根本不够做验证。**必须合并后重新划分**才有说服力。
- **去重比想象中更重要。** 今天清出了 32 张 MD5 完全相同的图像。如果漏掉这一步，测试集里极有可能混入训练集样本，导致模型效果虚高。
- **类别不平衡要提早说清。** 1:2.7 的比例下，"全预测为 PNEUMONIA"就能拿到 ~72.9% 准确率。后续训练一定要用类别权重或者调整评价思路，**不能只盯着 Accuracy**。
- **用脚本复现比手动操作强太多。** 全部流程都写进 `src/data/` 里了，换台电脑只要把数据放对位置跑三条命令就能复现一模一样的划分，特别适合课程项目也方便答辩时说明。
- **合规要先行。** 已经先写好《数据合规说明》，把数据来源、去标识化、科研用途这些都讲清楚，避免踩到方案书里提到的合规红线。

**明天首要任务：先发数据交接消息，再着手写《需求分析.md》和《API接口文档》。**

---

## 六、2026-12-13 智慧医院模块集成收口

### 本轮完成
- **收费前置（先缴费后业务）**：新增 `hospital_common.require_paid_bill()`；接诊校验挂号费、影像登记/上传校验检查费、发药校验药费，未缴统一返回 `400 PAYMENT_REQUIRED`。
- **数据可见性口径**：拍板“数据可见、业务动作严格前置”，缴费校验只挂写动作，不按 `pay_status` 隐藏列表；已写入 D0 契约 6.1。
- **处方发药主线**：新增 `src/backend/routes/prescriptions.py`（待发药列表、处方详情、按处方发药）；发药复用医生处方与原药费账单，原子扣库存，禁止重复发药；旧 `POST /api/drugs/{id}/dispense` 保留但停用，返回 `DISPENSE_REQUIRES_PRESCRIPTION`。
- **前端补齐**：新建 `StudiesView.vue`（技师登记/上传、医生查看 AI 结果与热力图）与 `PrescriptionsView.vue`（默认待发药、药费未缴禁用发药）；`DrugsView.vue` 移除手填就诊 ID 与支付状态弹窗；挂号/病历页显示缴费状态并禁用未缴费接诊。
- **菜单一致性**：`settings.py` 的 `ROLE_MATRIX` 改为与实际页面一致；「处方管理」不单列页面，避免承诺不存在页面。
- **错误提示**：`http.js` 兼容顶层 `message` 与 `detail.message`，暴露 `businessCode`。
- **演示数据**：`seed_demo.py` 与新收费规则对齐（未缴处方 `ORDERED`、已缴 `DISPENSED`，检查费账单始终生成）。

### 角色菜单误显示修复（2026-12-13）
- **根因**：登录页「医生」示例 Tag 指向 `doctor`，而 `doctor` 在契约中是 `ADMIN`（用于单人演示全院模块），所以登录后看到收费/药房/用户/科室等全部菜单是“角色正确、标签错误”。
- **修复**：
  - 登录页示例账号改为 `医生=physician`、`管理员=admin`、`技师=technician`、`收费员=cashier`、`药师=pharmacist`，并在代码注释与 D0 契约中注明 `doctor` 是 ADMIN。
  - 用户卡片角色兜底文案改为按角色显示，避免 ADMIN 账号显示“医师账号”。
  - 药师首页快捷入口补「处方发药」；技师首页补「影像检查」。
- **验证**：`physician` 登录后 `/api/bills`、`/api/drugs`、`/api/prescriptions`、`/api/users`、`/api/departments` 均 403；`/api/studies` 200 且仅本人申请；前端构建通过。

### 验证结果
- `python -m compileall -q src\backend src\data` 通过；`npm run build` 通过。
- 全链路冒烟：`PASS=44 FAIL=0 OBS=1 TOTAL=45`，覆盖未缴费接诊/登记/发药均 400 `PAYMENT_REQUIRED`、旧发药接口停用、发药复用处方不新增账单、重复发药被拒、角色隔离与菜单一致性。
- 后端 `127.0.0.1:18080` 健康检查 `ok`，阈值 `0.5101`，`data_mode=demo`。

### 待跟进
- 伍梦圆交付 `lab_results` / `reports` / `stats` 及前端页面。
- 正式 FP32 ONNX 交付件入库。
- 《项目总结报告》与答辩 PPT。

---

## 七、2026-12-13 演示账号角色修正（doctor=DOCTOR）

### 问题
- 上一轮为“单人演示全部模块”把 `doctor` 设为 `ADMIN`，导致演示者点「医生」登录后看到收费/药房/用户/科室等管理员菜单，账号名与真实角色不一致。
- 仅把登录页「医生」Tag 指向 `physician` 只是绕开问题，用户仍会疑惑“`doctor` 为什么不是医生”。

### 修正
- `auth.py`：`DEMO_ACCOUNTS` 中 `doctor` 改为 `DOCTOR`；`ensure_demo_user()` 不再只补空角色，而是按 D0 契约纠正已存在演示账号的角色（老库 `doctor=ADMIN` 启动即自动修正），并记录 warning 日志。
- `seed_demo.py`：`doctor_user` 以 `DOCTOR` 创建/更新；`physician` 保留为 `DOCTOR` 兼容别名，不再作为登录页主推医生账号。
- `LoginView.vue`：示例账号「医生」Tag 改回 `doctor`，注释明确 `admin` 才是管理员。
- 文档同步：`docs/D0_接口契约.md`、`docs/D0_实现思路与落地清单.md`、`docs/操作说明文档.md`、`docs/需求分析.md`、`README.md`。

### 数据库与验证
- 重跑 `python -m src.backend.seed_demo`，日志确认 `doctor (ADMIN → DOCTOR)`；当前真实角色：`doctor=DOCTOR`、`physician=DOCTOR`、`technician=TECHNICIAN`、`pharmacist=PHARMACIST`、`cashier=CASHIER`、`admin=ADMIN`。
- 重启后端后专项验证 `PASS=25 FAIL=0`：
  - 6 个演示账号登录角色全部与账号名一致；
  - `doctor` 可访问患者/挂号/病历/检查申请/影像检查（均 200），且仅见本人挂号（`foreign=[]`）；
  - `doctor` 访问收费/药房/处方发药/用户/科室/系统设置均为 403 `FORBIDDEN`；
  - `admin` 访问以上全部模块均 200。
- 后端健康检查 `ok`，阈值仍为 `0.5101`，`data_mode=demo`。
