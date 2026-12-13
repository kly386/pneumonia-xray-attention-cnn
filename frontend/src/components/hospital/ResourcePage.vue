<script setup>
import { computed, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import { useRoute } from 'vue-router'
import {
  Avatar,
  Box,
  CircleCheck,
  Coin,
  Delete,
  DocumentChecked,
  EditPen,
  Files,
  MoreFilled,
  OfficeBuilding,
  Plus,
  Refresh,
  Search,
  Tickets,
  User,
} from '@element-plus/icons-vue'
import { ElMessage, ElMessageBox } from 'element-plus'

import http from '@/api/http'
import { onPageTourRequest, startPageTour, startPageTourOnce } from '@/composables/usePageTour'
import { useTheme } from '@/composables/useTheme'

const props = defineProps({
  eyebrow: { type: String, required: true },
  title: { type: String, required: true },
  description: { type: String, default: '' },
  apiPath: { type: String, required: true },
  columns: { type: Array, required: true },
  fields: { type: Array, default: () => [] },
  filters: { type: Array, default: () => [] },
  rowActions: { type: Array, default: () => [] },
  statusMap: { type: Object, default: () => ({}) },
  summaryPath: { type: String, default: '' },
  summaryParams: { type: Object, default: () => ({}) },
  summaryCards: { type: Array, default: () => [] },
  searchPlaceholder: { type: String, default: '' },
  emptyText: { type: String, default: '暂无数据' },
})

const emit = defineEmits(['row-action'])

const route = useRoute()
const { isDark } = useTheme()

const MODULE_ICONS = {
  '/patients': User,
  '/registrations': Files,
  '/exam-orders': Tickets,
  '/bills': Coin,
  '/drugs': Box,
  '/prescriptions': DocumentChecked,
  '/users': Avatar,
  '/departments': OfficeBuilding,
}

const moduleIcon = computed(() => MODULE_ICONS[props.apiPath] || Files)

function matchesStatus(action, statusValue) {
  if (!action.onlyFor) return true
  const field = action.statusField || 'status'
  if (field !== 'status') return true
  const values = Array.isArray(action.onlyFor) ? action.onlyFor : [action.onlyFor]
  return values.some((value) => String(value).toUpperCase() === String(statusValue).toUpperCase())
}

// 每行只展示主操作，其余收进“更多”；列宽按最多的主操作数计算，避免串位重叠。
const actionsColumnWidth = computed(() => {
  const statuses = new Set(['__ANY__'])
  props.rowActions.forEach((action) => {
    if (!action.onlyFor || (action.statusField || 'status') !== 'status') return
    const values = Array.isArray(action.onlyFor) ? action.onlyFor : [action.onlyFor]
    values.forEach((value) => statuses.add(String(value).toUpperCase()))
  })

  let maxPrimary = 0
  statuses.forEach((status) => {
    const count = props.rowActions.filter(
      (action) => action.primary && matchesStatus(action, status === '__ANY__' ? undefined : status),
    ).length
    maxPrimary = Math.max(maxPrimary, count)
  })

  return Math.max(190, maxPrimary * 86 + 100)
})

const loading = ref(false)
const saving = ref(false)
const actionSaving = ref(false)
const items = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(10)
const keyword = ref('')
const filterValues = reactive({})
const errorMessage = ref('')

const dialogVisible = ref(false)
const dialogMode = ref('create')
const editingId = ref(null)
const form = reactive({})

const actionDialogVisible = ref(false)
const actionTarget = ref(null)
const actionConfig = ref(null)
const actionForm = reactive({})

props.filters.forEach((item) => {
  filterValues[item.key] = item.default ?? ''
})

function isEmpty(value) {
  return value === null || value === undefined || value === ''
}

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

function formatCurrency(value) {
  return `¥${Number(value || 0).toFixed(2)}`
}

function formatValue(value, column) {
  if (isEmpty(value)) return '—'
  if (column.type === 'datetime') return formatDate(value)
  if (column.type === 'currency') return formatCurrency(value)
  if (column.type === 'boolean') return value ? '是' : '否'
  return value
}

function statusInfo(column, value) {
  const raw = String(value ?? '').toUpperCase()
  const info = props.statusMap[raw]
  if (info) return info
  return { label: value || '—', class: 'is-neutral' }
}

function visibleActions(row) {
  return props.rowActions.filter((action) => {
    if (!action.onlyFor) return true
    const field = action.statusField || 'status'
    const values = Array.isArray(action.onlyFor) ? action.onlyFor : [action.onlyFor]
    return values.some((value) => String(value).toUpperCase() === String(row[field]).toUpperCase())
  })
}

function primaryActionsFor(row) {
  return visibleActions(row).filter((action) => action.primary)
}

function isActionDisabled(action, row) {
  return typeof action.disabledFn === 'function' && action.disabledFn(row)
}

function moreActionsFor(row) {
  const secondary = visibleActions(row)
    .filter((action) => !action.primary)
    .map((action) => ({ ...action, __type: 'action' }))

  if (props.fields.length) {
    secondary.push({
      __type: 'edit',
      action: 'edit',
      label: '编辑',
      icon: EditPen,
      divided: secondary.length > 0,
    })
  }
  secondary.push({
    __type: 'delete',
    action: 'delete',
    label: '删除',
    icon: Delete,
    danger: true,
    divided: secondary.length > 0,
  })
  return secondary
}

function onMoreCommand(row, item) {
  if (item.__type === 'edit') {
    openEdit(row)
    return
  }
  if (item.__type === 'delete') {
    deleteRow(row)
    return
  }

  const action = visibleActions(row).find(
    (candidate) => candidate.action === item.action && candidate.label === item.label,
  )
  if (action) openAction(row, action)
}

function summaryValue(card) {
  const raw = card.key.split('.').reduce((acc, key) => (acc == null ? acc : acc[key]), summary)
  if (card.format === 'currency') return formatCurrency(raw)
  if (card.format === 'integer') return Number(raw || 0).toLocaleString('zh-CN')
  return raw ?? '—'
}

const summary = reactive({})

async function loadSummary() {
  if (!props.summaryPath) return
  try {
    const { data } = await http.get(props.summaryPath, {
      params: props.summaryParams,
    })
    Object.keys(summary).forEach((key) => delete summary[key])
    Object.assign(summary, data || {})
  } catch {
    // KPI 加载失败不影响主表格使用。
  }
}

async function loadList() {
  loading.value = true
  errorMessage.value = ''
  try {
    const params = {
      page: page.value,
      page_size: pageSize.value,
      ...(keyword.value.trim() ? { keyword: keyword.value.trim() } : {}),
    }
    Object.entries(filterValues).forEach(([key, value]) => {
      if (!isEmpty(value)) params[key] = value
    })

    const { data } = await http.get(props.apiPath, { params })
    items.value = data.items || []
    total.value = Number(data.total || 0)
  } catch (error) {
    errorMessage.value = error.userMessage || error.message || '数据加载失败'
    items.value = []
    total.value = 0
    ElMessage.error(errorMessage.value)
  } finally {
    loading.value = false
  }
}

function applySearch() {
  page.value = 1
  loadList()
}

function resetSearch() {
  keyword.value = ''
  Object.keys(filterValues).forEach((key) => {
    filterValues[key] = ''
  })
  page.value = 1
  loadList()
}

function onPageChange(nextPage) {
  page.value = nextPage
  loadList()
}

function onPageSizeChange(nextSize) {
  pageSize.value = nextSize
  page.value = 1
  loadList()
}

function resetForm(defaults = {}) {
  Object.keys(form).forEach((key) => delete form[key])
  props.fields.forEach((field) => {
    form[field.key] = defaults[field.key] ?? field.default ?? null
  })
}

function openCreate() {
  dialogMode.value = 'create'
  editingId.value = null
  resetForm()
  dialogVisible.value = true
}

function openEdit(row) {
  dialogMode.value = 'edit'
  editingId.value = row.id
  resetForm(row)
  dialogVisible.value = true
}

function fieldRules(field) {
  return field.required ? [{ required: true, message: `请填写${field.label}`, trigger: 'blur' }] : []
}

async function saveForm(formRef) {
  if (!formRef) return
  const valid = await formRef.validate().catch(() => false)
  if (!valid) return

  saving.value = true
  try {
    const payload = {}
    props.fields.forEach((field) => {
      if (dialogMode.value === 'edit' && field.createOnly) return
      const value = form[field.key]
      if (field.type === 'number' && value !== null && value !== '') {
        payload[field.key] = Number(value)
      } else if (isEmpty(value) && field.clearableOnEmpty) {
        payload[field.key] = null
      } else {
        payload[field.key] = value
      }
    })

    if (dialogMode.value === 'create') {
      await http.post(props.apiPath, payload)
      ElMessage.success('创建成功')
    } else {
      await http.put(`${props.apiPath}/${editingId.value}`, payload)
      ElMessage.success('保存成功')
    }
    dialogVisible.value = false
    await Promise.all([loadList(), loadSummary()])
  } catch (error) {
    ElMessage.error(error.userMessage || error.message || '保存失败')
  } finally {
    saving.value = false
  }
}

async function deleteRow(row) {
  try {
    await ElMessageBox.confirm(`确认删除 ${row.name || row.username || row.patient_no || row.reg_no || row.id}？`, '删除确认', {
      type: 'warning',
      confirmButtonText: '确认删除',
      cancelButtonText: '取消',
    })
  } catch {
    return
  }

  try {
    await http.delete(`${props.apiPath}/${row.id}`)
    ElMessage.success('删除成功')
    await Promise.all([loadList(), loadSummary()])
  } catch (error) {
    ElMessage.error(error.userMessage || error.message || '删除失败')
  }
}

function openAction(row, action) {
  if (action.event) {
    emit('row-action', { action, row })
    return
  }
  actionTarget.value = row
  actionConfig.value = action
  if (action.dialogFields?.length) {
    Object.keys(actionForm).forEach((key) => delete actionForm[key])
    action.dialogFields.forEach((field) => {
      actionForm[field.key] = field.default ?? (field.key === 'patient_id' ? row.patient_id : null)
    })
    actionDialogVisible.value = true
    return
  }
  executeAction()
}

async function executeAction() {
  const action = actionConfig.value
  const row = actionTarget.value
  if (!action || !row) return

  if (action.confirm) {
    try {
      await ElMessageBox.confirm(action.confirm(row), action.label, {
        type: 'warning',
        confirmButtonText: '确认',
        cancelButtonText: '取消',
      })
    } catch {
      return
    }
  }

  actionSaving.value = true
  try {
    const payload = {}
    if (action.dialogFields?.length) {
      action.dialogFields.forEach((field) => {
        const value = actionForm[field.key]
        if (field.type === 'number' && value !== null && value !== '') {
          payload[field.key] = Number(value)
        } else {
          payload[field.key] = value
        }
      })
    }
    const { data } = await http.post(`${props.apiPath}/${row.id}/${action.action}`, payload)
    ElMessage.success(data?.message || action.successMessage || '操作成功')
    actionDialogVisible.value = false
    await Promise.all([loadList(), loadSummary()])
  } catch (error) {
    ElMessage.error(error.userMessage || error.message || '操作失败')
  } finally {
    actionSaving.value = false
  }
}

const hasSummary = computed(() => props.summaryCards.length > 0)
const tourStorageKey = computed(
  () => `hasSeenTour_resource_${props.apiPath.replace(/[^a-z0-9]+/gi, '_')}`,
)

function buildTourSteps() {
  const steps = [
    {
      element: '#tour-resource-hero',
      popover: {
        title: `${props.title} · 模块导览`,
        description:
          props.description || `这里是${props.title}模块，先了解页面用途，再开始查询或维护数据。`,
      },
    },
  ]

  if (hasSummary.value) {
    steps.push({
      element: '#tour-resource-kpis',
      popover: {
        title: '关键指标',
        description: '顶部卡片汇总当前模块的核心数量与金额，刷新后会同步更新。',
      },
    })
  }

  steps.push(
    {
      element: '#tour-resource-toolbar',
      popover: {
        title: '搜索与筛选',
        description: '输入关键词或选择筛选项，点击“查询”即可缩小数据范围。',
      },
    },
    {
      element: '#tour-resource-table',
      popover: {
        title: '数据列表与操作',
        description: '主操作在行内直接展示，编辑、删除等更多操作收在“更多”菜单中。',
      },
    },
    {
      element: '#tour-resource-pagination',
      popover: {
        title: '分页浏览',
        description: '切换页码或每页条数，浏览更早的数据记录。',
      },
    },
  )

  return steps
}

function startTour() {
  startPageTour({
    storageKey: tourStorageKey.value,
    isDark: isDark.value,
    steps: buildTourSteps(),
  })
}

let removeTourListener = null

onMounted(() => {
  loadList()
  loadSummary()
  startPageTourOnce({
    storageKey: tourStorageKey.value,
    isDark: isDark.value,
    delay: 800,
    steps: buildTourSteps(),
  })
  removeTourListener = onPageTourRequest(startTour, route.path)
})

onBeforeUnmount(() => {
  removeTourListener?.()
})

defineExpose({ refresh: () => Promise.all([loadList(), loadSummary()]) })
</script>

<template>
  <main class="resource-page page-shell">
    <header id="tour-resource-hero" class="resource-hero">
      <div class="resource-hero__identity">
        <span class="resource-hero__icon" aria-hidden="true">
          <el-icon><component :is="moduleIcon" /></el-icon>
        </span>
        <div class="resource-hero__copy">
          <span class="resource-hero__eyebrow">{{ eyebrow }}</span>
          <strong class="resource-hero__title">{{ title }}</strong>
          <p v-if="description" class="resource-hero__description">{{ description }}</p>
        </div>
      </div>

      <div class="resource-hero__actions">
        <el-button :icon="Refresh" plain @click="loadList(); loadSummary()">刷新</el-button>
        <el-button v-if="fields.length" type="primary" :icon="Plus" @click="openCreate">
          新建
        </el-button>
      </div>
    </header>

    <section v-if="hasSummary" id="tour-resource-kpis" class="resource-kpis">
      <div v-for="card in summaryCards" :key="card.key" class="kpi-card glass-panel">
        <span class="kpi-card__label">{{ card.label }}</span>
        <strong class="kpi-card__value" :class="card.tone">{{ summaryValue(card) }}</strong>
        <small v-if="card.hint" class="kpi-card__hint">{{ card.hint }}</small>
      </div>
    </section>

    <section class="resource-card glass-panel">
      <div id="tour-resource-toolbar" class="resource-toolbar">
        <el-input
          v-model="keyword"
          class="resource-search"
          :placeholder="searchPlaceholder || `搜索${title}`"
          clearable
          @keyup.enter="applySearch"
        >
          <template #prefix><el-icon><Search /></el-icon></template>
        </el-input>

        <el-select
          v-for="filter in filters"
          :key="filter.key"
          v-model="filterValues[filter.key]"
          class="resource-filter"
          :placeholder="filter.label"
          clearable
        >
          <el-option
            v-for="option in filter.options"
            :key="option.value"
            :label="option.label"
            :value="option.value"
          />
        </el-select>

        <el-button type="primary" :icon="Search" @click="applySearch">查询</el-button>
        <el-button :icon="Refresh" @click="resetSearch">重置</el-button>
      </div>

      <el-alert
        v-if="errorMessage"
        class="resource-alert"
        type="error"
        :closable="false"
        :title="errorMessage"
        show-icon
      />

      <el-table
        id="tour-resource-table"
        v-loading="loading"
        :data="items"
        class="resource-table"
        stripe
        empty-text="暂无数据"
        row-key="id"
      >
        <el-table-column
          v-for="column in columns"
          :key="column.prop"
          :prop="column.prop"
          :label="column.label"
          :min-width="column.minWidth || 120"
          :align="column.align || 'left'"
        >
          <template #default="{ row }">
            <span v-if="column.type === 'status'" class="status-cell">
              <span class="status-dot" :class="statusInfo(column, row[column.prop]).class"></span>
              {{ statusInfo(column, row[column.prop]).label }}
            </span>
            <span v-else-if="column.type === 'currency'" class="mono">
              {{ formatValue(row[column.prop], column) }}
            </span>
            <span v-else>{{ formatValue(row[column.prop], column) }}</span>
          </template>
        </el-table-column>

        <el-table-column
          label="操作"
          fixed="right"
          :width="actionsColumnWidth"
          align="center"
          class-name="operation-column"
        >
          <template #default="{ row }">
            <div class="row-actions">
              <el-button
                v-for="action in primaryActionsFor(row)"
                :key="`primary-${action.action}-${action.label}`"
                link
                type="primary"
                :icon="action.icon || CircleCheck"
                :disabled="isActionDisabled(action, row)"
                :title="isActionDisabled(action, row) ? action.disabledHint || '' : ''"
                @click="openAction(row, action)"
              >
                {{ action.label }}
              </el-button>

              <el-dropdown trigger="click" placement="bottom-end" @command="(item) => onMoreCommand(row, item)">
                <el-button link type="primary" class="row-actions__more">
                  <el-icon><MoreFilled /></el-icon>
                  更多
                </el-button>
                <template #dropdown>
                  <el-dropdown-menu>
                    <el-dropdown-item
                      v-for="item in moreActionsFor(row)"
                      :key="`more-${item.__type}-${item.action}-${item.label}`"
                      :command="item"
                      :divided="item.divided"
                      :class="{ 'is-danger': item.danger }"
                    >
                      <el-icon v-if="item.icon"><component :is="item.icon" /></el-icon>
                      {{ item.label }}
                    </el-dropdown-item>
                  </el-dropdown-menu>
                </template>
              </el-dropdown>
            </div>
          </template>
        </el-table-column>
      </el-table>

      <div id="tour-resource-pagination" class="resource-pagination">
        <el-pagination
          v-model:current-page="page"
          v-model:page-size="pageSize"
          :page-sizes="[5, 10, 20, 50]"
          :total="total"
          layout="total, sizes, prev, pager, next"
          background
          @current-change="onPageChange"
          @size-change="onPageSizeChange"
        />
      </div>
    </section>

    <el-dialog
      v-model="dialogVisible"
      :title="dialogMode === 'create' ? `新建${title}` : `编辑${title}`"
      width="560px"
      destroy-on-close
    >
      <el-form ref="formRef" :model="form" label-position="top" @submit.prevent>
        <el-form-item
          v-for="field in fields"
          :key="field.key"
          :label="field.label"
          :rules="fieldRules(field)"
        >
          <el-select
            v-if="field.type === 'select'"
            v-model="form[field.key]"
            :placeholder="field.placeholder || `请选择${field.label}`"
            clearable
            style="width: 100%"
          >
            <el-option
              v-for="option in field.options || []"
              :key="option.value"
              :label="option.label"
              :value="option.value"
            />
          </el-select>
          <el-input
            v-else-if="field.type === 'textarea'"
            v-model="form[field.key]"
            type="textarea"
            :rows="3"
            :placeholder="field.placeholder || `请输入${field.label}`"
          />
          <el-input
            v-else
            v-model="form[field.key]"
            :type="field.type || 'text'"
            :placeholder="field.placeholder || `请输入${field.label}`"
            clearable
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="saveForm($refs.formRef)">保存</el-button>
      </template>
    </el-dialog>

    <el-dialog
      v-model="actionDialogVisible"
      :title="actionConfig?.label || '操作'"
      width="480px"
      destroy-on-close
    >
      <el-form label-position="top" @submit.prevent>
        <el-form-item
          v-for="field in actionConfig?.dialogFields || []"
          :key="field.key"
          :label="field.label"
        >
          <el-select
            v-if="field.type === 'select'"
            v-model="actionForm[field.key]"
            style="width: 100%"
          >
            <el-option
              v-for="option in field.options || []"
              :key="option.value"
              :label="option.label"
              :value="option.value"
            />
          </el-select>
          <el-input
            v-else
            v-model="actionForm[field.key]"
            :type="field.type || 'text'"
            :placeholder="field.placeholder"
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="actionDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="actionSaving" @click="executeAction">确认</el-button>
      </template>
    </el-dialog>
  </main>
</template>

<style scoped>
.resource-page {
  --module-accent: var(--brand);
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.resource-hero {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 24px;
  padding: 16px 20px;
  background: linear-gradient(
    120deg,
    color-mix(in srgb, var(--module-accent) 8%, transparent),
    transparent 58%
  );
  border: 1px solid color-mix(in srgb, var(--module-accent) 22%, var(--border-color));
  border-left: 4px solid var(--module-accent);
  border-radius: var(--radius-lg);
}

.resource-hero__identity {
  display: flex;
  flex: 1;
  gap: 14px;
  align-items: flex-start;
  min-width: 0;
}

.resource-hero__icon {
  display: grid;
  flex: 0 0 auto;
  width: 44px;
  height: 44px;
  color: var(--module-accent);
  font-size: 20px;
  background: color-mix(in srgb, var(--module-accent) 13%, transparent);
  border: 1px solid color-mix(in srgb, var(--module-accent) 26%, transparent);
  border-radius: 12px;
  place-items: center;
}

.resource-hero__copy {
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
}

.resource-hero__eyebrow {
  color: var(--module-accent);
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.16em;
}

.resource-hero__title {
  color: var(--text-primary);
  font-size: 20px;
  line-height: 1.35;
}

.resource-hero__description {
  max-width: 820px;
  margin: 0;
  color: var(--text-secondary);
  font-size: 12px;
  line-height: 1.65;
}

.resource-hero__actions {
  display: flex;
  flex: 0 0 auto;
  gap: 10px;
}

.resource-kpis {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
  gap: 14px;
}

.kpi-card {
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding: 18px 20px;
  border-top: 2px solid color-mix(in srgb, var(--module-accent) 46%, transparent);
}

.kpi-card__label {
  color: var(--text-tertiary);
  font-size: 12px;
  letter-spacing: 0.08em;
}

.kpi-card__value {
  color: var(--text-primary);
  font-size: 24px;
  font-variant-numeric: tabular-nums;
}

.kpi-card__value.is-danger {
  color: var(--danger);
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

.resource-card {
  padding: 20px;
  border-top: 2px solid color-mix(in srgb, var(--module-accent) 34%, transparent);
}

.resource-toolbar {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  margin-bottom: 16px;
}

.resource-search {
  width: 260px;
}

.resource-filter {
  width: 170px;
}

.resource-alert {
  margin-bottom: 14px;
}

.resource-table {
  width: 100%;
  border-radius: var(--radius-md);
  overflow: hidden;
}

.resource-table :deep(.el-table__header-wrapper th.el-table__cell) {
  background: color-mix(in srgb, var(--module-accent) 6%, transparent);
}

.resource-table :deep(.operation-column .cell) {
  padding: 6px 8px;
  white-space: nowrap;
}

.row-actions {
  display: flex;
  flex-wrap: nowrap;
  gap: 4px 8px;
  align-items: center;
  justify-content: center;
  white-space: nowrap;
}

.row-actions :deep(.el-button) {
  height: auto;
  padding: 2px 0;
  margin: 0;
  white-space: nowrap;
}

.row-actions :deep(.el-dropdown) {
  flex-shrink: 0;
}

:global(.el-dropdown-menu__item.is-danger) {
  color: var(--danger);
}

.status-cell {
  display: inline-flex;
  align-items: center;
  gap: 8px;
}

.status-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: var(--text-tertiary);
}

.status-dot.is-waiting,
.status-dot.is-pending,
.status-dot.is-ordered,
.status-dot.is-unpaid,
.status-dot.is-draft {
  background: var(--warning-text);
}

.status-dot.is-active,
.status-dot.is-progress,
.status-dot.is-in-progress,
.status-dot.is-paid,
.status-dot.is-done,
.status-dot.is-published,
.status-dot.is-dispensed {
  background: var(--success);
}

.status-dot.is-cancelled,
.status-dot.is-disabled,
.status-dot.is-danger {
  background: var(--danger);
}

.status-dot.is-neutral {
  background: var(--brand);
}

.resource-pagination {
  display: flex;
  justify-content: flex-end;
  margin-top: 16px;
}

.resource-pagination :deep(.el-pager li.is-active) {
  background-color: var(--module-accent);
  border-color: var(--module-accent);
}

@media (max-width: 900px) {
  .resource-hero {
    flex-direction: column;
    align-items: flex-start;
  }

  .resource-search,
  .resource-filter {
    width: 100%;
  }
}
</style>
