<script setup>
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'

import http from '@/api/http'
import { onPageTourRequest, startPageTour, startPageTourOnce } from '@/composables/usePageTour'
import { useTheme } from '@/composables/useTheme'

const route = useRoute()
const router = useRouter()
const { isDark } = useTheme()

const statusOptions = [
  { value: 'WAITING', label: '候诊' },
  { value: 'IN_PROGRESS', label: '接诊中' },
  { value: 'DONE', label: '已完成' },
  { value: 'CANCELLED', label: '已取消' },
]

const statusMap = {
  WAITING: { label: '候诊', type: 'warning' },
  IN_PROGRESS: { label: '接诊中', type: 'primary' },
  DONE: { label: '已完成', type: 'success' },
  CANCELLED: { label: '已取消', type: 'info' },
}

const keyword = ref('')
const statusFilter = ref('')
const items = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(10)
const loading = ref(false)
const detailLoading = ref(false)

const currentId = ref(null)
const detail = reactive({})
const recordForm = reactive({
  chief_complaint: '',
  present_illness: '',
  diagnosis: '',
})
const aiRecords = ref([])
const drugOptions = ref([])
const prescriptionForm = reactive({
  drug_id: null,
  quantity: 1,
  usage: '',
})
const examForm = reactive({
  exam_type: 'IMAGE',
  item: '',
})
const examTypeOptions = [
  { value: 'IMAGE', label: '影像检查' },
  { value: 'LAB', label: '检验检查' },
]
const savingRecord = ref(false)
const savingPrescription = ref(false)
const savingExamOrder = ref(false)

const canWrite = computed(() => ['IN_PROGRESS', 'DONE'].includes(detail.status))
const canComplete = computed(() => detail.status === 'IN_PROGRESS')

function statusInfo(value) {
  return statusMap[value] || { label: value || '—', type: 'info' }
}

function formatTime(value) {
  if (!value) return '—'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  return new Intl.DateTimeFormat('zh-CN', {
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  }).format(date)
}

function recordState(row) {
  if (row.status === 'DONE' && (row.chief_complaint || row.present_illness || row.diagnosis)) return '已完成'
  if (row.chief_complaint || row.present_illness || row.diagnosis) return '已书写'
  return '待书写'
}

function resetSearch() {
  keyword.value = ''
  statusFilter.value = ''
  page.value = 1
  loadList()
}

async function loadList() {
  loading.value = true
  try {
    const params = {
      page: page.value,
      page_size: pageSize.value,
    }
    if (keyword.value.trim()) params.keyword = keyword.value.trim()
    if (statusFilter.value) params.status = statusFilter.value

    const { data } = await http.get('/registrations', { params })
    items.value = data.items || []
    total.value = Number(data.total || 0)
  } catch (error) {
    items.value = []
    total.value = 0
    ElMessage.error(error.userMessage || error.message || '病历待办加载失败')
  } finally {
    loading.value = false
  }
}

async function loadAiRecords(patientId) {
  if (!patientId) {
    aiRecords.value = []
    return
  }
  try {
    const { data } = await http.get('/history', {
      params: { patient_id: patientId, page_size: 5 },
    })
    aiRecords.value = data.items || []
  } catch {
    aiRecords.value = []
  }
}

async function loadDetail(id) {
  if (!id) return
  detailLoading.value = true
  try {
    const [detailRes, drugRes] = await Promise.all([
      http.get(`/registrations/${id}`),
      http.get('/registrations/prescribable-drugs').catch(() => ({ data: { items: [] } })),
    ])

    Object.keys(detail).forEach((key) => delete detail[key])
    Object.assign(detail, detailRes.data || {})

    recordForm.chief_complaint = detail.chief_complaint || ''
    recordForm.present_illness = detail.present_illness || ''
    recordForm.diagnosis = detail.diagnosis || ''

    drugOptions.value = (drugRes.data?.items || []).map((item) => ({
      value: item.id,
      label: `${item.name} · ${item.spec || '无规格'}（库存 ${item.stock}）`,
    }))
    if (!drugOptions.value.some((item) => item.value === prescriptionForm.drug_id)) {
      prescriptionForm.drug_id = drugOptions.value[0]?.value ?? null
    }

    await loadAiRecords(detail.patient_id)
  } catch (error) {
    ElMessage.error(error.userMessage || error.message || '病历详情加载失败')
  } finally {
    detailLoading.value = false
  }
}

async function selectRow(row) {
  if (!row?.id) return
  currentId.value = row.id
  if (String(route.query.registrationId || '') !== String(row.id)) {
    await router.replace({ path: '/records', query: { registrationId: String(row.id) } })
  }
  await loadDetail(row.id)
}

async function checkIn() {
  if (!currentId.value) return
  try {
    const { data } = await http.post(`/registrations/${currentId.value}/check-in`)
    ElMessage.success(data?.message || '接诊成功')
    await Promise.all([loadDetail(currentId.value), loadList()])
  } catch (error) {
    ElMessage.error(error.userMessage || error.message || '接诊失败')
  }
}

async function saveRecord() {
  if (!currentId.value || !canWrite.value || savingRecord.value) return
  savingRecord.value = true
  try {
    const { data } = await http.post(`/registrations/${currentId.value}/record`, { ...recordForm })
    ElMessage.success(data?.message || '病历已保存')
    if (data?.registration) Object.assign(detail, data.registration)
    await loadList()
  } catch (error) {
    ElMessage.error(error.userMessage || error.message || '保存病历失败')
  } finally {
    savingRecord.value = false
  }
}

async function completeVisit() {
  if (!currentId.value) return
  try {
    const { data } = await http.post(`/registrations/${currentId.value}/complete`)
    ElMessage.success(data?.message || '就诊已完成')
    if (data?.registration) Object.assign(detail, data.registration)
    else detail.status = 'DONE'
    await loadList()
  } catch (error) {
    ElMessage.error(error.userMessage || error.message || '完成就诊失败')
  }
}

async function createPrescription() {
  if (!currentId.value || !canWrite.value || savingPrescription.value) return
  if (!prescriptionForm.drug_id) {
    ElMessage.warning('请先选择药品')
    return
  }

  savingPrescription.value = true
  try {
    const { data } = await http.post(`/registrations/${currentId.value}/prescription`, {
      drug_id: Number(prescriptionForm.drug_id),
      quantity: Number(prescriptionForm.quantity),
      usage: prescriptionForm.usage || null,
    })
    ElMessage.success(data?.message || '处方已开具')
    prescriptionForm.usage = ''
  } catch (error) {
    ElMessage.error(error.userMessage || error.message || '开方失败')
  } finally {
    savingPrescription.value = false
  }
}

async function createExamOrder() {
  if (!currentId.value || !canWrite.value || savingExamOrder.value) return
  if (!detail.visit_id) {
    ElMessage.warning('请先接诊生成就诊记录，再开具检查申请')
    return
  }
  if (!examForm.item.trim()) {
    ElMessage.warning('请填写检查项目')
    return
  }

  savingExamOrder.value = true
  try {
    const { data } = await http.post('/exam-orders', {
      visit_id: Number(detail.visit_id),
      exam_type: examForm.exam_type,
      item: examForm.item.trim(),
    })
    ElMessage.success(data?.message || '检查申请已开具')
    examForm.item = ''
  } catch (error) {
    ElMessage.error(error.userMessage || error.message || '开具检查申请失败')
  } finally {
    savingExamOrder.value = false
  }
}

watch(
  () => route.query.registrationId,
  async (value) => {
    const id = Number(value)
    if (!id || id === currentId.value) return
    currentId.value = id
    await loadDetail(id)
  },
)

const RECORDS_TOUR_STEPS = [
  {
    element: '#tour-records-toolbar',
    popover: {
      title: '检索病历待办',
      description: '按患者姓名、注册号或挂号状态筛选待办记录。',
    },
  },
  {
    element: '#tour-records-list',
    popover: {
      title: '病历待办列表',
      description: '点击任意一条挂号记录，右侧会加载患者信息与病历详情。',
    },
  },
  {
    element: '#tour-records-editor',
    popover: {
      title: '病历工作区',
      description: '在这里接诊、保存病历、完成就诊，并查看 AI 筛查参考。',
    },
  },
  {
    element: '#tour-records-ai',
    popover: {
      title: 'AI 筛查参考',
      description: '展示该患者最近的 AI 筛查结果，仅供医生综合判断时参考。',
    },
  },
  {
    element: '#tour-records-exam',
    popover: {
      title: '开具检查申请',
      description: '选择影像或检验项目，提交后会自动生成检查费账单。',
    },
  },
  {
    element: '#tour-records-prescription',
    popover: {
      title: '诊断开方',
      description: '填写药品与用法后开具处方，药房将在药费缴清后发药。',
    },
  },
]

let removeTourListener = null

onMounted(async () => {
  await loadList()
  const id = Number(route.query.registrationId)
  if (id) {
    currentId.value = id
    await loadDetail(id)
  }

  startPageTourOnce({
    storageKey: 'hasSeenTour_records',
    isDark: isDark.value,
    delay: 900,
    steps: RECORDS_TOUR_STEPS,
  })
  removeTourListener = onPageTourRequest(() => {
    startPageTour({
      storageKey: 'hasSeenTour_records',
      isDark: isDark.value,
      steps: RECORDS_TOUR_STEPS,
    })
  }, '/records')
})

onBeforeUnmount(() => {
  removeTourListener?.()
})
</script>

<template>
  <div class="records-page page-shell">
    <section id="tour-records-toolbar" class="records-toolbar glass-panel">
      <el-input
        v-model="keyword"
        class="records-search"
        placeholder="请输入患者姓名或注册号查询"
        clearable
        @keyup.enter="loadList"
      />
      <el-select
        v-model="statusFilter"
        class="records-filter"
        placeholder="全部状态"
        clearable
      >
        <el-option
          v-for="option in statusOptions"
          :key="option.value"
          :label="option.label"
          :value="option.value"
        />
      </el-select>
      <el-button type="primary" @click="loadList">查询</el-button>
      <el-button @click="resetSearch">重置</el-button>
    </section>

    <div class="records-layout">
      <section id="tour-records-list" class="records-list glass-panel">
        <header class="panel-heading">
          <div>
            <strong>病历待办</strong>
            <small>医生仅查看本人名下挂号</small>
          </div>
          <span>共 {{ total }} 条</span>
        </header>

        <el-table
          v-loading="loading"
          :data="items"
          class="records-table"
          highlight-current-row
          stripe
          empty-text="暂无待办病历"
          @row-click="selectRow"
        >
          <el-table-column prop="reg_no" label="注册号" min-width="140" />
          <el-table-column prop="patient_name" label="患者" min-width="110" />
          <el-table-column prop="department_name" label="科室" min-width="110" />
          <el-table-column label="状态" width="100">
            <template #default="{ row }">
              <el-tag :type="statusInfo(row.status).type" effect="plain" size="small">
                {{ statusInfo(row.status).label }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="病历" width="100">
            <template #default="{ row }">
              <span class="record-state">{{ recordState(row) }}</span>
            </template>
          </el-table-column>
          <el-table-column label="挂号时间" min-width="130">
            <template #default="{ row }">{{ formatTime(row.reg_time) }}</template>
          </el-table-column>
        </el-table>

        <div class="records-pagination">
          <el-pagination
            v-model:current-page="page"
            v-model:page-size="pageSize"
            :page-sizes="[5, 10, 20, 50]"
            :total="total"
            layout="total, sizes, prev, pager, next"
            background
            @current-change="loadList"
            @size-change="loadList"
          />
        </div>
      </section>

      <section id="tour-records-editor" v-loading="detailLoading" class="records-editor glass-panel">
        <template v-if="detail.id">
          <header class="editor-heading">
            <div>
              <small>当前病历</small>
              <h2>{{ detail.patient_name || '患者' }}</h2>
              <p>{{ detail.reg_no || '—' }} · {{ detail.department_name || '未分配科室' }}</p>
            </div>
            <el-tag :type="statusInfo(detail.status).type" effect="dark">
              {{ statusInfo(detail.status).label }}
            </el-tag>
          </header>

          <div class="editor-actions">
            <el-button
              v-if="detail.status === 'WAITING'"
              type="primary"
              :disabled="String(detail.pay_status).toUpperCase() !== 'PAID'"
              @click="checkIn"
            >
              接诊并开始书写
            </el-button>
            <el-tag
              v-if="detail.status === 'WAITING' && String(detail.pay_status).toUpperCase() !== 'PAID'"
              type="warning"
              effect="plain"
            >
              请先到收费处缴纳挂号费
            </el-tag>
            <el-button v-if="canWrite" type="primary" :loading="savingRecord" @click="saveRecord">
              保存病历
            </el-button>
            <el-button v-if="canComplete" @click="completeVisit">完成就诊</el-button>
            <el-tag v-if="detail.status === 'DONE'" type="success" effect="plain">就诊已完成</el-tag>
          </div>

          <div class="patient-grid">
            <div><small>就诊卡号</small><span>{{ detail.patient_no || '—' }}</span></div>
            <div><small>接诊医生</small><span>{{ detail.doctor_name || '—' }}</span></div>
            <div>
              <small>性别 / 出生日期</small>
              <span>{{ detail.patient_gender || '—' }} / {{ detail.patient_birth_date || '—' }}</span>
            </div>
            <div><small>联系电话</small><span>{{ detail.patient_phone || '—' }}</span></div>
            <div><small>挂号时间</small><span>{{ formatTime(detail.reg_time) }}</span></div>
            <div><small>就诊记录</small><span>{{ detail.visit_id ? `#${detail.visit_id}` : '尚未接诊' }}</span></div>
          </div>

          <section id="tour-records-ai" class="editor-section">
            <div class="section-heading">AI 辅助筛查参考</div>
            <el-table :data="aiRecords" size="small" stripe empty-text="暂无关联 AI 筛查记录">
              <el-table-column prop="filename" label="影像文件" min-width="140" />
              <el-table-column label="AI 判定" width="100">
                <template #default="{ row }">
                  {{ row.prediction === 'PNEUMONIA' ? '肺炎' : '正常' }}
                </template>
              </el-table-column>
              <el-table-column label="置信度" width="90">
                <template #default="{ row }">
                  {{ (Number(row.confidence || 0) * 100).toFixed(1) }}%
                </template>
              </el-table-column>
              <el-table-column label="时间" min-width="115">
                <template #default="{ row }">{{ formatTime(row.created_at) }}</template>
              </el-table-column>
            </el-table>
            <p class="editor-hint">
              结果仅作辅助参考，不替代医生结合病史、体征与影像作出的综合判断。
            </p>
          </section>

          <section class="editor-section">
            <div class="section-heading">电子病历书写</div>
            <el-form label-position="top" class="record-form">
              <el-form-item label="主诉">
                <el-input
                  v-model="recordForm.chief_complaint"
                  :disabled="!canWrite"
                  placeholder="请输入主诉"
                />
              </el-form-item>
              <el-form-item label="现病史">
                <el-input
                  v-model="recordForm.present_illness"
                  :disabled="!canWrite"
                  type="textarea"
                  :rows="4"
                  placeholder="请输入现病史"
                />
              </el-form-item>
              <el-form-item label="初步诊断">
                <el-input
                  v-model="recordForm.diagnosis"
                  :disabled="!canWrite"
                  placeholder="请输入初步诊断"
                />
              </el-form-item>
            </el-form>
          </section>

          <section id="tour-records-exam" class="editor-section">
            <div class="section-heading">开检查申请</div>
            <div class="prescription-grid">
              <label>
                <span>检查类型</span>
                <el-select
                  v-model="examForm.exam_type"
                  :disabled="!canWrite"
                  style="width: 100%"
                >
                  <el-option
                    v-for="option in examTypeOptions"
                    :key="option.value"
                    :label="option.label"
                    :value="option.value"
                  />
                </el-select>
              </label>
            </div>
            <el-input
              v-model="examForm.item"
              :disabled="!canWrite"
              class="prescription-usage"
              placeholder="检查项目，如 胸部 X 光片（AI 辅助筛查）"
            />
            <div class="prescription-actions">
              <el-button
                type="primary"
                :disabled="!canWrite"
                :loading="savingExamOrder"
                @click="createExamOrder"
              >
                开具检查申请
              </el-button>
            </div>
            <p class="editor-hint">
              检查申请生成待缴费账单，技师在影像 / 检验模块登记执行；检查费由收费员在收费管理统一收取。
            </p>
          </section>

          <section id="tour-records-prescription" class="editor-section">
            <div class="section-heading">诊断开方</div>
            <div class="prescription-grid">
              <label>
                <span>药品</span>
                <el-select
                  v-model="prescriptionForm.drug_id"
                  :disabled="!canWrite"
                  placeholder="请选择药品"
                  style="width: 100%"
                >
                  <el-option
                    v-for="drug in drugOptions"
                    :key="drug.value"
                    :label="drug.label"
                    :value="drug.value"
                  />
                </el-select>
              </label>
              <label>
                <span>数量</span>
                <el-input-number
                  v-model="prescriptionForm.quantity"
                  :disabled="!canWrite"
                  :min="1"
                  :max="99"
                />
              </label>
            </div>
            <el-input
              v-model="prescriptionForm.usage"
              :disabled="!canWrite"
              class="prescription-usage"
              placeholder="用法用量（选填）"
            />
            <div class="prescription-actions">
              <el-button
                type="primary"
                :disabled="!canWrite"
                :loading="savingPrescription"
                @click="createPrescription"
              >
                开具处方
              </el-button>
            </div>
            <p class="editor-hint">
              处方生成待缴费账单，药房发药时扣减库存；医生不直接操作库存。
            </p>
          </section>
        </template>

        <el-empty v-else description="请从左侧选择一条挂号记录，开始书写病历" />
      </section>
    </div>
  </div>
</template>

<style scoped>
.records-page {
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.records-toolbar {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  padding: 14px 16px;
}

.records-search {
  width: 280px;
}

.records-filter {
  width: 160px;
}

.records-layout {
  display: grid;
  grid-template-columns: minmax(380px, 0.95fr) minmax(0, 1.05fr);
  gap: 18px;
  align-items: start;
}

.records-list,
.records-editor {
  padding: 18px;
}

.panel-heading {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  margin-bottom: 14px;
}

.panel-heading div {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.panel-heading strong {
  color: var(--text-primary);
  font-size: 15px;
}

.panel-heading small,
.panel-heading > span {
  color: var(--text-tertiary);
  font-size: 11px;
}

.records-table {
  border-radius: var(--radius-md);
  overflow: hidden;
}

.records-table :deep(.el-table__row) {
  cursor: pointer;
}

.record-state {
  color: var(--text-secondary);
  font-size: 12px;
}

.records-pagination {
  display: flex;
  justify-content: flex-end;
  margin-top: 14px;
}

.editor-heading {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}

.editor-heading small {
  color: var(--text-tertiary);
  font-size: 11px;
  letter-spacing: 0.08em;
}

.editor-heading h2 {
  margin: 4px 0;
  color: var(--text-primary);
  font-size: 20px;
}

.editor-heading p {
  margin: 0;
  color: var(--text-secondary);
  font-size: 12px;
}

.editor-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  align-items: center;
  padding: 14px 0;
  margin-top: 14px;
  border-top: 1px solid var(--border-color);
  border-bottom: 1px solid var(--border-color);
}

.patient-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px 16px;
  padding: 16px 0;
}

.patient-grid div {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.patient-grid small,
.prescription-grid label span {
  color: var(--text-tertiary);
  font-size: 11px;
}

.patient-grid span {
  color: var(--text-primary);
  font-size: 13px;
}

.editor-section {
  padding-top: 18px;
  margin-top: 4px;
  border-top: 1px solid var(--border-color);
}

.section-heading {
  margin-bottom: 12px;
  color: var(--text-primary);
  font-size: 14px;
  font-weight: 700;
}

.editor-hint {
  margin: 8px 0 0;
  color: var(--text-tertiary);
  font-size: 11px;
  line-height: 1.6;
}

.record-form :deep(.el-form-item) {
  margin-bottom: 12px;
}

.prescription-grid {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 130px;
  gap: 12px;
}

.prescription-grid label {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.prescription-usage {
  width: 100%;
  margin-top: 12px;
}

.prescription-actions {
  display: flex;
  justify-content: flex-end;
  margin-top: 12px;
}

@media (max-width: 1100px) {
  .records-layout {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 560px) {
  .records-search,
  .records-filter {
    width: 100%;
  }

  .patient-grid,
  .prescription-grid {
    grid-template-columns: 1fr;
  }
}
</style>
