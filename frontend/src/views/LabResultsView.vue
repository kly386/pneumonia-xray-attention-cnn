<script setup>
import { computed, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import {
  EditPen,
  Plus,
  Refresh,
  Search,
} from '@element-plus/icons-vue'
import { ElMessage, ElMessageBox } from 'element-plus'

import http from '@/api/http'
import { onPageTourRequest, startPageTour, startPageTourOnce } from '@/composables/usePageTour'
import { useTheme } from '@/composables/useTheme'
import { useUserStore } from '@/stores/user'

const userStore = useUserStore()
const { isDark } = useTheme()
const canWrite = computed(() =>
  ['ADMIN', 'TECHNICIAN'].includes(userStore.role),
)

const roleLabels = {
  ADMIN: '管理员',
  DOCTOR: '医生',
  TECHNICIAN: '技师',
  PHARMACIST: '药师',
  CASHIER: '收费员',
}
const roleLabel = computed(() => roleLabels[userStore.role] || userStore.role)

const activeTab = ref('pending')
const pendingLoading = ref(false)
const resultLoading = ref(false)
const summaryLoading = ref(false)
const saving = ref(false)

const summary = reactive({ total_results: 0, pending_orders: 0 })

const pendingKeyword = ref('')
const pendingPage = ref(1)
const pendingPageSize = ref(10)
const pendingTotal = ref(0)
const pendingItems = ref([])

const resultKeyword = ref('')
const resultStatus = ref('')
const resultPage = ref(1)
const resultPageSize = ref(10)
const resultTotal = ref(0)
const resultItems = ref([])

const createVisible = ref(false)
const createForm = reactive({
  order_id: null,
  order_label: '',
  item: '',
  result: '',
  reference_range: '',
})

const editVisible = ref(false)
const editTarget = ref(null)
const editForm = reactive({
  item: '',
  result: '',
  reference_range: '',
})

const resultStatusOptions = [
  { value: '', label: '全部状态' },
  { value: 'DONE', label: '已录入' },
]

function formatDate(value) {
  if (!value) return '—'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  return new Intl.DateTimeFormat('zh-CN', {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  }).format(date)
}

function errorText(error, fallback) {
  return error.userMessage || error.message || fallback
}

async function loadSummary() {
  summaryLoading.value = true
  try {
    const { data } = await http.get('/lab-results/summary')
    Object.assign(summary, data || {})
  } catch {
    // KPI 失败不阻断表格。
  } finally {
    summaryLoading.value = false
  }
}

async function loadPending() {
  pendingLoading.value = true
  try {
    const { data } = await http.get('/lab-results/pending', {
      params: {
        page: pendingPage.value,
        page_size: pendingPageSize.value,
        ...(pendingKeyword.value.trim()
          ? { keyword: pendingKeyword.value.trim() }
          : {}),
      },
    })
    pendingItems.value = data.items || []
    pendingTotal.value = Number(data.total || 0)
  } catch (error) {
    pendingItems.value = []
    pendingTotal.value = 0
    ElMessage.error(errorText(error, '待录入申请加载失败'))
  } finally {
    pendingLoading.value = false
  }
}

async function loadResults() {
  resultLoading.value = true
  try {
    const { data } = await http.get('/lab-results', {
      params: {
        page: resultPage.value,
        page_size: resultPageSize.value,
        ...(resultKeyword.value.trim()
          ? { keyword: resultKeyword.value.trim() }
          : {}),
        ...(resultStatus.value ? { status: resultStatus.value } : {}),
      },
    })
    resultItems.value = data.items || []
    resultTotal.value = Number(data.total || 0)
  } catch (error) {
    resultItems.value = []
    resultTotal.value = 0
    ElMessage.error(errorText(error, '检验结果加载失败'))
  } finally {
    resultLoading.value = false
  }
}

function refreshAll() {
  loadSummary()
  loadPending()
  loadResults()
}

function searchPending() {
  pendingPage.value = 1
  loadPending()
}

function searchResults() {
  resultPage.value = 1
  loadResults()
}

function openCreate(row) {
  createForm.order_id = row.id
  createForm.order_label = `${row.order_no || '—'} · ${row.patient_name || '患者'}`
  createForm.item = row.item || ''
  createForm.result = ''
  createForm.reference_range = ''
  createVisible.value = true
}

async function submitCreate() {
  if (!createForm.item.trim()) {
    ElMessage.warning('请填写检验项目')
    return
  }
  saving.value = true
  try {
    await http.post('/lab-results', {
      order_id: createForm.order_id,
      item: createForm.item.trim(),
      result: createForm.result.trim() || null,
      reference_range: createForm.reference_range.trim() || null,
    })
    ElMessage.success('检验结果已录入，报告草稿已生成')
    createVisible.value = false
    activeTab.value = 'results'
    await refreshAll()
  } catch (error) {
    ElMessage.error(errorText(error, '录入失败'))
  } finally {
    saving.value = false
  }
}

function openEdit(row) {
  editTarget.value = row
  editForm.item = row.item || ''
  editForm.result = row.result || ''
  editForm.reference_range = row.reference_range || ''
  editVisible.value = true
}

async function submitEdit() {
  if (!editTarget.value) return
  saving.value = true
  try {
    await http.put(`/lab-results/${editTarget.value.id}`, {
      item: editForm.item.trim(),
      result: editForm.result.trim() || null,
      reference_range: editForm.reference_range.trim() || null,
    })
    ElMessage.success('检验结果已更新')
    editVisible.value = false
    await refreshAll()
  } catch (error) {
    ElMessage.error(errorText(error, '更新失败'))
  } finally {
    saving.value = false
  }
}

async function removeRow(row) {
  try {
    await ElMessageBox.confirm(
      `确认删除 ${row.order_no || row.id} 的检验结果？`,
      '删除确认',
      {
        type: 'warning',
        confirmButtonText: '确认删除',
        cancelButtonText: '取消',
      },
    )
  } catch {
    return
  }

  try {
    await http.delete(`/lab-results/${row.id}`)
    ElMessage.success('检验结果已删除')
    await refreshAll()
  } catch (error) {
    ElMessage.error(errorText(error, '删除失败'))
  }
}

function canModify(row) {
  return canWrite.value && row.report_status !== 'PUBLISHED'
}

const LAB_TOUR_STEPS = [
  {
    element: '#tour-lab-hero',
    popover: {
      title: '检验检查',
      description: '医生开单并完成缴费后，技师在这里录入检验结果。',
    },
  },
  {
    element: '#tour-lab-kpis',
    popover: {
      title: '检验待办',
      description: '快速查看待录入申请、已录入结果和当前账号权限。',
    },
  },
  {
    element: '#tour-lab-tabs',
    popover: {
      title: '待录入 / 已录入',
      description: '两个页签分别处理检验结果录入与历史结果查询。',
    },
  },
  {
    element: '#tour-lab-pending',
    popover: {
      title: '录入检验结果',
      description: '缴费后点击录入结果，系统会自动生成检验报告草稿。',
    },
  },
]

let removeTourListener = null

onMounted(() => {
  refreshAll()
  startPageTourOnce({
    storageKey: 'hasSeenTour_lab_results',
    isDark: isDark.value,
    delay: 700,
    steps: LAB_TOUR_STEPS,
  })
  removeTourListener = onPageTourRequest(() => {
    startPageTour({
      storageKey: 'hasSeenTour_lab_results',
      isDark: isDark.value,
      steps: LAB_TOUR_STEPS,
    })
  }, '/lab-results')
})

onBeforeUnmount(() => {
  removeTourListener?.()
})
</script>

<template>
  <main class="lab-page page-shell">
    <header id="tour-lab-hero" class="lab-heading">
      <div>
        <p class="page-eyebrow">LABORATORY</p>
        <h1 class="page-title">检验检查</h1>
        <p class="page-description">
          查看医生开具的检验申请，缴费后由技师录入检验结果，系统自动生成检验报告草稿。
        </p>
      </div>
      <el-button :icon="Refresh" :loading="summaryLoading" @click="refreshAll">
        刷新
      </el-button>
    </header>

    <section id="tour-lab-kpis" class="lab-kpis">
      <article class="kpi-card glass-panel">
        <span class="kpi-card__label">待录入申请</span>
        <strong class="kpi-card__value is-warning">{{ summary.pending_orders }}</strong>
        <small class="kpi-card__hint">缴费后即可录入结果</small>
      </article>
      <article class="kpi-card glass-panel">
        <span class="kpi-card__label">已录入结果</span>
        <strong class="kpi-card__value is-success">{{ summary.total_results }}</strong>
        <small class="kpi-card__hint">{{ canWrite ? '可修改未发布报告的结果' : '当前账号仅可查看' }}</small>
      </article>
      <article class="kpi-card glass-panel">
        <span class="kpi-card__label">当前账号</span>
        <strong class="kpi-card__value">{{ roleLabel }}</strong>
        <small class="kpi-card__hint">{{ canWrite ? '可录入 / 修改检验结果' : '只读查看本人申请' }}</small>
      </article>
    </section>

    <el-tabs id="tour-lab-tabs" v-model="activeTab" class="lab-tabs" @tab-change="refreshAll">
      <el-tab-pane label="待录入申请" name="pending">
        <section id="tour-lab-pending" class="lab-card glass-panel">
          <div class="lab-toolbar">
            <el-input
              v-model="pendingKeyword"
              class="lab-search"
              placeholder="搜索申请单号、项目或患者"
              clearable
              @keyup.enter="searchPending"
            >
              <template #prefix><el-icon><Search /></el-icon></template>
            </el-input>
            <el-button type="primary" :icon="Search" @click="searchPending">查询</el-button>
          </div>

          <el-table
            v-loading="pendingLoading"
            :data="pendingItems"
            class="lab-table"
            stripe
            row-key="id"
            empty-text="暂无待录入的检验申请"
          >
            <el-table-column prop="order_no" label="申请单号" min-width="165" />
            <el-table-column prop="patient_name" label="患者" min-width="100" />
            <el-table-column prop="item" label="检验项目" min-width="180" />
            <el-table-column label="缴费" min-width="90">
              <template #default="{ row }">
                <el-tag
                  size="small"
                  :type="row.pay_status === 'PAID' ? 'success' : 'warning'"
                >
                  {{ row.pay_status === 'PAID' ? '已缴费' : '未缴费' }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="doctor_name" label="申请医生" min-width="100" />
            <el-table-column label="开单时间" min-width="170">
              <template #default="{ row }">{{ formatDate(row.created_at) }}</template>
            </el-table-column>
            <el-table-column label="操作" width="120" fixed="right" align="center">
              <template #default="{ row }">
                <el-button
                  v-if="canWrite"
                  link
                  type="primary"
                  :icon="Plus"
                  :disabled="row.pay_status !== 'PAID'"
                  :title="row.pay_status !== 'PAID' ? '请先到收费处缴费' : ''"
                  @click="openCreate(row)"
                >
                  录入结果
                </el-button>
                <span v-else class="lab-muted">只读</span>
              </template>
            </el-table-column>
          </el-table>

          <div class="lab-pagination">
            <el-pagination
              v-model:current-page="pendingPage"
              v-model:page-size="pendingPageSize"
              :page-sizes="[5, 10, 20, 50]"
              :total="pendingTotal"
              layout="total, sizes, prev, pager, next"
              background
              @current-change="loadPending"
              @size-change="searchPending"
            />
          </div>
        </section>
      </el-tab-pane>

      <el-tab-pane label="检验结果" name="results">
        <section class="lab-card glass-panel">
          <div class="lab-toolbar">
            <el-input
              v-model="resultKeyword"
              class="lab-search"
              placeholder="搜索申请单号、项目或患者"
              clearable
              @keyup.enter="searchResults"
            >
              <template #prefix><el-icon><Search /></el-icon></template>
            </el-input>
            <el-select
              v-model="resultStatus"
              class="lab-filter"
              placeholder="结果状态"
              clearable
              @change="searchResults"
            >
              <el-option
                v-for="option in resultStatusOptions"
                :key="option.value"
                :label="option.label"
                :value="option.value"
                :disabled="!option.value"
              />
            </el-select>
            <el-button type="primary" :icon="Search" @click="searchResults">查询</el-button>
          </div>

          <el-table
            v-loading="resultLoading"
            :data="resultItems"
            class="lab-table"
            stripe
            row-key="id"
            empty-text="暂无检验结果"
          >
            <el-table-column prop="order_no" label="申请单号" min-width="165" />
            <el-table-column prop="patient_name" label="患者" min-width="100" />
            <el-table-column prop="item" label="检验项目" min-width="150" />
            <el-table-column prop="result" label="结果" min-width="150" />
            <el-table-column prop="reference_range" label="参考范围" min-width="110" />
            <el-table-column prop="technician_name" label="录入技师" min-width="100" />
            <el-table-column label="报告状态" min-width="110">
              <template #default="{ row }">
                <el-tag
                  v-if="row.report_status"
                  size="small"
                  :type="row.report_status === 'PUBLISHED' ? 'success' : 'warning'"
                >
                  {{ row.report_status === 'PUBLISHED' ? '已发布' : '草稿' }}
                </el-tag>
                <span v-else class="lab-muted">—</span>
              </template>
            </el-table-column>
            <el-table-column label="录入时间" min-width="170">
              <template #default="{ row }">{{ formatDate(row.created_at) }}</template>
            </el-table-column>
            <el-table-column label="操作" width="150" fixed="right" align="center">
              <template #default="{ row }">
                <template v-if="canModify(row)">
                  <el-button link type="primary" :icon="EditPen" @click="openEdit(row)">
                    编辑
                  </el-button>
                  <el-button link type="danger" @click="removeRow(row)">删除</el-button>
                </template>
                <span v-else class="lab-muted">
                  {{ canWrite ? '已发布' : '只读' }}
                </span>
              </template>
            </el-table-column>
          </el-table>

          <div class="lab-pagination">
            <el-pagination
              v-model:current-page="resultPage"
              v-model:page-size="resultPageSize"
              :page-sizes="[5, 10, 20, 50]"
              :total="resultTotal"
              layout="total, sizes, prev, pager, next"
              background
              @current-change="loadResults"
              @size-change="searchResults"
            />
          </div>
        </section>
      </el-tab-pane>
    </el-tabs>

    <el-dialog
      v-model="createVisible"
      title="录入检验结果"
      width="min(560px, 92vw)"
      destroy-on-close
    >
      <el-form label-position="top" @submit.prevent>
        <el-form-item label="检验申请">
          <el-input :model-value="createForm.order_label" disabled />
        </el-form-item>
        <el-form-item label="检验项目" required>
          <el-input v-model="createForm.item" placeholder="如 白细胞计数" />
        </el-form-item>
        <el-form-item label="检验结果">
          <el-input
            v-model="createForm.result"
            type="textarea"
            :rows="3"
            placeholder="填写检验数值或描述"
          />
        </el-form-item>
        <el-form-item label="参考范围">
          <el-input v-model="createForm.reference_range" placeholder="如 4.0-10.0 ×10⁹/L" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="createVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="submitCreate">保存并生成草稿</el-button>
      </template>
    </el-dialog>

    <el-dialog
      v-model="editVisible"
      title="修改检验结果"
      width="min(560px, 92vw)"
      destroy-on-close
    >
      <el-form label-position="top" @submit.prevent>
        <el-form-item label="检验项目" required>
          <el-input v-model="editForm.item" />
        </el-form-item>
        <el-form-item label="检验结果">
          <el-input v-model="editForm.result" type="textarea" :rows="3" />
        </el-form-item>
        <el-form-item label="参考范围">
          <el-input v-model="editForm.reference_range" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="editVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="submitEdit">保存</el-button>
      </template>
    </el-dialog>
  </main>
</template>

<style scoped>
.lab-page {
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.lab-heading {
  display: flex;
  gap: 24px;
  align-items: flex-start;
  justify-content: space-between;
}

.lab-kpis {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
  gap: 14px;
}

.kpi-card {
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding: 18px 20px;
}

.kpi-card__label {
  color: var(--text-tertiary);
  font-size: 12px;
  letter-spacing: 0.08em;
}

.kpi-card__value {
  color: var(--text-primary);
  font-size: 26px;
  font-variant-numeric: tabular-nums;
}

.kpi-card__value.is-warning {
  color: var(--warning-text);
}

.kpi-card__value.is-success {
  color: var(--success);
}

.kpi-card__hint {
  color: var(--text-tertiary);
  font-size: 12px;
}

.lab-tabs :deep(.el-tabs__header) {
  margin-bottom: 14px;
}

.lab-card {
  padding: 20px;
}

.lab-toolbar {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  margin-bottom: 16px;
}

.lab-search {
  width: 280px;
}

.lab-filter {
  width: 150px;
}

.lab-table {
  width: 100%;
  border-radius: var(--radius-md);
  overflow: hidden;
}

.lab-pagination {
  display: flex;
  justify-content: flex-end;
  margin-top: 16px;
}

.lab-muted {
  color: var(--text-tertiary);
  font-size: 12px;
}

@media (max-width: 900px) {
  .lab-heading {
    flex-direction: column;
  }

  .lab-search,
  .lab-filter {
    width: 100%;
  }
}
</style>
