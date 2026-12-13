<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import {
  ArrowRight,
  Box,
  Coin,
  Cpu,
  DataAnalysis,
  DocumentChecked,
  Files,
  Finished,
  FirstAidKit,
  Monitor,
  Notebook,
  OfficeBuilding,
  Setting,
  User,
} from '@element-plus/icons-vue'

import http from '@/api/http'
import { onPageTourRequest, startPageTour, startPageTourOnce } from '@/composables/usePageTour'
import { useTheme } from '@/composables/useTheme'
import { useUserStore } from '@/stores/user'

const router = useRouter()
const userStore = useUserStore()
const { isDark } = useTheme()
const role = computed(() => userStore.role || 'DOCTOR')
const isDoctor = computed(() => role.value === 'DOCTOR')
const isAdmin = computed(() => role.value === 'ADMIN')

const welcomeTitle = computed(() =>
  isDoctor.value ? `早上好，${userStore.displayName}` : `欢迎回来，${userStore.displayName}`,
)
const departmentName = computed(
  () => userStore.user?.department || userStore.doctorAffiliation.split(' · ')[0] || '呼吸内科',
)

const todos = ref([
  { key: 'waiting', label: '我的待接诊', value: 0, hint: '名下候诊患者', tone: 'is-waiting' },
  { key: 'in_progress', label: '我的接诊中', value: 0, hint: '正在处理的患者', tone: 'is-success' },
  { key: 'pending_record', label: '待写病历 / 待开处方', value: 0, hint: '已完成接诊但未归档', tone: 'is-waiting' },
  { key: 'done_today', label: '今日已完成', value: 0, hint: '今天看诊完成总数', tone: 'is-brand' },
])

const roleLabel = computed(
  () =>
    ({
      ADMIN: '管理员',
      DOCTOR: '医生',
      TECHNICIAN: '技师',
      PHARMACIST: '药师',
      CASHIER: '收费员',
    })[role.value] || '账号',
)

const ROLE_ICONS = {
  ADMIN: Setting,
  DOCTOR: FirstAidKit,
  TECHNICIAN: Cpu,
  PHARMACIST: Box,
  CASHIER: Coin,
}

const roleIcon = computed(() => ROLE_ICONS[role.value] || User)

const quickLinks = computed(() => {
  if (isDoctor.value) {
    return [
      { label: '我的候诊队列', caption: '接诊、写病历、开方', path: '/registrations', icon: Files },
      { label: 'AI 辅助筛查', caption: '胸片上传与结果查看', path: '/workspace', icon: Monitor },
      { label: '筛查历史', caption: '既往 AI 结果', path: '/history', icon: Cpu },
      { label: '检验检查', caption: '录入与查看检验结果', path: '/lab-results', icon: Notebook },
      { label: '报告中心', caption: '草稿审核与报告发布', path: '/reports', icon: Finished },
    ]
  }
  if (isAdmin.value) {
    return [
      { label: '患者管理', caption: '脱敏患者主索引', path: '/patients', icon: User },
      { label: '挂号管理', caption: '门诊流程与待办', path: '/registrations', icon: Files },
      { label: '收费管理', caption: '账单与缴费流水', path: '/bills', icon: Coin },
      { label: '药房管理', caption: '库存与发药', path: '/drugs', icon: Box },
      { label: '用户管理', caption: '角色与账号', path: '/users', icon: User },
      { label: '科室管理', caption: '全院科室目录', path: '/departments', icon: OfficeBuilding },
      { label: '统计看板', caption: '全院运营与 AI 指标', path: '/hospital-stats', icon: DataAnalysis },
      { label: '检验检查', caption: '录入与查看检验结果', path: '/lab-results', icon: Notebook },
      { label: '报告中心', caption: '草稿审核与报告发布', path: '/reports', icon: Finished },
    ]
  }
  if (role.value === 'CASHIER') {
    return [{ label: '收费管理', caption: '账单与缴费流水', path: '/bills', icon: Coin }]
  }
  if (role.value === 'PHARMACIST') {
    return [
      { label: '处方发药', caption: '按医生处方发药', path: '/prescriptions', icon: DocumentChecked },
      { label: '药房管理', caption: '药品目录与库存', path: '/drugs', icon: Box },
    ]
  }
  if (role.value === 'TECHNICIAN') {
    return [
      { label: '影像检查', caption: '登记、上传与 AI 结果', path: '/studies', icon: FirstAidKit },
      { label: 'AI 辅助筛查', caption: '影像上传与 AI 分析', path: '/workspace', icon: Monitor },
      { label: '检验检查', caption: '录入与查看检验结果', path: '/lab-results', icon: Notebook },
      { label: '报告中心', caption: '查看报告与 AI 结论', path: '/reports', icon: Finished },
    ]
  }
  return [
    { label: 'AI 辅助筛查', caption: '影像上传与 AI 分析', path: '/workspace', icon: Monitor },
    { label: '筛查历史', caption: '既往 AI 结果', path: '/history', icon: Cpu },
  ]
})

async function loadTodos() {
  try {
    const { data } = await http.get('/registrations/my-summary', {
      params: { all: isAdmin.value },
    })
    todos.value = todos.value.map((item) => ({
      ...item,
      label: isAdmin.value
        ? ({
            waiting: '全院候诊',
            in_progress: '全院接诊中',
            pending_record: '待归档病历',
            done_today: '今日完成',
          })[item.key]
        : item.label,
      hint: isAdmin.value ? '全院口径' : item.hint,
      value: Number(data?.[item.key] || 0),
    }))
  } catch {
    // 统计失败时保留 0 值，不影响快捷入口。
  }
}

const HOME_TOUR_STEPS = [
  {
    element: '#tour-home-hero',
    popover: {
      title: '工作台首页',
      description: '这里显示当前账号的角色、科室与今日问候，所有操作都从工作台开始。',
    },
  },
  {
    element: '#tour-home-kpis',
    popover: {
      title: '个人待办',
      description: '快速查看待接诊、接诊中、待写病历和今日完成数量。',
    },
  },
  {
    element: '#tour-home-links',
    popover: {
      title: '快速进入',
      description: '按当前角色展示常用模块入口，点击卡片即可直接进入。',
    },
  },
]

let removeTourListener = null

onMounted(() => {
  loadTodos()
  startPageTourOnce({
    storageKey: 'hasSeenTour_home',
    isDark: isDark.value,
    delay: 700,
    steps: HOME_TOUR_STEPS,
  })
  removeTourListener = onPageTourRequest(() => {
    startPageTour({
      storageKey: 'hasSeenTour_home',
      isDark: isDark.value,
      steps: HOME_TOUR_STEPS,
    })
  }, '/home')
})

onBeforeUnmount(() => {
  removeTourListener?.()
})
</script>

<template>
  <main class="home-page page-shell">
    <header id="tour-home-hero" class="home-hero">
      <h1 class="home-greeting">{{ welcomeTitle }}</h1>
      <div class="home-identity">
        <span class="home-role">
          <el-icon><component :is="roleIcon" /></el-icon>
          <span>角色: {{ roleLabel }} | 科室: {{ departmentName }}</span>
        </span>
      </div>
    </header>

    <section id="tour-home-kpis" class="home-kpis">
      <div v-for="item in todos" :key="item.key" class="kpi-card glass-panel">
        <span class="kpi-card__label">{{ item.label }}</span>
        <strong class="kpi-card__value" :class="item.tone">{{ item.value }}</strong>
        <small class="kpi-card__hint">{{ item.hint }}</small>
      </div>
    </section>

    <section id="tour-home-links" class="home-links">
      <div class="section-heading">快速进入</div>
      <div class="home-links__grid">
        <button
          v-for="link in quickLinks"
          :key="link.path"
          type="button"
          class="home-link glass-panel"
          @click="router.push(link.path)"
        >
          <span class="home-link__icon">
            <el-icon><component :is="link.icon" /></el-icon>
          </span>
          <span class="home-link__copy">
            <strong>{{ link.label }}</strong>
            <small>{{ link.caption }}</small>
          </span>
          <el-icon class="home-link__arrow"><ArrowRight /></el-icon>
        </button>
      </div>
    </section>
  </main>
</template>

<style scoped>
.home-page {
  display: flex;
  flex-direction: column;
  gap: 22px;
}

.home-hero {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 20px 22px;
  overflow: hidden;
  background:
    radial-gradient(circle at 0% 0%, color-mix(in srgb, var(--brand) 14%, transparent), transparent 48%),
    linear-gradient(120deg, color-mix(in srgb, var(--brand) 6%, transparent), transparent 70%);
  border: 1px solid color-mix(in srgb, var(--brand) 22%, var(--border-color));
  border-left: 4px solid var(--brand);
  border-radius: var(--radius-lg);
}

.home-greeting {
  margin: 0;
  color: var(--text-primary);
  font-size: 24px;
  font-weight: 700;
  line-height: 1.35;
}

.home-identity {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  margin-top: 14px;
  color: var(--text-tertiary);
  font-size: 12px;
}

.home-role {
  display: inline-flex;
  gap: 7px;
  align-items: center;
  padding: 4px 10px;
  color: var(--brand);
  font-weight: 600;
  background: color-mix(in srgb, var(--brand) 10%, transparent);
  border: 1px solid color-mix(in srgb, var(--brand) 24%, transparent);
  border-radius: var(--radius-pill);
}

.home-kpis {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
  gap: 14px;
}

.kpi-card {
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding: 18px 20px;
  border-top: 2px solid color-mix(in srgb, var(--brand) 32%, transparent);
}

.kpi-card__label {
  color: var(--text-tertiary);
  font-size: 12px;
}

.kpi-card__value {
  color: var(--text-primary);
  font-size: 26px;
  font-variant-numeric: tabular-nums;
}

.kpi-card__value.is-waiting {
  color: var(--warning-text, var(--brand));
}

.kpi-card__value.is-success {
  color: var(--success, var(--brand));
}

.kpi-card__value.is-brand {
  color: var(--brand);
}

.kpi-card__hint {
  color: var(--text-tertiary);
  font-size: 11px;
}

.home-links {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.section-heading {
  display: flex;
  gap: 8px;
  align-items: center;
  color: var(--text-primary);
  font-size: 15px;
  font-weight: 700;
}

.section-heading::before {
  width: 4px;
  height: 16px;
  content: '';
  background: var(--brand);
  border-radius: var(--radius-pill);
}

.home-links__grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
  gap: 14px;
}

.home-link {
  display: flex;
  gap: 12px;
  align-items: center;
  width: 100%;
  padding: 16px;
  text-align: left;
  cursor: pointer;
  transition: transform var(--transition-fast);
}

.home-link:hover {
  border-color: color-mix(in srgb, var(--brand) 38%, transparent);
  transform: translateY(-2px);
}

.home-link__icon {
  display: grid;
  flex: 0 0 auto;
  width: 36px;
  height: 36px;
  color: var(--brand);
  place-items: center;
  background: color-mix(in srgb, var(--brand) 12%, transparent);
  border-radius: 10px;
}

.home-link__copy {
  display: flex;
  flex: 1;
  flex-direction: column;
  gap: 4px;
}

.home-link__copy strong {
  color: var(--text-primary);
  font-size: 14px;
}

.home-link__copy small {
  color: var(--text-tertiary);
  font-size: 11px;
}

.home-link__arrow {
  color: var(--text-tertiary);
}
</style>
