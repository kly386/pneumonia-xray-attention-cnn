<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import {
  Coin,
  DataAnalysis,
  Refresh,
  TrendCharts,
  UserFilled,
} from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import * as echarts from 'echarts/core'
import { BarChart, LineChart, PieChart } from 'echarts/charts'
import {
  GridComponent,
  LegendComponent,
  TooltipComponent,
} from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'

import http from '@/api/http'
import { onPageTourRequest, startPageTour, startPageTourOnce } from '@/composables/usePageTour'
import { useTheme } from '@/composables/useTheme'

echarts.use([
  BarChart,
  LineChart,
  PieChart,
  TooltipComponent,
  LegendComponent,
  GridComponent,
  CanvasRenderer,
])

const { isDark } = useTheme()

const loading = ref(false)
const errorMessage = ref('')
const stats = ref(null)
const lastUpdated = ref('')

const trendRef = ref()
const workloadRef = ref()
const revenueRef = ref()

let trendChart = null
let workloadChart = null
let revenueChart = null
let removeTourListener = null

const outpatient = computed(() => stats.value?.outpatient || {})
const revenue = computed(() => stats.value?.revenue || {})
const exams = computed(() => stats.value?.exams || {})
const ai = computed(() => stats.value?.ai || {})
const reports = computed(() => stats.value?.reports || {})
const trend = computed(() => stats.value?.trend || [])
const workload = computed(() => stats.value?.workload || [])
const revenueByType = computed(() => revenue.value.by_type || [])

function cssVar(name, fallback = '') {
  const value = getComputedStyle(document.documentElement)
    .getPropertyValue(name)
    .trim()
  return value || fallback
}

function withAlpha(color, alpha) {
  if (!color) return color
  if (color.startsWith('#')) {
    const hex = color.slice(1)
    const full = hex.length === 3
      ? hex.split('').map((char) => char + char).join('')
      : hex
    if (full.length === 6) {
      const red = Number.parseInt(full.slice(0, 2), 16)
      const green = Number.parseInt(full.slice(2, 4), 16)
      const blue = Number.parseInt(full.slice(4, 6), 16)
      return `rgba(${red}, ${green}, ${blue}, ${alpha})`
    }
  }
  const rgb = color.match(/rgba?\(([^)]+)\)/)
  if (rgb) {
    const [red, green, blue] = rgb[1].split(',').map((part) => part.trim())
    return `rgba(${red}, ${green}, ${blue}, ${alpha})`
  }
  return color
}

const palette = computed(() => {
  void isDark.value
  return {
    text: cssVar('--text-secondary', '#475569'),
    axis: cssVar('--border-strong', 'rgba(100, 116, 139, 0.22)'),
    grid: cssVar('--border-color', 'rgba(100, 116, 139, 0.14)'),
    border: cssVar('--bg-page', '#f4f8fc'),
    tooltipBg: cssVar('--bg-elevated', '#ffffff'),
    tooltipBorder: cssVar('--border-strong', 'rgba(15, 39, 66, 0.12)'),
    tooltipText: cssVar('--text-primary', '#0f2742'),
    brand: cssVar('--brand', '#0891b2'),
    success: cssVar('--success', '#16a34a'),
    danger: cssVar('--danger', '#dc2626'),
    warning: cssVar('--warning-text', '#92400e'),
    tertiary: cssVar('--text-tertiary', '#64748b'),
  }
})

const tooltipStyle = computed(() => ({
  backgroundColor: palette.value.tooltipBg,
  borderColor: palette.value.tooltipBorder,
  borderWidth: 1,
  textStyle: {
    color: palette.value.tooltipText,
    fontSize: 13,
  },
}))

function formatPercent(value) {
  return `${(Number(value || 0) * 100).toFixed(1)}%`
}

function formatCurrency(value) {
  return `¥${Number(value || 0).toFixed(2)}`
}

function chartEmptyText(empty) {
  return empty ? '暂无可展示数据' : ''
}

function disposeCharts() {
  trendChart?.dispose()
  workloadChart?.dispose()
  revenueChart?.dispose()
  trendChart = null
  workloadChart = null
  revenueChart = null
}

function renderTrend() {
  if (!trendRef.value) return
  const colors = palette.value
  trendChart?.dispose()
  trendChart = echarts.init(trendRef.value)
  trendChart.setOption({
    backgroundColor: 'transparent',
    tooltip: { ...tooltipStyle.value, trigger: 'axis' },
    legend: {
      top: 0,
      right: 0,
      icon: 'roundRect',
      itemWidth: 12,
      itemHeight: 3,
      textStyle: { color: colors.text, fontSize: 13 },
    },
    grid: { top: 44, right: 20, bottom: 34, left: 46 },
    xAxis: {
      type: 'category',
      boundaryGap: false,
      data: trend.value.map((item) => item.date.slice(5)),
      axisLine: { lineStyle: { color: colors.axis } },
      axisTick: { show: false },
      axisLabel: { color: colors.text, fontSize: 12 },
    },
    yAxis: {
      type: 'value',
      minInterval: 1,
      axisLabel: { color: colors.text, fontSize: 12 },
      splitLine: { lineStyle: { color: colors.grid } },
    },
    series: [
      {
        name: '门诊量',
        type: 'line',
        smooth: true,
        symbol: 'circle',
        symbolSize: 6,
        data: trend.value.map((item) => item.registrations),
        itemStyle: { color: colors.brand },
        lineStyle: { width: 2, color: colors.brand },
        areaStyle: { color: withAlpha(colors.brand, 0.1) },
      },
      {
        name: 'AI 使用量',
        type: 'line',
        smooth: true,
        symbol: 'circle',
        symbolSize: 6,
        data: trend.value.map((item) => item.ai_total),
        itemStyle: { color: colors.success },
        lineStyle: { width: 2, color: colors.success },
        areaStyle: { color: withAlpha(colors.success, 0.08) },
      },
      {
        name: 'AI 阳性数',
        type: 'line',
        smooth: true,
        symbol: 'circle',
        symbolSize: 5,
        data: trend.value.map((item) => item.ai_positive),
        itemStyle: { color: colors.danger },
        lineStyle: { width: 2, color: colors.danger, type: 'dashed' },
      },
    ],
    animationDuration: 700,
  }, true)
}

function renderWorkload() {
  if (!workloadRef.value) return
  const colors = palette.value
  const names = workload.value.map((item) => item.department_name)
  workloadChart?.dispose()
  workloadChart = echarts.init(workloadRef.value)
  workloadChart.setOption({
    backgroundColor: 'transparent',
    tooltip: { ...tooltipStyle.value, trigger: 'axis', axisPointer: { type: 'shadow' } },
    legend: {
      top: 0,
      right: 0,
      icon: 'roundRect',
      itemWidth: 10,
      itemHeight: 6,
      textStyle: { color: colors.text, fontSize: 13 },
    },
    grid: { top: 44, right: 24, bottom: 30, left: 90 },
    xAxis: {
      type: 'value',
      axisLabel: { color: colors.text, fontSize: 12 },
      splitLine: { lineStyle: { color: colors.grid } },
    },
    yAxis: {
      type: 'category',
      data: names,
      axisLine: { lineStyle: { color: colors.axis } },
      axisTick: { show: false },
      axisLabel: { color: colors.text, fontSize: 12 },
    },
    series: [
      {
        name: '挂号',
        type: 'bar',
        stack: 'workload',
        data: workload.value.map((item) => item.registrations),
        itemStyle: { color: colors.brand, borderRadius: [4, 0, 0, 4] },
      },
      {
        name: '影像检查',
        type: 'bar',
        stack: 'workload',
        data: workload.value.map((item) => item.studies),
        itemStyle: { color: colors.warning },
      },
      {
        name: '检验结果',
        type: 'bar',
        stack: 'workload',
        data: workload.value.map((item) => item.lab_results),
        itemStyle: { color: colors.success, borderRadius: [0, 4, 4, 0] },
      },
    ],
    animationDuration: 700,
  }, true)
}

function renderRevenue() {
  if (!revenueRef.value) return
  const colors = palette.value
  const data = revenueByType.value
    .filter((item) => Number(item.paid) > 0)
    .map((item) => ({ name: item.label, value: item.paid }))
  revenueChart?.dispose()
  revenueChart = echarts.init(revenueRef.value)
  revenueChart.setOption({
    backgroundColor: 'transparent',
    tooltip: {
      ...tooltipStyle.value,
      trigger: 'item',
      formatter: (params) => `${params.name}<br/>¥${Number(params.value).toFixed(2)}（${params.percent}%）`,
    },
    legend: {
      bottom: 0,
      icon: 'circle',
      itemWidth: 8,
      itemHeight: 8,
      textStyle: { color: colors.text, fontSize: 13 },
    },
    series: [
      {
        name: '已缴收入构成',
        type: 'pie',
        radius: ['48%', '72%'],
        center: ['50%', '44%'],
        itemStyle: {
          borderColor: colors.border,
          borderWidth: 4,
          borderRadius: 6,
        },
        label: {
          color: colors.text,
          fontSize: 12,
          formatter: '{b}\n{d}%',
        },
        labelLine: { length: 10, length2: 8, lineStyle: { color: colors.axis } },
        data,
      },
    ],
    animationDuration: 700,
  }, true)
}

function renderAll() {
  renderTrend()
  renderWorkload()
  renderRevenue()
}

function resizeCharts() {
  trendChart?.resize()
  workloadChart?.resize()
  revenueChart?.resize()
}

async function loadStats(showMessage = false) {
  loading.value = true
  errorMessage.value = ''
  try {
    const { data } = await http.get('/stats/hospital')
    stats.value = data
    lastUpdated.value = new Intl.DateTimeFormat('zh-CN', {
      year: 'numeric',
      month: '2-digit',
      day: '2-digit',
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit',
      hour12: false,
    }).format(new Date())
    await nextTick()
    disposeCharts()
    renderAll()
    if (showMessage) ElMessage.success('统计看板已刷新')
  } catch (error) {
    errorMessage.value =
      error.userMessage || error.message || '统计数据加载失败，请稍后重试'
    ElMessage.error(errorMessage.value)
  } finally {
    loading.value = false
  }
}

watch(
  () => isDark.value,
  async () => {
    await nextTick()
    renderAll()
    resizeCharts()
  },
)

const STATS_TOUR_STEPS = [
  {
    element: '#tour-stats-hero',
    popover: {
      title: '统计看板',
      description: '汇总全院门诊、收入、检查、AI 使用与报告发布数据。',
    },
  },
  {
    element: '#tour-stats-kpis',
    popover: {
      title: '核心指标',
      description: '快速查看门诊量、已缴金额、AI 阳性率与 AI 采纳率。',
    },
  },
  {
    element: '#tour-stats-summary',
    popover: {
      title: '业务概况',
      description: '查看影像检查、检验结果和报告草稿/发布的实时数量。',
    },
  },
  {
    element: '#tour-stats-charts',
    popover: {
      title: '趋势与构成',
      description: '通过 7 日趋势、科室工作量和收入构成分析运营情况。',
    },
  },
]

onMounted(() => {
  loadStats()
  window.addEventListener('resize', resizeCharts)
  startPageTourOnce({
    storageKey: 'hasSeenTour_hospital_stats',
    isDark: isDark.value,
    delay: 900,
    steps: STATS_TOUR_STEPS,
  })
  removeTourListener = onPageTourRequest(() => {
    startPageTour({
      storageKey: 'hasSeenTour_hospital_stats',
      isDark: isDark.value,
      steps: STATS_TOUR_STEPS,
    })
  }, '/hospital-stats')
})

onBeforeUnmount(() => {
  window.removeEventListener('resize', resizeCharts)
  removeTourListener?.()
  disposeCharts()
})
</script>

<template>
  <main class="stats-page page-shell">
    <header id="tour-stats-hero" class="stats-heading">
      <div>
        <p class="page-eyebrow">HOSPITAL ANALYTICS</p>
        <h1 class="page-title">统计看板</h1>
        <p class="page-description">
          面向医院运营：门诊量、科室工作量、收入构成、检查阳性率与 AI 采纳率。
        </p>
      </div>
      <div class="stats-actions">
        <span class="updated-at">最近更新：{{ lastUpdated || '—' }}</span>
        <el-button :icon="Refresh" :loading="loading" @click="loadStats(true)">
          刷新数据
        </el-button>
      </div>
    </header>

    <div v-if="errorMessage && !loading" class="stats-error">
      <span>{{ errorMessage }}</span>
      <el-button size="small" @click="loadStats()">重新加载</el-button>
    </div>

    <section id="tour-stats-kpis" class="stats-kpis">
      <article class="kpi-card glass-panel">
        <span class="kpi-icon kpi-icon--brand"><el-icon><UserFilled /></el-icon></span>
        <div>
          <span>门诊总量</span>
          <strong>{{ outpatient.total || 0 }}</strong>
          <small>今日 {{ outpatient.today || 0 }} · 候诊 {{ outpatient.waiting || 0 }}</small>
        </div>
      </article>
      <article class="kpi-card glass-panel">
        <span class="kpi-icon kpi-icon--green"><el-icon><Coin /></el-icon></span>
        <div>
          <span>已缴收入</span>
          <strong>{{ formatCurrency(revenue.paid_amount) }}</strong>
          <small>未缴 {{ formatCurrency(revenue.unpaid_amount) }}</small>
        </div>
      </article>
      <article class="kpi-card glass-panel">
        <span class="kpi-icon kpi-icon--red"><el-icon><TrendCharts /></el-icon></span>
        <div>
          <span>检查阳性率</span>
          <strong>{{ formatPercent(ai.positive_rate) }}</strong>
          <small>{{ ai.positive || 0 }} / {{ ai.total || 0 }} 次 AI 筛查</small>
        </div>
      </article>
      <article class="kpi-card glass-panel">
        <span class="kpi-icon kpi-icon--blue"><el-icon><DataAnalysis /></el-icon></span>
        <div>
          <span>AI 采纳率</span>
          <strong>{{ formatPercent(ai.adoption_rate) }}</strong>
          <small>{{ ai.adopted || 0 }} / {{ ai.reports_with_ai || 0 }} 份已发布 AI 报告</small>
        </div>
      </article>
    </section>

    <section id="tour-stats-summary" class="stats-secondary">
      <span>影像检查：{{ exams.image_studies || 0 }} 例（已完成 {{ exams.image_done || 0 }}）</span>
      <span>检验结果：{{ exams.lab_results || 0 }} 条</span>
      <span>报告：{{ reports.total || 0 }} 份（草稿 {{ reports.draft || 0 }} · 已发布 {{ reports.published || 0 }}）</span>
    </section>

    <div id="tour-stats-charts" class="charts-grid">
      <section class="chart-card glass-panel">
        <header class="chart-header">
          <div>
            <p>7-DAY TREND</p>
            <h2>近 7 天运营趋势</h2>
          </div>
          <span>按东八区自然日统计</span>
        </header>
        <div ref="trendRef" class="chart-canvas"></div>
        <p v-if="!trend.length" class="chart-empty">{{ chartEmptyText(true) }}</p>
      </section>

      <section class="chart-card glass-panel">
        <header class="chart-header">
          <div>
            <p>DEPARTMENT WORKLOAD</p>
            <h2>科室工作量</h2>
          </div>
          <span>挂号 / 检查 / 检验</span>
        </header>
        <div ref="workloadRef" class="chart-canvas"></div>
        <p v-if="!workload.length" class="chart-empty">{{ chartEmptyText(true) }}</p>
      </section>

      <section class="chart-card glass-panel chart-card--wide">
        <header class="chart-header">
          <div>
            <p>REVENUE COMPOSITION</p>
            <h2>已缴收入构成</h2>
          </div>
          <span>挂号 / 检查 / 药品</span>
        </header>
        <div ref="revenueRef" class="chart-canvas chart-canvas--compact"></div>
        <p v-if="!revenueByType.length" class="chart-empty">{{ chartEmptyText(true) }}</p>
      </section>
    </div>
  </main>
</template>

<style scoped>
.stats-page {
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.stats-heading {
  display: flex;
  gap: 24px;
  align-items: flex-start;
  justify-content: space-between;
}

.stats-actions {
  display: flex;
  flex: 0 0 auto;
  gap: 12px;
  align-items: center;
}

.updated-at {
  color: var(--text-tertiary);
  font-family: var(--font-mono);
  font-size: 13px;
}

.stats-error {
  display: flex;
  gap: 14px;
  align-items: center;
  justify-content: space-between;
  padding: 11px 14px;
  color: var(--danger);
  font-size: 13px;
  background: color-mix(in srgb, var(--danger) 9%, transparent);
  border: 1px solid color-mix(in srgb, var(--danger) 24%, transparent);
  border-radius: 10px;
}

.stats-kpis {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 16px;
}

.kpi-card {
  display: flex;
  gap: 14px;
  align-items: center;
  padding: 20px;
}

.kpi-icon {
  display: grid;
  flex: 0 0 auto;
  width: 46px;
  height: 46px;
  border: 1px solid;
  border-radius: 13px;
  font-size: 21px;
  place-items: center;
}

.kpi-icon--brand,
.kpi-icon--blue {
  color: var(--brand);
  background: color-mix(in srgb, var(--brand) 10%, transparent);
  border-color: color-mix(in srgb, var(--brand) 20%, transparent);
}

.kpi-icon--green {
  color: var(--success);
  background: color-mix(in srgb, var(--success) 10%, transparent);
  border-color: color-mix(in srgb, var(--success) 20%, transparent);
}

.kpi-icon--red {
  color: var(--danger);
  background: color-mix(in srgb, var(--danger) 10%, transparent);
  border-color: color-mix(in srgb, var(--danger) 20%, transparent);
}

.kpi-card > div {
  display: flex;
  flex-direction: column;
  min-width: 0;
  line-height: 1.35;
}

.kpi-card span {
  color: var(--text-secondary);
  font-size: 14px;
}

.kpi-card strong {
  margin-top: 5px;
  color: var(--text-primary);
  font-size: 26px;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
  line-height: 1.1;
}

.kpi-card small {
  margin-top: 5px;
  overflow: hidden;
  color: var(--text-tertiary);
  font-size: 12px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.stats-secondary {
  display: flex;
  flex-wrap: wrap;
  gap: 10px 22px;
  padding: 12px 16px;
  color: var(--text-tertiary);
  font-size: 13px;
  background: color-mix(in srgb, var(--text-primary) 3%, transparent);
  border: 1px solid var(--border-color);
  border-radius: 12px;
}

.charts-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 18px;
}

.chart-card {
  position: relative;
  display: flex;
  flex-direction: column;
  min-width: 0;
  height: 330px;
  padding: 20px;
}

.chart-card--wide {
  grid-column: 1 / -1;
  height: 300px;
}

.chart-header {
  display: flex;
  flex: 0 0 auto;
  gap: 16px;
  align-items: flex-start;
  justify-content: space-between;
  padding-bottom: 14px;
  border-bottom: 1px solid var(--border-color);
}

.chart-header p {
  margin: 0 0 4px;
  color: var(--brand);
  font-family: var(--font-mono);
  font-size: 12px;
  letter-spacing: 0.12em;
}

.chart-header h2 {
  margin: 0;
  color: var(--text-primary);
  font-size: 19px;
  font-weight: 650;
}

.chart-header > span {
  color: var(--text-tertiary);
  font-size: 12px;
}

.chart-canvas {
  flex: 1;
  width: 100%;
  min-height: 0;
  height: 240px;
  margin-top: 8px;
}

.chart-canvas--compact {
  height: 200px;
}

.chart-empty {
  position: absolute;
  inset: 80px 20px 20px;
  display: grid;
  margin: 0;
  color: var(--text-tertiary);
  font-size: 13px;
  background: color-mix(in srgb, var(--bg-card) 40%, transparent);
  place-items: center;
  pointer-events: none;
}

@media (max-width: 1150px) {
  .stats-kpis {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .charts-grid {
    grid-template-columns: 1fr;
  }

  .chart-card--wide {
    grid-column: auto;
  }
}

@media (max-width: 760px) {
  .stats-heading {
    flex-direction: column;
  }

  .stats-actions {
    width: 100%;
    justify-content: space-between;
  }

  .stats-kpis {
    grid-template-columns: 1fr;
  }

  .stats-secondary {
    flex-direction: column;
  }

  .chart-card {
    height: 360px;
  }
}
</style>
