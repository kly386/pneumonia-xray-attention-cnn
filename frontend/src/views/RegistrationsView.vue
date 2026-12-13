<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import {
  CircleCheck,
  Close,
  Document,
  EditPen,
  Finished,
} from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'

import http from '@/api/http'
import ResourcePage from '@/components/hospital/ResourcePage.vue'
import { useUserStore } from '@/stores/user'

const userStore = useUserStore()
const router = useRouter()
const isAdmin = computed(() => userStore.role === 'ADMIN')

const eyebrow = 'OUTPATIENT FLOW'
const title = '挂号管理'
const description = '从候诊到接诊、书写病历、开方、完成与归档的完整状态流转。'
const apiPath = '/registrations'
const searchPlaceholder = '请输入患者姓名或注册号查询'

const statusOptions = [
  { value: 'WAITING', label: '候诊' },
  { value: 'IN_PROGRESS', label: '接诊中' },
  { value: 'DONE', label: '已完成' },
  { value: 'CANCELLED', label: '已取消' },
]

const columns = [
  { prop: 'reg_no', label: '注册号', minWidth: 160 },
  { prop: 'patient_name', label: '患者', minWidth: 120 },
  { prop: 'department_name', label: '科室', minWidth: 120 },
  { prop: 'doctor_name', label: '接诊医生', minWidth: 130 },
  { prop: 'status', label: '状态', minWidth: 110, type: 'status' },
  { prop: 'pay_status', label: '挂号费', minWidth: 95, type: 'status' },
  { prop: 'reg_time', label: '挂号时间', minWidth: 170, type: 'datetime' },
  { prop: 'bill_id', label: '账单', minWidth: 90 },
]

const patientOptions = ref([])
const doctorOptions = ref([])
const departmentOptions = ref([])
const fields = ref([])
const filters = [{ key: 'status', label: '挂号状态', options: statusOptions }]

const rowActions = [
  {
    label: '接诊',
    action: 'check-in',
    event: 'open-record',
    icon: CircleCheck,
    primary: true,
    statusField: 'status',
    onlyFor: ['WAITING'],
    disabledFn: (row) => String(row.pay_status).toUpperCase() !== 'PAID',
    disabledHint: '请先到收费处缴纳挂号费',
    successMessage: '接诊成功，已创建就诊记录',
  },
  {
    label: '继续接诊',
    action: 'continue',
    event: 'open-record',
    icon: EditPen,
    primary: true,
    statusField: 'status',
    onlyFor: ['IN_PROGRESS'],
  },
  {
    label: '查看病历',
    action: 'view-record',
    event: 'open-record',
    icon: Document,
    primary: true,
    statusField: 'status',
    onlyFor: ['DONE'],
  },
  {
    label: '完成',
    action: 'complete',
    icon: Finished,
    primary: true,
    statusField: 'status',
    onlyFor: ['IN_PROGRESS'],
    successMessage: '就诊已完成',
  },
  {
    label: '取消',
    action: 'cancel',
    icon: Close,
    statusField: 'status',
    onlyFor: ['WAITING', 'IN_PROGRESS'],
    confirm: (row) => `确认取消挂号 ${row.reg_no}？未缴费的挂号费账单将同步撤销。`,
    successMessage: '挂号已取消',
  },
]

const statusMap = {
  WAITING: { label: '候诊', class: 'is-waiting' },
  IN_PROGRESS: { label: '接诊中', class: 'is-active' },
  DONE: { label: '已完成', class: 'is-success' },
  CANCELLED: { label: '已取消', class: 'is-cancelled' },
  UNPAID: { label: '未缴费', class: 'is-unpaid' },
  PAID: { label: '已缴费', class: 'is-paid' },
}

const summaryPath = '/registrations/my-summary'
const summaryParams = computed(() => ({ all: isAdmin.value }))
const summaryCards = computed(() =>
  isAdmin.value
    ? [
        { key: 'waiting', label: '全院候诊', format: 'integer', tone: 'is-waiting' },
        { key: 'in_progress', label: '全院接诊中', format: 'integer', tone: 'is-success' },
        { key: 'pending_record', label: '待归档病历', format: 'integer', tone: 'is-waiting' },
        { key: 'done_today', label: '今日完成', format: 'integer', tone: 'is-brand' },
      ]
    : [
        { key: 'waiting', label: '我的待接诊', format: 'integer', tone: 'is-waiting' },
        { key: 'in_progress', label: '我的接诊中', format: 'integer', tone: 'is-success' },
        { key: 'pending_record', label: '待写病历 / 待开处方', format: 'integer', tone: 'is-waiting' },
        { key: 'done_today', label: '今日已完成', format: 'integer', tone: 'is-brand' },
      ],
)

function buildFields() {
  fields.value = [
    { key: 'patient_id', label: '患者', type: 'select', required: true, options: patientOptions.value },
    { key: 'doctor_id', label: '接诊医生', type: 'select', required: true, options: doctorOptions.value },
    {
      key: 'department_id',
      label: '科室',
      type: 'select',
      clearableOnEmpty: true,
      options: departmentOptions.value,
      placeholder: '留空则取医生所属科室',
    },
  ]
}

// 接诊抽屉：接诊后直接展开病历书写与开方，不把医生留在列表页。
const resourceRef = ref()
const drawerVisible = ref(false)
const currentRow = ref(null)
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
const savingRecord = ref(false)
const savingPrescription = ref(false)

const drawerTitle = computed(() => {
  if (!currentRow.value) return '患者就诊'
  return currentRow.value.status === 'WAITING' ? '接诊 · 病历书写' : '患者就诊详情'
})

function statusLabel(value) {
  return statusMap[value]?.label || value || '—'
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

async function refreshAll() {
  await resourceRef.value?.refresh()
}

function openRecordModule() {
  if (!currentRow.value) return
  drawerVisible.value = false
  router.push({ path: '/records', query: { registrationId: String(currentRow.value.id) } })
}

async function handleRowAction({ action, row }) {
  if (action.event !== 'open-record') return

  // 接诊保留在当前页的快捷抽屉；续诊与查看病历进入独立病历模块。
  if (action.action === 'check-in' && row.status === 'WAITING') {
    try {
      const { data } = await http.post(`/registrations/${row.id}/check-in`)
      ElMessage.success(data?.message || '接诊成功，已创建就诊记录')
      row.status = 'IN_PROGRESS'
      await refreshAll()
    } catch (error) {
      ElMessage.error(error.userMessage || error.message || '接诊失败')
      return
    }

    await openRecord(row)
    return
  }

  await router.push({ path: '/records', query: { registrationId: String(row.id) } })
}

async function openRecord(row) {
  currentRow.value = row
  drawerVisible.value = true

  try {
    const [detailRes, historyRes, drugRes] = await Promise.all([
      http.get(`/registrations/${row.id}`),
      http.get('/history', {
        params: { patient_id: row.patient_id, page_size: 5 },
      }),
      http.get('/registrations/prescribable-drugs'),
    ])

    Object.keys(detail).forEach((key) => delete detail[key])
    Object.assign(detail, detailRes.data || {})

    recordForm.chief_complaint = detail.chief_complaint || ''
    recordForm.present_illness = detail.present_illness || ''
    recordForm.diagnosis = detail.diagnosis || ''

    aiRecords.value = historyRes.data?.items || []
    drugOptions.value = (drugRes.data?.items || []).map((item) => ({
      value: item.id,
      label: `${item.name} · ${item.spec || '无规格'}（库存 ${item.stock}）`,
    }))
    if (!prescriptionForm.drug_id && drugOptions.value.length) {
      prescriptionForm.drug_id = drugOptions.value[0].value
    }
  } catch (error) {
    ElMessage.error(error.userMessage || error.message || '患者资料加载失败')
  }
}

async function saveRecord() {
  if (!currentRow.value || savingRecord.value) return
  savingRecord.value = true
  try {
    const { data } = await http.post(
      `/registrations/${currentRow.value.id}/record`,
      { ...recordForm },
    )
    ElMessage.success(data?.message || '病历已保存')
    await refreshAll()
  } catch (error) {
    ElMessage.error(error.userMessage || error.message || '保存病历失败')
  } finally {
    savingRecord.value = false
  }
}

async function completeVisit() {
  if (!currentRow.value) return
  try {
    const { data } = await http.post(
      `/registrations/${currentRow.value.id}/complete`,
    )
    ElMessage.success(data?.message || '就诊已完成')
    currentRow.value.status = 'DONE'
    detail.status = 'DONE'
    await refreshAll()
  } catch (error) {
    ElMessage.error(error.userMessage || error.message || '完成就诊失败')
  }
}

async function createPrescription() {
  if (!currentRow.value || savingPrescription.value) return
  if (!prescriptionForm.drug_id) {
    ElMessage.warning('请先选择药品')
    return
  }
  savingPrescription.value = true
  try {
    const { data } = await http.post(
      `/registrations/${currentRow.value.id}/prescription`,
      {
        drug_id: Number(prescriptionForm.drug_id),
        quantity: Number(prescriptionForm.quantity),
        usage: prescriptionForm.usage || null,
      },
    )
    ElMessage.success(data?.message || '处方已开具')
    prescriptionForm.usage = ''
  } catch (error) {
    ElMessage.error(error.userMessage || error.message || '开方失败')
  } finally {
    savingPrescription.value = false
  }
}

onMounted(async () => {
  buildFields()
  try {
    const [patientRes, doctorRes, departmentRes] = await Promise.all([
      http.get('/patients', { params: { page: 1, page_size: 50 } }),
      http.get('/users', { params: { page: 1, page_size: 50, role: 'DOCTOR' } }),
      http.get('/departments', { params: { page: 1, page_size: 50 } }),
    ])

    patientOptions.value = (patientRes.data.items || []).map((item) => ({
      value: item.id,
      label: `${item.patient_no} · ${item.name_masked}`,
    }))
    doctorOptions.value = (doctorRes.data.items || []).map((item) => ({
      value: item.id,
      label: item.full_name || item.username,
    }))
    departmentOptions.value = (departmentRes.data.items || []).map((item) => ({
      value: item.id,
      label: item.name,
    }))
    buildFields()
  } catch {
    // 下拉选项加载失败时保留空选项，列表仍可正常使用。
  }
})
</script>

<template>
  <div class="registration-view">
    <ResourcePage
      ref="resourceRef"
      :eyebrow="eyebrow"
      :title="title"
      :description="description"
      :api-path="apiPath"
      :columns="columns"
      :fields="fields"
      :filters="filters"
      :row-actions="rowActions"
      :status-map="statusMap"
      :summary-path="summaryPath"
      :summary-params="summaryParams"
      :summary-cards="summaryCards"
      :search-placeholder="searchPlaceholder"
      @row-action="handleRowAction"
    />

    <el-drawer
      v-model="drawerVisible"
      :title="drawerTitle"
      size="min(620px, 94vw)"
      direction="rtl"
    >
      <div v-if="detail.id" class="drawer-content">
        <section class="drawer-card glass-panel--soft">
          <div class="drawer-card__head">
            <strong>{{ detail.patient_name }}</strong>
            <span class="drawer-badge">{{ statusLabel(detail.status) }}</span>
          </div>
          <div class="drawer-grid">
            <div><small>就诊卡号</small><span>{{ detail.patient_no || '—' }}</span></div>
            <div><small>注册号</small><span>{{ detail.reg_no || '—' }}</span></div>
            <div><small>性别 / 出生日期</small><span>{{ detail.patient_gender || '—' }} / {{ detail.patient_birth_date || '—' }}</span></div>
            <div><small>联系电话</small><span>{{ detail.patient_phone || '—' }}</span></div>
            <div><small>接诊医生</small><span>{{ detail.doctor_name || '—' }}</span></div>
            <div><small>挂号时间</small><span>{{ formatTime(detail.reg_time) }}</span></div>
          </div>
        </section>

        <section class="drawer-section">
          <div class="section-heading">AI 辅助筛查结果</div>
          <el-table :data="aiRecords" size="small" stripe empty-text="暂无关联 AI 筛查记录">
            <el-table-column prop="filename" label="影像文件" min-width="150" />
            <el-table-column label="AI 判定" min-width="100">
              <template #default="{ row }">
                {{ row.prediction === 'PNEUMONIA' ? '肺炎' : '正常' }}
              </template>
            </el-table-column>
            <el-table-column label="置信度" min-width="90">
              <template #default="{ row }">{{ (row.confidence * 100).toFixed(1) }}%</template>
            </el-table-column>
            <el-table-column label="时间" min-width="120">
              <template #default="{ row }">{{ formatTime(row.created_at) }}</template>
            </el-table-column>
          </el-table>
          <p class="drawer-hint">
            结果来自“辅助筛查”模块，仅作参考，不替代医生综合判断。
          </p>
        </section>

        <section class="drawer-section">
          <div class="section-heading">电子病历书写</div>
          <el-form label-position="top" @submit.prevent>
            <el-form-item label="主诉">
              <el-input v-model="recordForm.chief_complaint" placeholder="请输入主诉" />
            </el-form-item>
            <el-form-item label="现病史">
              <el-input
                v-model="recordForm.present_illness"
                type="textarea"
                :rows="3"
                placeholder="请输入现病史"
              />
            </el-form-item>
            <el-form-item label="初步诊断">
              <el-input v-model="recordForm.diagnosis" placeholder="请输入初步诊断" />
            </el-form-item>
          </el-form>
          <div class="drawer-actions">
            <el-button :loading="savingRecord" @click="saveRecord">保存病历</el-button>
            <el-button @click="openRecordModule">在病历模块中编辑</el-button>
            <el-button
              v-if="detail.status === 'IN_PROGRESS'"
              type="primary"
              @click="completeVisit"
            >
              完成就诊
            </el-button>
            <el-tag v-if="detail.status === 'DONE'" type="success" effect="plain">就诊已完成</el-tag>
          </div>
        </section>

        <section class="drawer-section">
          <div class="section-heading">诊断开方</div>
          <div class="prescription-grid">
            <label>
              <span>药品</span>
              <el-select v-model="prescriptionForm.drug_id" placeholder="请选择药品" style="width: 100%">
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
              <el-input-number v-model="prescriptionForm.quantity" :min="1" :max="99" />
            </label>
          </div>
          <el-input
            v-model="prescriptionForm.usage"
            class="prescription-usage"
            placeholder="用法用量（选填）"
          />
          <div class="drawer-actions">
            <el-button type="primary" :loading="savingPrescription" @click="createPrescription">
              开具处方
            </el-button>
          </div>
          <p class="drawer-hint">
            处方生成待缴费账单，药房发药时原子扣库存；医生不直接扣减库存。
          </p>
        </section>
      </div>
    </el-drawer>
  </div>
</template>

<style scoped>
.drawer-content {
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.drawer-card {
  padding: 16px;
}

.drawer-card__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 12px;
}

.drawer-card__head strong {
  color: var(--text-primary);
  font-size: 18px;
}

.drawer-badge {
  padding: 3px 10px;
  color: var(--brand);
  font-size: 12px;
  background: color-mix(in srgb, var(--brand) 10%, transparent);
  border: 1px solid color-mix(in srgb, var(--brand) 24%, transparent);
  border-radius: var(--radius-pill);
}

.drawer-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px 16px;
}

.drawer-grid div {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.drawer-grid small {
  color: var(--text-tertiary);
  font-size: 11px;
}

.drawer-grid span {
  color: var(--text-primary);
  font-size: 13px;
}

.drawer-section {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.section-heading {
  color: var(--text-primary);
  font-size: 14px;
  font-weight: 700;
}

.drawer-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  align-items: center;
}

.prescription-grid {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 120px;
  gap: 12px;
}

.prescription-grid label {
  display: flex;
  flex-direction: column;
  gap: 6px;
  color: var(--text-secondary);
  font-size: 12px;
}

.prescription-usage {
  width: 100%;
}

.drawer-hint {
  margin: 0;
  color: var(--text-tertiary);
  font-size: 11px;
  line-height: 1.6;
}
</style>
