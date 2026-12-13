# 智慧医院管理系统（含 AI 肺炎影像辅助诊断）

> 在肺炎 X 光片智能辅助筛查基础上扩展的智慧医院课程示例系统：覆盖患者、挂号、接诊、检查、检验、药房、收费、报告、统计等业务流程，AI 影像筛查作为影像科检查环节的智能模块，保留 ResNet50 + ONNX 推理、JWT 鉴权、Grad-CAM 可视化与全息人体科普。

---

## 一、项目简介

本项目是《人工智能原理与实践》课程期末大作业，完成胸部 X 光片 `NORMAL / PNEUMONIA` 二分类辅助筛查，输出两类概率、判定类别、置信度与固定阈值，并提供历史记录、统计看板、模型实验信息和全息人体交互科普。

> **重要说明：** 项目名称保留“注意力机制增强 CNN”，但 E2 注意力消融实验表明 SE/CBAM 均未超过无注意力基线。因此在线模型如实采用实验最优的 `resnet50_baseline`，不虚假宣称使用了注意力增强模型。

---

## 二、医疗边界与免责声明

本系统仅用于课程示例、学习和科研参考。

- 仅提供 `NORMAL / PNEUMONIA` 二分类概率；
- 不提供真实临床诊断、治疗建议或用药决策；示例处方仅用于业务流程学习；
- 不解析 DICOM，不接入真实 PACS/HIS；
- 患者信息均为脱敏示例数据，挂号、收费、药房等流程仅用于课程示例；
- Grad-CAM 仅表示模型关注区域，不代表病灶边界；
- 系统结果不得替代执业医师结合病史、体征、实验室检查和影像学作出的综合判断。

---

## 三、当前完成度

| 模块 | 状态 | 说明 |
|---|---|---|
| 数据处理与划分 | 已完成 | 5,824 张公开胸片，8:1:1 分层划分，seed=1234 |
| ResNet50 基线 | 已完成 | Test Acc 0.9743，AUC 0.9946 |
| E1 骨干对比 | 已完成 | ResNet18/34、DenseNet121、EfficientNet-B0 |
| E2 注意力消融 | 已完成 | SE/CBAM 三轮实验，负结果完整保留 |
| E3 数据增强消融 | 已完成 | 全量增强组合最优 |
| E7 ONNX 部署与量化 | 已完成 | FP32、动态 INT8、静态 INT8 |
| FastAPI 后端 | 已完成 | JWT、预测、历史、统计、模型信息 |
| Vue3 前端 | 已完成 | 登录、工作台、历史、看板、模型信息 |
| Three.js 全息人体 | 已完成 | GLB 模型、全息材质、OrbitControls、胸部热区 |
| 结果图片导出 | 已完成 | html2canvas 2 倍分辨率 PNG 导出 |
| 医院业务数据库 | 已完成 | 12 张业务表 + 用户/历史记录字段扩展，幂等迁移 |
| 患者 / 挂号管理 | 已完成 | 脱敏患者主索引、编号自动生成、挂号状态流转与接诊 |
| 独立病历模块 | 已完成 | `/records` 电子病历书写、AI 参考、开方、完成与归档 |
| 用户 / 科室管理 | 已完成 | 五角色权限、科室 CRUD、账号启停 |
| 收费 / 药房管理 | 已完成 | 账单与缴费幂等、原子扣库存、库存预警 |
| 检验科检查 | 已完成 | 检验申请查询、结果录入/修改/删除、检验报告草稿 |
| 报告中心 | 已完成 | 影像/检验报告查询、草稿编辑、医生审核发布、AI 采纳率 |
| 统计看板 | 已完成 | 门诊量、科室工作量、收入、检查量、AI 与报告统计 |
| 示例种子数据 | 已完成 | `python -m src.backend.seed_demo` 可重复执行 |
| 接口契约 | 已完成 | `docs/D0_接口契约.md` |

---

## 四、核心功能

### 1. 医生登录与 JWT 鉴权

- 登录页浅蓝提示条展示全部常用示例账号，点击即自动填充：
  - 医生：`doctor / 123456`
  - 管理员：`admin / 123456`
  - 收费员：`cashier / 123456`
  - 药师：`pharmacist / 123456`
- 登录成功后签发 JWT；
- Token 保存在 `sessionStorage`，不使用 `localStorage`；
- 路由守卫保护业务页面；
- Token 过期或接口返回 401 时自动清理会话并跳转登录页。

### 2. AI 辅助筛查工作台

- 支持拖拽或点击上传 JPG/JPEG/PNG；
- 单文件大小限制 10 MB；
- 本地图片预览；
- CSS X 光扫描线分析动画；
- 调用 `/api/predict` 完成推理；
- NORMAL 绿色、PNEUMONIA 红色分类徽章；
- 置信度数字递增动画；
- 展示两类概率与固定阈值 `0.5101`；
- 原图与 Grad-CAM 区域对比；
- Grad-CAM 不可用时明确降级；
- 结果卡片导出 PNG；
- 结果自动写入当前医生历史记录。

### 3. 历史记录

- Element Plus 表格；
- 按 NORMAL / PNEUMONIA 筛选；
- 分页、详情弹窗、删除二次确认；
- 只展示当前登录医生数据；
- 删除当前页最后一条记录时自动回退页码。

### 4. 数据看板

- 总筛查数、肺炎数、正常数、肺炎占比；
- ECharts 阴阳性环形图；
- 最近 7 天 NORMAL / PNEUMONIA 趋势折线图；
- 缺失日期自动补零。

### 5. 模型信息看板

- 在线模型与部署格式；
- Accuracy、AUC、PNEUMONIA Recall、F1；
- 数据划分与训练协议；
- E1 骨干对比、E2 注意力负结果、E3 增强消融、E7 部署量化；
- 真实 Grad-CAM 样例。

### 6. 门诊挂号与独立病历模块

- 挂号列表操作列区分主操作与“更多”：接诊、继续接诊、查看病历、完成为主按钮；取消、编辑、删除收纳到下拉菜单；
- `接诊` 在当前页快捷抽屉中直接开始书写病历；
- `继续接诊` / `查看病历` 跳转独立模块 `/records?registrationId=<id>`；
- 病历模块左侧为个人待办列表，右侧完成患者信息核对、AI 结果参考、电子病历书写、开方、完成与归档；
- 医生只看个人数据，管理员可处理全院数据；医生不访问收费与药房管理。

### 7. Three.js 全息人体科普

- 加载 `frontend/public/models/human.glb`；
- 保留原始骨骼与肌肉贴图和法线贴图；
- 进行青色科技感着色，不破坏纹理细节；
- 环境光、主光、青色轮廓背光和蓝色补光；
- 轻微 Bloom 边缘发光；
- OrbitControls 拖拽旋转与滚轮缩放；
- 左侧 45° 左右翻转和正面重置；
- 胸部 3D 热区使用 CSS2DObject 跟随模型；
- 点击热区显示呼吸系统与肺炎科普卡片。

### 8. 检验检查、报告中心与统计看板

- **检验检查** `/lab-results`：待录入检验申请与已录入结果双页签；技师/管理员录入后自动生成检验报告草稿；检查费未缴不可录入；报告发布后禁止改删；
- **报告中心** `/reports`：影像与检验报告统一查询；医生/管理员可编辑草稿、发布报告并写入审核人/审核时间；自动统计 AI 采纳率；
- **统计看板** `/hospital-stats`：仅管理员可见，展示门诊量、科室工作量、收入构成、检查量、AI 阳性率、报告数与 7 天趋势；与老 AI 看板 `/dashboard` 相互独立。

---

## 五、页面路由

| 路由 | 页面 | 说明 |
|---|---|---|
| `/login` | 登录页 | 左侧品牌海报保持不变，右侧工具化表单、示例账号 Alert |
| `/home` | 工作台首页 | 按角色展示待办与快捷入口 |
| `/registrations` | 挂号管理 | 主操作 + 更多下拉，接诊直达病历抽屉 |
| `/records` | 病历管理 | 独立电子病历模块，支持 `?registrationId=<id>` 深链 |
| `/patients` | 患者管理 | 脱敏患者主索引 |
| `/exam-orders` | 检查申请 | 影像 / 检验申请单 |
| `/studies` | 影像检查 | ADMIN / DOCTOR / TECHNICIAN |
| `/lab-results` | 检验检查 | ADMIN / DOCTOR / TECHNICIAN |
| `/reports` | 报告中心 | ADMIN / DOCTOR / TECHNICIAN |
| `/bills` | 收费管理 | ADMIN / CASHIER |
| `/drugs` | 药房管理 | ADMIN / PHARMACIST |
| `/users` | 用户管理 | ADMIN |
| `/departments` | 科室管理 | ADMIN |
| `/workspace` | 辅助筛查工作台 | 上传、分析、结果、Grad-CAM、导出 |
| `/holo-body` | 全息人体科普 | GLB 3D 人体、胸部热区、科普卡片 |
| `/history` | 历史记录 | 分页、筛选、详情、删除 |
| `/dashboard` | 数据看板 | 阴阳性饼图与 7 天趋势 |
| `/hospital-stats` | 统计看板 | ADMIN，门诊/收入/AI/报告运营看板 |
| `/model-info` | 模型信息 | 指标与 E1/E2/E3/E7 实验结论 |
---

## 六、技术栈

### 前端

- Vue 3 Composition API
- Vite
- Vue Router
- Pinia
- Axios
- Element Plus
- ECharts
- Three.js
- html2canvas

### 后端

- FastAPI
- SQLAlchemy 2.x
- SQLite
- Pydantic 2.x
- PyJWT
- passlib + bcrypt
- ONNX Runtime
- Pillow
- torchvision

### 算法与模型

- PyTorch
- torchvision ResNet50
- ImageNet1K_V2 预训练
- ONNX FP32
- 两阶段迁移学习
- Weighted CrossEntropy
- AdamW、AMP、Cosine Annealing、Early Stopping
- Grad-CAM

---

## 七、系统架构

```text
┌─────────────────────────────────────────────────────────────┐
│                        Vue 3 前端                           │
│ Login ─ Workspace ─ HoloBody ─ History ─ Dashboard ─ Model  │
│              │                    │                         │
│              ├─ Three.js 3D 人体   ├─ ECharts                │
│              └─ Axios              └─ Element Plus           │
└──────────────────────────┬──────────────────────────────────┘
                           │ REST API / JWT
┌──────────────────────────▼──────────────────────────────────┐
│                        FastAPI 后端                         │
│ Auth Router ─ Predict ─ History ─ Stats ─ Model Info        │
│       │           │         │                               │
│       ├─ JWT      ├─ ONNX   ├─ SQLAlchemy                   │
│       └─ bcrypt   └─ PIL    └─ SQLite                       │
└──────────────────────────┬──────────────────────────────────┘
                           │
                 ┌─────────▼─────────┐
                 │ ResNet50 ONNX FP32 │
                 │ threshold = 0.5101 │
                 └───────────────────┘
```

---

## 八、项目目录

```text
2026pneumonia-xray-attention-cnn Public/
├─ README.md
├─ requirements.txt
├─ run_backend.ps1
├─ run_frontend.ps1
├─ data/
├─ docs/
├─ models/
│  ├─ checkpoints/
│  └─ onnx/
│     └─ resnet50_baseline.onnx
├─ reports/
├─ src/
│  ├─ backend/
│  │  ├─ main.py
│  │  ├─ auth.py
│  │  ├─ database.py
│  │  ├─ model_loader.py
│  │  ├─ schemas.py
│  │  └─ utils.py
│  └─ train/
└─ frontend/
   ├─ public/
   │  ├─ models/
   │  │  └─ human.glb
   │  └─ model-samples/
   └─ src/
      ├─ api/
      ├─ assets/
      ├─ components/
      ├─ constants/
      ├─ data/
      ├─ layouts/
      ├─ router/
      ├─ stores/
      └─ views/
```

---

## 九、数据集与实验口径

| 项目 | 内容 |
|---|---|
| 数据集 | Chest X-Ray Images (Pneumonia) |
| 来源 | Kermany et al., Cell, 2018 |
| 任务 | NORMAL / PNEUMONIA 二分类 |
| 清洗后规模 | 5,824 张 |
| 数据划分 | 8:1:1 分层抽样 |
| 训练 / 验证 / 测试 | 4,659 / 582 / 583 |
| 随机种子 | 1234 |
| 测试纪律 | 测试集只做最终一次性评估 |
| 类别顺序 | 0 = NORMAL，1 = PNEUMONIA |

数据为公开、去标识化数据，仅用于课程学习与科研参考。

---

## 十、最终模型指标

| 指标 | 测试集结果 |
|---|---:|
| Accuracy | **0.9743 / 97.43%** |
| AUC | **0.9946 / 99.46%** |
| PNEUMONIA Recall | **0.9812 / 98.12%** |
| NORMAL Recall | 0.9557 / 95.57% |
| Precision Macro | 0.9666 / 96.66% |
| Recall Macro | 0.9684 / 96.84% |
| F1 Macro | **0.9675 / 96.75%** |
| 部署阈值 | **0.5101** |

判定规则：

```text
p = softmax(logits)[PNEUMONIA]
if p >= 0.5101: PNEUMONIA
else: NORMAL
```
---

## 十一、关键实验结论

### E1 骨干对比

- ResNet50 Baseline：Test F1 0.9675，AUC 0.9946；
- ResNet18：Test F1 0.8705；
- ResNet34：Test F1 0.8456；
- DenseNet121：Test F1 0.8452；
- EfficientNet-B0：Test F1 0.8292；
- 结论：ResNet50 在本数据和训练协议下综合表现最优。

### E2 注意力消融

| 变体 | Test F1 | Test AUC | PNEUMONIA Recall |
|---|---:|---:|---:|
| Baseline 无注意力 | **0.9675** | **0.9946** | **0.9812** |
| SE v1 | 0.9637 | 0.9901 | 0.9694 |
| CBAM v1 | 0.9678 | 0.9919 | 0.9765 |
| CBAM v2 | 0.9574 | 0.9901 | 0.9647 |
| CBAM v3 | 0.9635 | 0.9906 | 0.9741 |

结论：

- SE/CBAM 均未超过无注意力基线的综合表现；
- 基线在 PNEUMONIA Recall 上漏诊 8 例，少于所有注意力变体；
- 负结果结合初始化塌方、恒等初始化修复、学习率震荡诊断链完整保留；
- 最终采用 `resnet50_baseline`。

### E3 数据增强消融

- 全量增强：Test F1 0.9675；
- 无增强：0.9017；
- 仅几何增强：0.8317；
- 仅颜色增强：0.9008；
- 强增强：0.8153；
- 仅翻转：0.9020；
- 结论：全量增强组合优于任一单项子集。

### E7 部署与量化

| 形态 | 体积 | CPU 时延 | Val Acc | PNEUMONIA Recall |
|---|---:|---:|---:|---:|
| PyTorch `.pt` | 94.4 MB | 56.1 ms | 0.9845 | 0.9882 |
| ONNX FP32 | 94.0 MB | 28.3 ms | 0.9845 | 0.9882 |
| ONNX 动态 INT8 | 94.0 MB | 26.8 ms | 0.9845 | 0.9882 |
| ONNX 静态 INT8 | 24.0 MB | 25.2 ms | 0.9828 | 0.9882 |

在线系统采用 ONNX FP32，静态 INT8 作为体积敏感场景备选。
---

## 十二、核心 API

| 方法 | 路径 | 说明 |
|---|---|---|
| `POST` | `/api/auth/register` | 注册用户 |
| `POST` | `/api/auth/login` | 登录并获取 JWT |
| `POST` | `/api/predict` | 上传胸片并执行 ONNX 推理 |
| `GET` | `/api/history` | 分页查询当前用户历史 |
| `DELETE` | `/api/history/{id}` | 删除当前用户历史记录 |
| `GET` | `/api/stats/dashboard` | 获取 AI 看板 KPI、分布和 7 天趋势 |
| `GET` | `/api/stats/hospital` | 医院运营统计看板（ADMIN） |
| `GET` | `/api/lab-results/summary` | 检验 KPI |
| `GET` | `/api/lab-results/pending` | 待录入检验申请分页 |
| `GET` / `POST` | `/api/lab-results` | 检验结果分页 / 录入 |
| `PUT` / `DELETE` | `/api/lab-results/{id}` | 修改 / 删除检验结果（ADMIN/TECHNICIAN） |
| `GET` | `/api/reports` | 报告分页（含影像/检验） |
| `GET` | `/api/reports/{id}` | 报告详情 |
| `PUT` | `/api/reports/{id}` | 编辑报告草稿（ADMIN/DOCTOR） |
| `POST` | `/api/reports/{id}/publish` | 发布报告（ADMIN/DOCTOR） |
| `GET` | `/api/model/info` | 获取在线模型信息 |
| `GET` | `/api/health` | 后端健康检查 |
| `GET` | `/docs` | Swagger API 文档 |

预测接口核心返回：

```json
{
  "prediction": {
    "probs": {
      "NORMAL": 0.4212,
      "PNEUMONIA": 0.5788
    },
    "label": "PNEUMONIA",
    "threshold": 0.5101,
    "confidence": 0.5788
  },
  "gradcam": {
    "status": "UNAVAILABLE",
    "original_url": "",
    "heatmap_url": "",
    "overlay_url": ""
  },
  "model_version": "resnet50_baseline",
  "inference_ms": 28
}
```

---

## 十三、数据库设计

### User

```text
id
username
hashed_password
created_at
```

### HistoryRecord

```text
id
user_id
filename
prediction
confidence
prob_pneumonia
created_at
```

- 数据库：SQLite；
- 默认文件：`data/app.db`；
- 外键开启；
- 用户删除改为禁用，历史记录与业务流水保留；
- 历史记录只允许当前用户访问和删除。
---

## 十四、本地运行

### 1. 后端环境

推荐使用项目内 Python 3.12 环境。启动脚本会自动探测：优先 `.venv`，找不到时回退到 `.backend-venv`。以下命令均在项目根目录执行：

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

初始化示例数据（幂等，可重复执行）：

```powershell
.\.venv\Scripts\python.exe -m src.backend.seed_demo
```

启动后端：

```powershell
powershell -ExecutionPolicy Bypass -File .\run_backend.ps1
```

或直接运行：

```powershell
.\.venv\Scripts\python.exe -m uvicorn src.backend.main:app --host 127.0.0.1 --port 18080 --reload
```

> 若本机只有旧的 `.backend-venv`，把上面的 `.venv\Scripts\python.exe` 换成 `.backend-venv\python.exe` 即可，两者依赖一致。
### 2. 前端

```powershell
cd frontend
npm install
npm run dev
```

或使用脚本（在项目根目录执行）：

```powershell
powershell -ExecutionPolicy Bypass -File .\run_frontend.ps1
```

### 3. 访问地址

```text
前端：http://127.0.0.1:15173
后端：http://127.0.0.1:18080
Swagger：http://127.0.0.1:18080/docs
```

### 4. 示例账号

```text
doctor      / 123456   （DOCTOR，医生主账号：个人待办、接诊、病历、开方）
physician   / 123456   （DOCTOR，兼容别名，登录页不再单独展示）
technician  / 123456   （TECHNICIAN）
pharmacist  / 123456   （PHARMACIST）
cashier     / 123456   （CASHIER）
admin       / 123456   （ADMIN，管理员视角：可查看全部模块）
```

后端首次启动时会按 D0 契约自动创建全部演示账号，角色与上表一致。
医生登录后只能看到患者、挂号和个人工作台；收费、药房、用户与科室管理由对应角色进入。
工作台首页为 `/home`，面包屑“首页”也指向该页。

### 5. 推荐示例流程（医生视角，约 3–5 分钟）

1. 打开 `/login`，点击示例账号 `doctor / 123456` 自动填充；阅读《系统使用与职责声明》满 5 秒后勾选并登录。
2. 进入 `/home`，先展示右上角“示例数据模式”角标和“角色: 医生 | 科室: 呼吸内科”，再看 4 张个人待办卡片。
3. 点击“我的候诊队列”进入挂号管理，找到状态为“候诊”的记录，点击操作列的“接诊”，右侧直接打开接诊抽屉。
4. 在抽屉中依次展示：查看患者主诉 → 开检查申请（影像科 AI 筛查）→ 写病历 → 开处方（生成待缴费账单）→ 完成就诊 → 归档病历。
5. 切到“辅助筛查”页上传一张胸片，展示概率、阈值 `0.5101` 与 Grad-CAM 关注区域；说明结果仅作辅助参考。
6. 需要展示全院模块时，退出后改用 `admin / 123456` 登录，可查看收费、药房、用户与科室管理；收费缴费和药房发药可用 `cashier`、`pharmacist` 账号展示。

---

## 十五、关键配置

| 环境变量 | 默认值 | 说明 |
|---|---|---|
| `DATABASE_URL` | `sqlite:///.../data/app.db` | SQLite 地址 |
| `JWT_SECRET_KEY` | 课程示例密钥 | 生产环境必须修改 |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `120` | JWT 有效期 |
| `CORS_ORIGINS` | `http://localhost:15173,http://127.0.0.1:15173` | 允许跨域前端 |
| `DATA_MODE` | `demo` | `demo` 允许示例账号与 `seed_demo`；`formal` 禁止写入任何示例数据 |
| `VITE_API_BASE_URL` | `/api` | 前端 Axios 基础路径 |
| `VITE_DATA_MODE` | `demo` | 后端接口返回前的角标默认值，仅影响首屏闪烁 |

### 示例 / 正式模式切换

```powershell
# 示例模式（默认）：首次启动自动创建 doctor 账号，可运行 seed_demo
$env:DATA_MODE = 'demo'
.\.venv\Scripts\python.exe -m uvicorn src.backend.main:app --host 127.0.0.1 --port 18080 --reload
.\.venv\Scripts\python.exe -m src.backend.seed_demo

# 正式模式：不创建示例账号，seed_demo 直接拒绝执行
$env:DATA_MODE = 'formal'
.\.venv\Scripts\python.exe -m uvicorn src.backend.main:app --host 127.0.0.1 --port 18080 --reload
```

后端通过 `GET /api/system/config` 返回 `data_mode / demo_mode / seed_demo_allowed`，前端据此控制“示例数据模式”角标显隐；`/api/health` 也包含同名字段。业务接口、鉴权和 AI 推理不受该开关影响。

Vite 开发代理：

```text
/api -> http://127.0.0.1:18080
```

---

## 十六、安全与隐私

- 密码使用 bcrypt 哈希，不保存明文；
- 正式环境必须使用 HTTPS；
- JWT 只保存于 `sessionStorage`；
- 前端路由守卫与后端接口鉴权双重控制；
- 上传文件进行扩展名、MIME、文件头、解码和大小校验；
- 文件使用随机名称，禁止路径穿越；
- 历史记录与影像访问必须校验归属；
- 不采集患者姓名、身份证号、住院号等身份信息；
- 上传影像仅用于本地辅助筛查，不发送到第三方云服务。

---

## 十七、已知限制

1. 系统仅支持 JPG/JPEG/PNG，不支持 DICOM、PACS、HIS。
2. 只做 NORMAL/PNEUMONIA 二分类，不做多疾病分类。
3. 在线 Grad-CAM 当前为占位状态，模型信息页展示离线真实样例。
4. 历史记录未持久化原图和热力图，仅保存分类与概率信息。
5. `human.glb` 为单一人体网格，没有独立肺和气管节点；当前胸部热区使用 3D 锚点。
6. 3D 模型约 18 MB，首次加载时间受网络和磁盘性能影响。
7. 项目为课程示例系统，不具备医疗器械注册或临床使用资质。
---

## 十八、测试与验收要点

- 登录成功、失败、Token 过期与退出登录；
- 未登录访问业务页面自动跳转登录；
- 上传合法 JPG/PNG 成功推理；
- 非图片、伪装图片、超大文件、损坏图片被拒绝；
- 预测结果包含 `probs / label / threshold / confidence`；
- 阈值边界：`0.5100` 判 NORMAL，`0.5101` 判 PNEUMONIA；
- 历史分页、筛选、详情、删除和越权访问；
- 看板总数、分类数、7 天趋势与历史记录一致；
- 3D 模型拖拽、滚轮缩放、左右 45° 翻转和重置；
- 胸部热区点击与空白关闭卡片；
- 结果卡片 PNG 导出包含免责声明；
- Chrome/Edge 最新版和 1920×1080 分辨率正常。

---

## 十九、相关文档

- [需求规格说明书](docs/需求规格说明书.md)
- [选题与技术方案书](docs/01_选题与技术方案书.md)
- [数据合规说明](docs/数据合规说明.md)
- [项目进度总览](docs/项目进度总览.md)
- [ResNet50 基线报告](reports/model_baseline.md)
- [E2 注意力消融报告](reports/model_E2_attention.md)
- [E1 骨干对比报告](reports/e1_backbone.md)
- [E3 数据增强消融报告](reports/e3_augment.md)
- [E7 ONNX 部署报告](reports/e7_onnx.md)

---

## 二十、版本与维护

- 当前日期：2026-11-16
- 项目阶段：课程期末系统开发与答辩准备
- 在线模型：`resnet50_baseline` · ONNX FP32
- 前端主视觉：深蓝医疗科技风 + 极光青 + Glassmorphism + Three.js 全息人体

> 本项目仅用于课程学习与科研参考，不用于临床诊断或商业医疗用途。