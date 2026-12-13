<script setup>
import { computed, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import {
  CircleCheck,
  EditPen,
  Refresh,
  Search,
  View,
} from '@element-plus/icons-vue'
import { ElMessage, ElMessageBox } from 'element-plus'

import http from '@/api/http'
import { onPageTourRequest, startPageTour, startPageTourOnce } from '@/composables/usePageTour'
import { useTheme } from '@/composables/useTheme'
import { useUserStore } from '@/stores/user'

const userStore = useUserStore()
const { isDark } = useTheme()
const canReview = computed(() =>
  ['ADMIN', 'DOCTOR'].includes(userStore.role),
)

const loading = ref(false)
const summaryLoading = ref(false)
const saving = ref(false)

const summary = reactive({
  total: 0,
  draft: 0,
  published: 0,
  ai_published: 0,
  ai_adopted: 0,
  ai_adoption_rate: 0,
})

const keyword = ref('')
const statusFilter = ref('')
const examTypeFilter = ref('')
const page = ref(1)
const pageSize = ref(10)
const total = ref(0)
const items = ref([])

const statusOptions = [
  { value: '', label: '全部状态' },
  { value: 'DRAFT', label: '草稿待审核' },
  { value: 'PUBLISHED', label: '已发布' },
]

const examTypeOptions = [
  { value: '', label: '全部类型' },
  { value: 'IMAGE', label: '影像检查' },
  { value: 'LAB', label: '检验检查' },
]

const detailVisible = ref(false)
const detail = ref(null)

const editVisible = ref(false)
const editTarget = ref(null)
const editForm = reactive({ doctor_label: '', conclusion: '' })

const publishVisible = ref(false)
const publishTarget = ref(null)
const publishForm = reactive({ doctor_label: '', conclusion: '' })

const labelOptions = [
  { value: 'NORMAL', label: '正常（NORMAL）' },
  { value: 'PNEUMONIA', label: '肺炎（PNEUMONIA）' },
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

function formatPercent(value) {
  return `${(Number(value || 0) * 100).toFixed(1)}%`
}

function labelTagType(label) {
  if (label === 'PNEUMONIA') return 'danger'
  if (label === 'NORMAL') return 'success'
  return 'info'
}

function labelText(label) {
  if (label === 'PNEUMONIA') return '肺炎'
  if (label === 'NORMAL') return '正常'
  return '—'
}

function errorText(error, fallback) {
  return error.userMessage || error.message || fallback
}

async function loadSummary() {
  summaryLoading.value = true
  try {
    const { data } = await http.get('/reports/summary')
    Object.assign(summary, data || {})
  } catch {
    // KPI 失败不阻断列表。
  } finally {
    summaryLoading.value = false
  }
}

async function loadList() {
  loading.value = true
  try {
    const { data } = await http.get('/reports', {
      params: {
        page: page.value,
        page_size: pageSize.value,
        ...(keyword.value.trim() ? { keyword: keyword.value.trim() } : {}),
        ...(statusFilter.value ? { status: statusFilter.value } : {}),
        ...(examTypeFilter.value ? { exam_type: examTypeFilter.value } : {}),
      },
    })
    items.value = data.items || []
    total.value = Number(data.total || 0)
  } catch (error) {
    items.value = []
    total.value = 0
    ElMessage.error(errorText(error, '报告列表加载失败'))
  } finally {
    loading.value = false
  }
}

function refreshAll() {
  loadSummary()
  loadList()
}

function applySearch() {
  page.value = 1
  loadList()
}

function resetSearch() {
  keyword.value = ''
  statusFilter.value = ''
  examTypeFilter.value = ''
  page.value = 1
  loadList()
}

function openDetail(row) {
  detail.value = row
  detailVisible.value = true
}

function openEdit(row) {
  editTarget.value = row
  editForm.doctor_label = row.doctor_label || row.ai_label || ''
  editForm.conclusion = row.conclusion || ''
  editVisible.value = true
}

async function submitEdit() {
  if (!editTarget.value) return
  saving.value = true
  try {
    await http.put(`/reports/${editTarget.value.id}`, {
      doctor_label: editForm.doctor_label || null,
      conclusion: editForm.conclusion.trim() || null,
    })
    ElMessage.success('报告草稿已保存')
    editVisible.value = false
    await refreshAll()
  } catch (error) {
    ElMessage.error(errorText(error, '保存失败'))
  } finally {
    saving.value = false
  }
}

function openPublish(row) {
  publishTarget.value = row
  publishForm.doctor_label =
    row.doctor_label || row.ai_label || ''
  publishForm.conclusion = row.conclusion || ''
  publishVisible.value = true
}

async function submitPublish() {
  if (!publishTarget.value) return
  if (!publishForm.conclusion.trim()) {
    ElMessage.warning('发布前请填写报告结论')
    return
  }
  try {
    await ElMessageBox.confirm(
      '发布后报告将锁定，检查申请将标记为已出报告，确认发布？',
      '发布报告',
      {
        type: 'warning',
        confirmButtonText: '确认发布',
        cancelButtonText: '取消',
      },
    )
  } catch {
    return
  }

  saving.value = true
  try {
    await http.post(`/reports/${publishTarget.value.id}/publish`, {
      doctor_label: publishForm.doctor_label || null,
      conclusion: publishForm.conclusion.trim(),
    })
    ElMessage.success('报告已发布')
    publishVisible.value = false
    await refreshAll()
  } catch (error) {
    ElMessage.error(errorText(error, '发布失败'))
  } finally {
    saving.value = false
  }
}

const REPORTS_TOUR_STEPS = [
  {
    element: '#tour-reports-hero',
    popover: {
      title: '报告中心',
      description: '集中查看影像与检验报告，医生可复核 AI 结果并发布报告。',
    },
  },
  {
    element: '#tour-reports-kpis',
    popover: {
      title: '报告概况',
      description: '查看报告总量、待审核草稿、已发布数量与 AI 采纳率。',
    },
  },
  {
    element: '#tour-reports-filters',
    popover: {
      title: '筛选报告',
      description: '按报告号、患者、状态和检查类型快速定位报告。',
    },
  },
  {
    element: '#tour-reports-table',
    popover: {
      title: '报告列表',
      description: '查看报告详情；医生与管理员可在草稿阶段编辑并发布。',
    },
  },
]

let removeTourListener = null

onMounted(() => {
  refreshAll()
  startPageTourOnce({
    storageKey: 'hasSeenTour_reports',
    isDark: isDark.value,
    delay: 700,
    steps: REPORTS_TOUR_STEPS,
  })
  removeTourListener = onPageTourRequest(() => {
    startPageTour({
      storageKey: 'hasSeenTour_reports',
      isDark: isDark.value,
      steps: REPORTS_TOUR_STEPS,
    })
  }, '/reports')
})

onBeforeUnmount(() => {
  removeTourListener?.()
})
</script>

<template>
  <main class="reports-page page-shell">
    <header id="tour-reports-hero" class="reports-heading">
      <div>
        <p class="page-eyebrow">REPORT CENTER</p>
        <h1 class="page-title">报告中心</h1>
        <p class="page-description">
          汇总影像与检验报告草稿，医生可复核 AI 结果、修改结论并发布报告。
        </p>
      </div>
      <el-button :icon="Refresh" :loading="loading" @click="refreshAll">
        刷新
      </el-button>
    </header>

    <section id="tour-reports-kpis" class="reports-kpis">
      <article class="kpi-card glass-panel">
        <span class="kpi-card__label">报告总数</span>
        <strong class="kpi-card__value">{{ summary.total }}</strong>
        <small class="kpi-card__hint">含影像与检验报告</small>
      </article>
      <article class="kpi-card glass-panel">
        <span class="kpi-card__label">草稿待审核</span>
        <strong class="kpi-card__value is-warning">{{ summary.draft }}</strong>
        <small class="kpi-card__hint">医生复核后发布</small>
      </article>
      <article class="kpi-card glass-panel">
        <span class="kpi-card__label">已发布</span>
        <strong class="kpi-card__value is-success">{{ summary.published }}</strong>
        <small class="kpi-card__hint">已写入审核人与审核时间</small>
      </article>
      <article class="kpi-card glass-panel">
        <span class="kpi-card__label">AI 采纳率</span>
        <strong class="kpi-card__value is-brand">
          {{ formatPercent(summary.ai_adoption_rate) }}
        </strong>
        <small class="kpi-card__hint">
          {{ summary.ai_adopted }} / {{ summary.ai_published }} 份 AI 报告被采纳
        </small>
      </article>
    </section>

    <section class="reports-card glass-panel">
      <div id="tour-reports-filters" class="reports-toolbar">
        <el-input
          v-model="keyword"
          class="reports-search"
          placeholder="搜索报告编号、申请单号或患者"
          clearable
          @keyup.enter="applySearch"
        >
          <template #prefix><el-icon><Search /></el-icon></template>
        </el-input>
        <el-select v-model="statusFilter" class="reports-filter" clearable @change="applySearch">
          <el-option
            v-for="option in statusOptions"
            :key="option.value"
            :label="option.label"
            :value="option.value"
            :disabled="!option.value"
          />
        </el-select>
        <el-select v-model="examTypeFilter" class="reports-filter" clearable @change="applySearch">
          <el-option
            v-for="option in examTypeOptions"
            :key="option.value"
            :label="option.label"
            :value="option.value"
            :disabled="!option.value"
          />
        </el-select>
        <el-button type="primary" :icon="Search" @click="applySearch">查询</el-button>
        <el-button @click="resetSearch">重置</el-button>
      </div>

      <el-table
        id="tour-reports-table"
        v-loading="loading"
        :data="items"
        class="reports-table"
        stripe
        row-key="id"
        empty-text="暂无报告"
      >
        <el-table-column prop="report_no" label="报告编号" min-width="170" />
        <el-table-column prop="patient_name" label="患者" min-width="100" />
        <el-table-column label="类型" min-width="90">
          <template #default="{ row }">
            <el-tag size="small" :type="row.exam_type === 'LAB' ? 'info' : 'primary'">
              {{ row.exam_type === 'LAB' ? '检验' : '影像' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="item" label="检查项目" min-width="190" />
        <el-table-column label="AI 标签" min-width="95">
          <template #default="{ row }">
            <el-tag v-if="row.ai_label" size="small" :type="labelTagType(row.ai_label)">
              {{ labelText(row.ai_label) }}
            </el-tag>
            <span v-else class="reports-muted">—</span>
          </template>
        </el-table-column>
        <el-table-column label="医生标签" min-width="105">
          <template #default="{ row }">
            <el-tag
              v-if="row.doctor_label"
              size="small"
              :type="labelTagType(row.doctor_label)"
              effect="plain"
            >
              {{ labelText(row.doctor_label) }}
            </el-tag>
            <span v-else class="reports-muted">待复核</span>
          </template>
        </el-table-column>
        <el-table-column label="状态" min-width="100">
          <template #default="{ row }">
            <el-tag
              size="small"
              :type="row.status === 'PUBLISHED' ? 'success' : 'warning'"
            >
              {{ row.status === 'PUBLISHED' ? '已发布' : '草稿' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="reviewed_by_name" label="审核人" min-width="100" />
        <el-table-column label="审核时间" min-width="170">
          <template #default="{ row }">{{ formatDate(row.reviewed_at) }}</template>
        </el-table-column>
        <el-table-column label="操作" width="200" fixed="right" align="center">
          <template #default="{ row }">
            <el-button link type="primary" :icon="View" @click="openDetail(row)">
              查看
            </el-button>
            <template v-if="canReview && row.status === 'DRAFT'">
              <el-button link type="primary" :icon="EditPen" @click="openEdit(row)">
                编辑
              </el-button>
              <el-button link type="success" :icon="CircleCheck" @click="openPublish(row)">
                发布
              </el-button>
            </template>
          </template>
        </el-table-column>
      </el-table>

      <div class="reports-pagination">
        <el-pagination
          v-model:current-page="page"
          v-model:page-size="pageSize"
          :page-sizes="[5, 10, 20, 50]"
          :total="total"
          layout="total, sizes, prev, pager, next"
          background
          @current-change="loadList"
          @size-change="applySearch"
        />
      </div>
    </section>

    <el-dialog
      v-model="detailVisible"
      title="报告详情"
      width="min(760px, 94vw)"
      destroy-on-close
    >
      <div v-if="detail" class="report-detail">
        <div class="report-detail__head">
          <div>
            <strong>{{ detail.report_no }}</strong>
            <p>{{ detail.patient_name || '患者' }} · {{ detail.item || '检查项目' }}</p>
          </div>
          <el-tag :type="detail.status === 'PUBLISHED' ? 'success' : 'warning'">
            {{ detail.status === 'PUBLISHED' ? '已发布' : '草稿' }}
          </el-tag>
        </div>

        <div class="report-detail__grid">
          <span>检查类型</span>
          <strong>{{ detail.exam_type === 'LAB' ? '检验检查' : '影像检查' }}</strong>
          <span>AI 标签</span>
          <strong>{{ labelText(detail.ai_label) }}</strong>
          <span>医生标签</span>
          <strong>{{ labelText(detail.doctor_label) }}</strong>
          <span>审核人</span>
          <strong>{{ detail.reviewed_by_name || '—' }}</strong>
          <span>审核时间</span>
          <strong>{{ formatDate(detail.reviewed_at) }}</strong>
        </div>

        <div v-if="detail.ai" class="report-detail__ai">
          <div class="report-detail__ai-head">
            <span>AI 辅助筛查结果</span>
            <el-tag :type="labelTagType(detail.ai.label)" size="small">
              {{ labelText(detail.ai.label) }} ·
              {{ formatPercent(detail.ai.confidence) }}
            </el-tag>
          </div>
          <div class="report-detail__images">
            <figure v-if="detail.ai.original_url">
              <img :src="detail.ai.original_url" alt="原始影像" />
              <figcaption>原始影像</figcaption>
            </figure>
            <figure v-if="detail.ai.heatmap_url">
              <img :src="detail.ai.heatmap_url" alt="Grad-CAM 热力图" />
              <figcaption>Grad-CAM 热力图</figcaption>
            </figure>
            <p v-if="!detail.ai.original_url && !detail.ai.heatmap_url" class="reports-muted">
              该报告未关联可展示的 AI 影像。
            </p>
          </div>
        </div>

        <div class="report-detail__conclusion">
          <span>报告结论</span>
          <p>{{ detail.conclusion || '暂无结论' }}</p>
        </div>
      </div>
    </el-dialog>

    <el-dialog
      v-model="editVisible"
      title="编辑报告草稿"
      width="min(600px, 94vw)"
      destroy-on-close
    >
      <el-form label-position="top" @submit.prevent>
        <el-form-item label="医生复核标签">
          <el-select v-model="editForm.doctor_label" clearable style="width: 100%">
            <el-option
              v-for="option in labelOptions"
              :key="option.value"
              :label="option.label"
              :value="option.value"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="报告结论">
          <el-input v-model="editForm.conclusion" type="textarea" :rows="5" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="editVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="submitEdit">保存草稿</el-button>
      </template>
    </el-dialog>

    <el-dialog
      v-model="publishVisible"
      title="审核发布报告"
      width="min(600px, 94vw)"
      destroy-on-close
    >
      <el-form label-position="top" @submit.prevent>
        <el-form-item label="医生复核标签">
          <el-select v-model="publishForm.doctor_label" clearable style="width: 100%">
            <el-option
              v-for="option in labelOptions"
              :key="option.value"
              :label="option.label"
              :value="option.value"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="报告结论" required>
          <el-input v-model="publishForm.conclusion" type="textarea" :rows="5" />
        </el-form-item>
        <p class="publish-hint">
          发布后报告将写入审核人、审核时间，检查申请推进为「已出报告」，且不可直接修改。
        </p>
      </el-form>
      <template #footer>
        <el-button @click="publishVisible = false">取消</el-button>
        <el-button type="success" :loading="saving" @click="submitPublish">
          确认发布
        </el-button>
      </template>
    </el-dialog>
  </main>
</template>

<style scoped>
.reports-page {
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.reports-heading {
  display: flex;
  gap: 24px;
  align-items: flex-start;
  justify-content: space-between;
}

.reports-kpis {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(190px, 1fr));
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

.kpi-card__value.is-brand {
  color: var(--brand);
}

.kpi-card__hint {
  color: var(--text-tertiary);
  font-size: 12px;
}

.reports-card {
  padding: 20px;
}

.reports-toolbar {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  margin-bottom: 16px;
}

.reports-search {
  width: 280px;
}

.reports-filter {
  width: 150px;
}

.reports-table {
  width: 100%;
  border-radius: var(--radius-md);
  overflow: hidden;
}

.reports-pagination {
  display: flex;
  justify-content: flex-end;
  margin-top: 16px;
}

.reports-muted {
  color: var(--text-tertiary);
  font-size: 12px;
}

.report-detail {
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.report-detail__head {
  display: flex;
  gap: 16px;
  align-items: flex-start;
  justify-content: space-between;
  padding-bottom: 14px;
  border-bottom: 1px solid var(--border-color);
}

.report-detail__head strong {
  color: var(--text-primary);
  font-family: var(--font-mono);
  font-size: 17px;
}

.report-detail__head p {
  margin: 5px 0 0;
  color: var(--text-tertiary);
  font-size: 13px;
}

.report-detail__grid {
  display: grid;
  grid-template-columns: 110px minmax(0, 1fr) 110px minmax(0, 1fr);
  gap: 10px 14px;
  padding: 16px;
  background: color-mix(in srgb, var(--text-primary) 3%, transparent);
  border: 1px solid var(--border-color);
  border-radius: 12px;
}

.report-detail__grid span {
  color: var(--text-tertiary);
  font-size: 13px;
}

.report-detail__grid strong {
  color: var(--text-primary);
  font-size: 13px;
  font-weight: 600;
}

.report-detail__ai {
  padding: 16px;
  background: color-mix(in srgb, var(--brand) 5%, transparent);
  border: 1px solid color-mix(in srgb, var(--brand) 18%, transparent);
  border-radius: 12px;
}

.report-detail__ai-head {
  display: flex;
  gap: 12px;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 12px;
  color: var(--text-secondary);
  font-size: 13px;
  font-weight: 600;
}

.report-detail__images {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
  gap: 12px;
}

.report-detail__images figure {
  margin: 0;
  overflow: hidden;
  background: var(--bg-card);
  border: 1px solid var(--border-color);
  border-radius: 10px;
}

.report-detail__images img {
  display: block;
  width: 100%;
  height: 210px;
  object-fit: contain;
  background: #000;
}

.report-detail__images figcaption {
  padding: 8px 10px;
  color: var(--text-tertiary);
  font-size: 12px;
}

.report-detail__conclusion span {
  color: var(--text-tertiary);
  font-size: 13px;
}

.report-detail__conclusion p {
  margin: 8px 0 0;
  padding: 14px 16px;
  color: var(--text-primary);
  font-size: 14px;
  line-height: 1.8;
  white-space: pre-wrap;
  background: color-mix(in srgb, var(--text-primary) 3%, transparent);
  border: 1px solid var(--border-color);
  border-radius: 12px;
}

.publish-hint {
  margin: 4px 0 0;
  padding: 10px 12px;
  color: var(--text-tertiary);
  font-size: 12px;
  line-height: 1.7;
  background: color-mix(in srgb, var(--warning-text) 8%, transparent);
  border: 1px solid color-mix(in srgb, var(--warning-text) 22%, transparent);
  border-radius: 10px;
}

@media (max-width: 900px) {
  .reports-heading {
    flex-direction: column;
  }

  .reports-search,
  .reports-filter {
    width: 100%;
  }

  .report-detail__grid {
    grid-template-columns: 100px minmax(0, 1fr);
  }
}
</style>
