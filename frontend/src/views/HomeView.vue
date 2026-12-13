<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import {
  ArrowRight,
  Box,
  Coin,
  Cpu,
  DocumentChecked,
  Files,
  FirstAidKit,
  Monitor,
  OfficeBuilding,
  User,
} from '@element-plus/icons-vue'

import http from '@/api/http'
import { useUserStore } from '@/stores/user'

const router = useRouter()
const userStore = useUserStore()
const role = computed(() => userStore.role || 'DOCTOR')
const isDoctor = computed(() => role.value === 'DOCTOR')
const isAdmin = computed(() => role.value === 'ADMIN')

const welcomeTitle = computed(() =>
  isDoctor.value ? `早上好，${userStore.displayName}` : `欢迎回来，${userStore.displayName}`,
)
const departmentName = computed(
  () => userStore.user?.department || userStore.doctorAffiliation.split(' · ')[0] || '呼吸内科',
)
const description = computed(() =>
  isDoctor.value
    ? '这里只展示你自己的门诊待办：先接诊候诊患者，再写病历、开处方。'
    : '从工作台快速进入各业务模块，AI 辅助筛查作为影像科检查环节的智能模块。',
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

const quickLinks = computed(() => {
  if (isDoctor.value) {
    return [
      { label: '我的候诊队列', caption: '接诊、写病历、开方', path: '/registrations', icon: Files },
      { label: 'AI 辅助筛查', caption: '胸片上传与结果查看', path: '/workspace', icon: Monitor },
      { label: '筛查历史', caption: '既往 AI 结果', path: '/history', icon: Cpu },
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

onMounted(loadTodos)
</script>

<template>
  <main class="home-page page-shell">
    <header class="home-hero">
      <h1 class="home-greeting">{{ welcomeTitle }}</h1>
      <p class="page-description">{{ description }}</p>
      <div class="home-identity">
        <span class="home-role">角色: {{ roleLabel }} | 科室: {{ departmentName }}</span>
      </div>
    </header>

    <section class="home-kpis">
      <div v-for="item in todos" :key="item.key" class="kpi-card glass-panel">
        <span class="kpi-card__label">{{ item.label }}</span>
        <strong class="kpi-card__value" :class="item.tone">{{ item.value }}</strong>
        <small class="kpi-card__hint">{{ item.hint }}</small>
      </div>
    </section>

    <section class="home-links">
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

    <section class="home-note glass-panel--soft">
      <strong>使用说明</strong>
      <p>
        医生登录后只看自己的门诊待办；收费、药房和用户管理由对应角色进入。
        AI 辅助筛查结果仅作辅助参考，不替代执业医师的综合判断。
      </p>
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
  padding: 4px 10px;
  color: var(--brand);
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
  color: var(--text-primary);
  font-size: 15px;
  font-weight: 700;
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

.home-note {
  padding: 16px 18px;
  color: var(--text-secondary);
  font-size: 12px;
  line-height: 1.7;
}

.home-note strong {
  color: var(--text-primary);
}

.home-note p {
  margin: 6px 0 0;
}
</style>
