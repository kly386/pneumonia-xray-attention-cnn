<script setup>
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter, RouterLink, RouterView } from 'vue-router'
import {
  Avatar,
  Box,
  Clock,
  Coin,
  Cpu,
  DataAnalysis,
  Document,
  DocumentChecked,
  EditPen,
  Expand,
  Files,
  Finished,
  FirstAidKit,
  HomeFilled,
  Monitor,
  Notebook,
  Moon,
  OfficeBuilding,
  Reading,
  Setting,
  Sunny,
  SwitchButton,
  Tickets,
  TrendCharts,
  User,
} from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'

import http from '@/api/http'
import AppDisclaimer from '@/components/AppDisclaimer.vue'
import { requestPageTour } from '@/composables/usePageTour'
import { useTheme } from '@/composables/useTheme'
import { useSystemStore } from '@/stores/system'
import { useUserStore } from '@/stores/user'

const route = useRoute()
const router = useRouter()
const userStore = useUserStore()
const systemStore = useSystemStore()
const { isDark, toggleTheme } = useTheme()

const roleTheme = computed(() => {
  const themes = {
    ADMIN: 'role-admin',
    DOCTOR: 'role-doctor',
    TECHNICIAN: 'role-technician',
    PHARMACIST: 'role-pharmacist',
    CASHIER: 'role-cashier',
  }
  return themes[userStore.role] || 'role-default'
})

onMounted(() => {
  systemStore.loadSystemConfig()
})
const sidebarCollapsed = ref(false)

function collapseSidebar() {
  sidebarCollapsed.value = true
}

function expandSidebar() {
  sidebarCollapsed.value = false
}

const profileVisible = ref(false)
const profileSaving = ref(false)


const profileForm = reactive({
  full_name: '',
  title: '',
  department: '',
  hospital: '',
  license_no: '',
  phone: '',
})

function openProfile() {
  const user = userStore.user || {}
  profileForm.full_name = user.full_name || ''
  profileForm.title = user.title || ''
  profileForm.department = user.department || ''
  profileForm.hospital = user.hospital || ''
  profileForm.license_no = user.license_no || ''
  profileForm.phone = user.phone || ''
  profileVisible.value = true
}

async function saveProfile() {
  if (profileSaving.value) return

  profileSaving.value = true

  try {
    const { data } = await http.patch('/auth/me', {
      full_name: profileForm.full_name.trim() || null,
      title: profileForm.title.trim() || null,
      department: profileForm.department.trim() || null,
      hospital: profileForm.hospital.trim() || null,
      license_no: profileForm.license_no.trim() || null,
      phone: profileForm.phone.trim() || null,
    })

    userStore.updateUser(data)
    profileVisible.value = false
    ElMessage.success('个人信息已保存')
  } catch (error) {
    ElMessage.error(error.userMessage || error.message || '保存失败，请稍后重试')
  } finally {
    profileSaving.value = false
  }
}

const allNavGroups = [
  {
    label: '概览',
    items: [
      {
        label: '工作台首页',
        caption: '按角色展示工作待办',
        path: '/home',
        icon: HomeFilled,
      },
      {
        label: '数据看板',
        caption: '筛查统计与趋势',
        path: '/dashboard',
        icon: TrendCharts,
      },
      {
        label: '统计看板',
        caption: '门诊、收入与 AI 采纳率',
        path: '/hospital-stats',
        icon: DataAnalysis,
        roles: ['ADMIN'],
      },
    ],
  },
  {
    label: '门诊业务',
    items: [
      {
        label: '挂号管理',
        caption: '门诊挂号与接诊',
        path: '/registrations',
        icon: Files,
        roles: ['ADMIN', 'DOCTOR'],
      },
      {
        label: '患者管理',
        caption: '脱敏患者主索引',
        path: '/patients',
        icon: User,
        roles: ['ADMIN', 'DOCTOR'],
      },
      {
        label: '病历管理',
        caption: '电子病历书写与归档',
        path: '/records',
        icon: Document,
        roles: ['ADMIN', 'DOCTOR'],
      },
      {
        label: '检查申请',
        caption: '影像 / 检验申请单',
        path: '/exam-orders',
        icon: Tickets,
        roles: ['ADMIN', 'DOCTOR'],
      },
      {
        label: '影像检查',
        caption: '技师登记、上传与 AI 结果',
        path: '/studies',
        icon: FirstAidKit,
        roles: ['ADMIN', 'DOCTOR', 'TECHNICIAN'],
      },
      {
        label: '检验检查',
        caption: '检验申请与结果录入',
        path: '/lab-results',
        icon: Notebook,
        roles: ['ADMIN', 'DOCTOR', 'TECHNICIAN'],
      },
      {
        label: '报告中心',
        caption: '报告复核、发布与 AI 采纳',
        path: '/reports',
        icon: Finished,
        roles: ['ADMIN', 'DOCTOR', 'TECHNICIAN'],
      },
      {
        label: '收费管理',
        caption: '账单与缴费流水',
        path: '/bills',
        icon: Coin,
        roles: ['ADMIN', 'CASHIER'],
      },
      {
        label: '药房管理',
        caption: '药品目录与库存',
        path: '/drugs',
        icon: Box,
        roles: ['ADMIN', 'PHARMACIST'],
      },
      {
        label: '处方发药',
        caption: '按医生处方发药',
        path: '/prescriptions',
        icon: DocumentChecked,
        roles: ['ADMIN', 'PHARMACIST'],
      },
    ],
  },
  {
    label: 'AI 辅助',
    items: [
      {
        label: '辅助筛查',
        caption: '影像上传与 AI 分析',
        path: '/workspace',
        icon: Monitor,
      },
      {
        label: '历史记录',
        caption: '查看既往筛查结果',
        path: '/history',
        icon: Clock,
      },
      {
        label: '全息人体',
        caption: '肺部互动科普',
        path: '/holo-body',
        icon: Avatar,
      },
    ],
  },
  {
    label: '系统设置',
    items: [
      {
        label: '模型信息',
        caption: '指标与实验结论',
        path: '/model-info',
        icon: Cpu,
      },
      {
        label: '系统设置',
        caption: '角色与字典只读展示',
        path: '/settings',
        icon: Setting,
        roles: ['ADMIN'],
      },
      {
        label: '用户管理',
        caption: '角色与账号启停',
        path: '/users',
        icon: User,
        roles: ['ADMIN'],
      },
      {
        label: '科室管理',
        caption: '全院科室目录',
        path: '/departments',
        icon: OfficeBuilding,
        roles: ['ADMIN'],
      },
      {
        label: '新手教程',
        caption: '查看当前页面的操作引导',
        icon: Reading,
        action: 'tour',
      },
    ],
  },
]

const navGroups = computed(() =>
  allNavGroups
    .map((group) => ({
      ...group,
      items: group.items.filter(
        (item) => !item.roles || item.roles.includes(userStore.role),
      ),
    }))
    .filter((group) => group.items.length > 0),
)

const navItems = computed(() =>
  navGroups.value.flatMap((group) => group.items).filter((item) => item.path && !item.disabled),
)

const userInitial = computed(() => userStore.displayName.slice(0, 1).toUpperCase())

// 面包屑由路由 meta 生成，所有挂在 AppLayout 下的子页面自动复用。
const breadcrumbItems = computed(() => {
  const items = [{ title: '首页', path: '/home' }]

  route.matched.forEach((record) => {
    const group = record.meta?.group
    const title = record.meta?.title

    if (group && !items.some((item) => item.title === group)) {
      items.push({ title: group })
    }
    if (
      title &&
      title !== '首页' &&
      !items.some((item) => item.title === title)
    ) {
      items.push({ title })
    }
  })

  return items.map((item, index) => ({
    ...item,
    path: index === items.length - 1 ? null : item.path,
  }))
})

function logout() {
  userStore.clearSession()
  ElMessage.success('已安全退出')
  router.replace({ name: 'login' })
}

function onUserCommand(command) {
  if (command === 'theme') {
    toggleTheme()
    return
  }
  if (command === 'logout') {
    logout()
  }
}
</script>

<template>
  <div class="app-layout" :class="[roleTheme, { 'is-sidebar-collapsed': sidebarCollapsed }]">
    <aside class="layout-sidebar glass-panel">
      <RouterLink class="brand" to="/home" aria-label="返回工作台首页">
        <span class="brand__mark">
          <span class="brand__pulse"></span>
        </span>
        <span class="brand__text">
          <strong>PNEUMO·AI</strong>
          <small>智慧医院管理系统</small>
        </span>
      </RouterLink>

      <template v-for="group in navGroups" :key="group.label">
        <div class="sidebar-section-label">{{ group.label }}</div>
        <nav class="sidebar-nav" aria-label="主导航">
          <template v-for="item in group.items" :key="item.label">
            <RouterLink
              v-if="item.path && !item.disabled"
              :to="item.path"
              class="nav-item"
              active-class="is-active"
              @click="collapseSidebar"
            >
              <span class="nav-item__icon">
                <el-icon><component :is="item.icon" /></el-icon>
              </span>
              <span class="nav-item__copy">
                <strong>{{ item.label }}</strong>
                <small>{{ item.caption }}</small>
              </span>
            </RouterLink>

            <button
              v-else-if="item.action === 'tour'"
              class="nav-item nav-action"
              type="button"
              @click="requestPageTour"
            >
              <span class="nav-item__icon">
                <el-icon><component :is="item.icon" /></el-icon>
              </span>
              <span class="nav-item__copy">
                <strong>{{ item.label }}</strong>
                <small>{{ item.caption }}</small>
              </span>
            </button>
          </template>
        </nav>
      </template>

      <div class="sidebar-spacer"></div>

      <div class="sidebar-status">
        <span class="status-dot"></span>
        <div>
          <strong>AI 服务在线</strong>
          <small>ResNet50 · ONNX FP32</small>
        </div>
      </div>

      <div class="sidebar-user">
        <button
          class="user-profile-button"
          type="button"
          title="填写 / 编辑个人信息"
          @click="openProfile"
        >
          <span class="user-avatar">{{ userInitial }}</span>
          <div class="user-copy">
            <strong>{{ userStore.displayName }}</strong>
            <small :title="userStore.doctorAffiliation">{{ userStore.doctorTitle }}</small>
          </div>
        </button>
      </div>
    </aside>

    <section class="layout-main">
      <header class="layout-topbar">
        <div class="topbar-left">
          <button
            v-if="sidebarCollapsed"
            class="sidebar-toggle"
            type="button"
            title="展开导航栏"
            aria-label="展开导航栏"
            @click="expandSidebar"
          >
            <el-icon><Expand /></el-icon>
          </button>
          <div class="topbar-heading">
            <el-breadcrumb class="layout-breadcrumb" separator="/">
              <el-breadcrumb-item
                v-for="(item, index) in breadcrumbItems"
                :key="`${item.title}-${index}`"
              >
                <RouterLink v-if="item.path" :to="item.path">
                  {{ item.title }}
                </RouterLink>
                <span v-else>{{ item.title }}</span>
              </el-breadcrumb-item>
            </el-breadcrumb>
          </div>
        </div>

        <div class="topbar-actions">
          <span v-if="systemStore.isDemoDataMode" class="data-mode-chip">
            <span class="data-mode-chip__dot"></span>
            示例数据模式
          </span>
          <el-dropdown trigger="click" placement="bottom-end" @command="onUserCommand">
            <button class="topbar-user" type="button" aria-label="打开用户菜单">
              <span class="user-avatar user-avatar--small">{{ userInitial }}</span>
              <span class="topbar-user__name">{{ userStore.displayName }}</span>
            </button>
            <template #dropdown>
              <el-dropdown-menu class="user-dropdown-menu">
                <el-dropdown-item command="theme">
                  <el-icon><Sunny v-if="isDark" /><Moon v-else /></el-icon>
                  {{ isDark ? '切换亮色模式' : '切换深色模式' }}
                </el-dropdown-item>
                <el-dropdown-item command="logout" divided>
                  <el-icon><SwitchButton /></el-icon>
                  退出登录
                </el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
        </div>
      </header>

      <nav class="mobile-nav" aria-label="移动端主导航">
        <RouterLink
          v-for="item in navItems"
          :key="item.path"
          :to="item.path"
          class="mobile-nav__item"
          active-class="is-active"
        >
          <el-icon><component :is="item.icon" /></el-icon>
          <span>{{ item.label }}</span>
        </RouterLink>
      </nav>

      <main class="layout-content">
        <RouterView v-slot="{ Component, route: childRoute }">
          <Transition name="page" mode="out-in">
            <KeepAlive include="WorkspaceView">
              <component :is="Component" :key="childRoute.fullPath" />
            </KeepAlive>
          </Transition>
        </RouterView>
      </main>

      <footer class="layout-footer">
        <AppDisclaimer compact />
        <p class="footer-meta">
          © 2026 PNEUMO·AI · 智慧医院管理系统 · 模型结果仅供辅助筛查参考
        </p>
      </footer>
    </section>

    <el-dialog
      v-model="profileVisible"
      title="医生个人信息"
      width="min(640px, 92vw)"
      class="profile-dialog"
      append-to-body
    >
      <div class="profile-form">
        <div class="profile-identity">
          <span class="user-avatar">{{ userInitial }}</span>
          <div class="profile-identity__copy">
            <strong>{{ userStore.displayName }}</strong>
            <small>
              登录账号 {{ userStore.user?.username || '—' }}
              <template v-if="userStore.user?.id"> · ID {{ userStore.user.id }}</template>
            </small>
            <small>{{ userStore.doctorAffiliation || '尚未填写执业医院与科室' }}</small>
          </div>
        </div>

        <p class="profile-hint">
          <el-icon><EditPen /></el-icon>
          以下资料由你自行填写，保存后将持久存储到系统数据库，并显示在左侧账号区域。
        </p>

        <div class="profile-grid">
          <label class="profile-field">
            <span>真实姓名</span>
            <el-input
              v-model="profileForm.full_name"
              size="large"
              placeholder="请输入姓名"
            />
          </label>
          <label class="profile-field">
            <span>职称 / 执业资质</span>
            <el-input
              v-model="profileForm.title"
              size="large"
              placeholder="如：主治医师"
            />
          </label>
          <label class="profile-field">
            <span>科室</span>
            <el-input
              v-model="profileForm.department"
              size="large"
              placeholder="如：呼吸内科"
            />
          </label>
          <label class="profile-field">
            <span>执业医院</span>
            <el-input
              v-model="profileForm.hospital"
              size="large"
              placeholder="请输入医院名称"
            />
          </label>
          <label class="profile-field">
            <span>执业证书编号</span>
            <el-input
              v-model="profileForm.license_no"
              size="large"
              placeholder="请输入证书编号"
            />
          </label>
          <label class="profile-field">
            <span>联系电话（选填）</span>
            <el-input
              v-model="profileForm.phone"
              size="large"
              placeholder="请输入联系电话"
            />
          </label>
        </div>
      </div>

      <template #footer>
        <el-button size="large" @click="profileVisible = false">取消</el-button>
        <el-button
          type="primary"
          size="large"
          :loading="profileSaving"
          @click="saveProfile"
        >
          保存个人信息
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>
<style scoped>
.app-layout {
  display: grid;
  grid-template-columns: 252px minmax(0, 1fr);
  height: 100vh;
  min-height: 0;
  padding: 18px;
  gap: 0;
  overflow: hidden;
}

.role-doctor {
  --brand: #0e7490;
}

.role-admin {
  --brand: #6d28d9;
}

.role-technician {
  --brand: #1d4ed8;
}

.role-pharmacist {
  --brand: #be185d;
}

.role-cashier {
  --brand: #b45309;
}

html.dark .role-doctor {
  --brand: #22d3ee;
}

html.dark .role-admin {
  --brand: #a78bfa;
}

html.dark .role-technician {
  --brand: #60a5fa;
}

html.dark .role-pharmacist {
  --brand: #f472b6;
}

html.dark .role-cashier {
  --brand: #fbbf24;
}

.layout-sidebar {
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 0;
  padding: 22px 16px 16px;
  overflow-y: auto;
  overscroll-behavior: contain;
  scrollbar-width: thin;
}

.brand {
  display: flex;
  gap: 12px;
  align-items: center;
  padding: 0 8px 24px;
  border-bottom: 1px solid var(--border-color);
}

.brand__mark {
  position: relative;
  display: grid;
  width: 42px;
  height: 42px;
  overflow: hidden;
  place-items: center;
  background: linear-gradient(
    145deg,
    color-mix(in srgb, var(--brand) 24%, transparent),
    color-mix(in srgb, var(--brand) 10%, transparent)
  );
  border: 1px solid color-mix(in srgb, var(--brand) 34%, transparent);
  border-radius: 13px;
  box-shadow: inset 0 0 18px color-mix(in srgb, var(--brand) 14%, transparent);
}

.brand__mark::before,
.brand__mark::after {
  position: absolute;
  content: '';
  background: var(--brand);
  border-radius: 2px;
  box-shadow: 0 0 10px color-mix(in srgb, var(--brand) 70%, transparent);
}

.brand__mark::before {
  width: 18px;
  height: 2px;
}

.brand__mark::after {
  width: 2px;
  height: 18px;
}

.brand__pulse {
  position: absolute;
  width: 28px;
  height: 1px;
  background: color-mix(in srgb, var(--brand) 26%, transparent);
  transform: rotate(-32deg);
}

.brand__text {
  display: flex;
  flex-direction: column;
  line-height: 1.2;
}

.brand__text strong {
  color: var(--color-text);
  font-size: 17px;
  letter-spacing: 0.06em;
}

.brand__text small {
  margin-top: 5px;
  color: var(--color-text-soft);
  font-size: 12px;
  font-weight: 500;
}

.sidebar-section-label {
  padding: 24px 10px 10px;
  color: var(--color-text-soft);
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.18em;
}

.sidebar-nav {
  display: flex;
  flex-direction: column;
  gap: 7px;
}

.nav-item {
  display: flex;
  gap: 12px;
  align-items: center;
  padding: 11px 10px;
  color: var(--color-text-soft);
  border: 1px solid transparent;
  border-radius: 13px;
  transition:
    color var(--transition-fast),
    background var(--transition-fast),
    border-color var(--transition-fast),
    transform var(--transition-fast);
}

.nav-item:hover {
  color: var(--text-primary);
  background: var(--surface-hover);
  transform: translateX(2px);
}

.nav-item.is-active {
  color: var(--text-primary);
  background:
    linear-gradient(
      90deg,
      color-mix(in srgb, var(--brand) 16%, transparent),
      color-mix(in srgb, var(--brand) 5%, transparent)
    );
  border-color: color-mix(in srgb, var(--brand) 24%, transparent);
  box-shadow: inset 3px 0 0 var(--brand);
}

.nav-item__icon {
  display: grid;
  flex: 0 0 auto;
  width: 32px;
  height: 32px;
  color: var(--color-text-soft);
  place-items: center;
  background: color-mix(in srgb, var(--text-secondary) 14%, transparent);
  border-radius: 10px;
  font-size: 18px;
}

.nav-item.is-active .nav-item__icon {
  color: var(--brand);
  background: color-mix(in srgb, var(--brand) 14%, transparent);
}

.nav-item__copy {
  display: flex;
  flex-direction: column;
  min-width: 0;
  line-height: 1.35;
}

.nav-item__copy strong {
  color: var(--color-text);
  font-size: 14px;
  font-weight: 650;
}

.nav-item__copy small {
  margin-top: 3px;
  overflow: hidden;
  color: var(--color-text-soft);
  font-size: 11px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.sidebar-spacer {
  flex: 1;
}

.nav-action {
  width: 100%;
  text-align: left;
  cursor: pointer;
}

.nav-action .nav-item__icon {
  color: var(--brand);
  background: color-mix(in srgb, var(--brand) 12%, transparent);
}

.sidebar-status {
  display: flex;
  gap: 10px;
  align-items: center;
  padding: 13px 12px;
  margin-bottom: 10px;
  color: var(--text-secondary);
  background: color-mix(in srgb, var(--success) 8%, transparent);
  border: 1px solid color-mix(in srgb, var(--success) 20%, transparent);
  border-radius: 12px;
}

.sidebar-status div {
  display: flex;
  flex-direction: column;
  line-height: 1.35;
}

.sidebar-status strong {
  color: var(--color-text);
  font-size: 12px;
  font-weight: 650;
}

.sidebar-status small {
  margin-top: 3px;
  color: var(--color-text-soft);
  font-size: 10px;
}

.status-dot {
  display: inline-block;
  flex: 0 0 auto;
  width: 7px;
  height: 7px;
  background: var(--success);
  border-radius: 50%;
  box-shadow: 0 0 12px color-mix(in srgb, var(--success) 82%, transparent);
}

.sidebar-user {
  display: flex;
  gap: 10px;
  align-items: center;
  padding: 12px 10px;
  background: color-mix(in srgb, var(--text-primary) 4%, transparent);
  border: 1px solid var(--border-color);
  border-radius: 13px;
}

.user-avatar {
  display: grid;
  flex: 0 0 auto;
  width: 35px;
  height: 35px;
  color: var(--bg-card);
  font-size: 13px;
  font-weight: 700;
  background: linear-gradient(
    145deg,
    color-mix(in srgb, var(--brand) 72%, transparent),
    color-mix(in srgb, var(--brand) 42%, transparent)
  );
  border: 1px solid color-mix(in srgb, var(--brand) 38%, transparent);
  border-radius: 11px;
  place-items: center;
  box-shadow: 0 0 18px color-mix(in srgb, var(--brand) 18%, transparent);
}

.user-avatar--small {
  width: 30px;
  height: 30px;
  font-size: 11px;
  border-radius: 9px;
}

.user-copy {
  display: flex;
  flex: 1;
  flex-direction: column;
  min-width: 0;
  line-height: 1.35;
}

.user-profile-button {
  display: flex;
  flex: 1;
  gap: 10px;
  align-items: center;
  min-width: 0;
  padding: 0;
  text-align: left;
  cursor: pointer;
  background: transparent;
  border: 0;
}

.user-copy strong {
  overflow: hidden;
  color: var(--color-text);
  font-size: 13px;
  font-weight: 650;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.user-copy small {
  margin-top: 2px;
  color: var(--color-text-soft);
  font-size: 10px;
}

.layout-main {
  display: flex;
  flex-direction: column;
  height: 100%;
  min-width: 0;
  min-height: 0;
  padding-left: 22px;
  overflow: hidden;
}

.app-layout.is-sidebar-collapsed {
  grid-template-columns: minmax(0, 1fr);
}

.app-layout.is-sidebar-collapsed .layout-sidebar {
  display: none;
}

.app-layout.is-sidebar-collapsed .layout-main {
  padding-left: 0;
}

.topbar-left {
  display: flex;
  gap: 14px;
  align-items: center;
  min-width: 0;
}

.sidebar-toggle {
  display: grid;
  flex: 0 0 auto;
  width: 38px;
  height: 38px;
  padding: 0;
  color: var(--color-primary-strong);
  cursor: pointer;
  background: var(--surface-subtle);
  border: 1px solid var(--glass-border);
  border-radius: 11px;
  place-items: center;
  transition:
    color var(--transition-fast),
    background var(--transition-fast),
    border-color var(--transition-fast),
    transform var(--transition-fast);
}

.sidebar-toggle:hover {
  color: var(--brand);
  background: color-mix(in srgb, var(--brand) 12%, transparent);
  border-color: var(--glass-border-hover);
  transform: translateY(-1px);
}

.layout-topbar {
  display: flex;
  gap: 24px;
  align-items: center;
  justify-content: space-between;
  min-height: 74px;
  padding: 12px 22px;
  background: var(--topbar-bg);
  border: 1px solid var(--border-color);
  border-radius: var(--radius-lg);
  backdrop-filter: blur(14px);
  -webkit-backdrop-filter: blur(14px);
}

.topbar-heading {
  min-width: 0;
}

.layout-breadcrumb {
  margin-bottom: 8px;
}

.layout-breadcrumb :deep(.el-breadcrumb__inner),
.layout-breadcrumb :deep(.el-breadcrumb__inner a),
.layout-breadcrumb :deep(.el-breadcrumb__separator) {
  color: var(--text-tertiary);
  font-weight: 400;
}

.layout-breadcrumb :deep(.el-breadcrumb__inner a:hover) {
  color: var(--brand);
}

.layout-breadcrumb :deep(.el-breadcrumb__item:last-child .el-breadcrumb__inner) {
  color: var(--brand);
  font-weight: 700;
}

.topbar-actions {
  display: flex;
  gap: 12px;
  align-items: center;
}

.data-mode-chip {
  display: inline-flex;
  gap: 7px;
  align-items: center;
  padding: 5px 10px;
  color: var(--warning-text, var(--brand));
  font-size: 11px;
  font-weight: 650;
  white-space: nowrap;
  background: color-mix(in srgb, var(--warning, var(--brand)) 10%, transparent);
  border: 1px solid color-mix(in srgb, var(--warning, var(--brand)) 28%, transparent);
  border-radius: var(--radius-pill);
}

.data-mode-chip__dot {
  width: 6px;
  height: 6px;
  background: var(--warning, var(--brand));
  border-radius: 50%;
}

.topbar-user {
  display: flex;
  gap: 8px;
  align-items: center;
  padding: 5px 8px 5px 5px;
  color: var(--color-text);
  font-size: 13px;
  font-weight: 600;
  text-align: left;
  cursor: pointer;
  background: transparent;
  border: 1px solid transparent;
  border-radius: var(--radius-pill);
  transition:
    background var(--transition-fast),
    border-color var(--transition-fast);
}

.topbar-user:hover {
  background: color-mix(in srgb, var(--brand) 8%, transparent);
  border-color: var(--border-color);
}

.topbar-user__name {
  max-width: 120px;
  overflow: hidden;
  color: var(--color-text);
  font-size: 13px;
  font-weight: 650;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.user-dropdown-menu {
  min-width: 168px;
}

.user-dropdown-menu :deep(.el-dropdown-menu__item) {
  gap: 8px;
  font-size: 13px;
}

.user-dropdown-menu :deep(.el-dropdown-menu__item .el-icon) {
  font-size: 15px;
}

.mobile-nav {
  display: none;
}
.layout-content {
  flex: 1;
  min-width: 0;
  min-height: 0;
  padding: 22px 2px 18px;
  overflow-y: auto;
  overscroll-behavior: contain;
  scrollbar-width: thin;
}

.layout-footer {
  display: flex;
  flex-direction: column;
  gap: 10px;
  padding: 0 2px 4px;
}

.footer-meta {
  margin: 0;
  color: var(--color-text-faint);
  font-size: 10px;
  text-align: right;
}

.profile-form {
  display: flex;
  flex-direction: column;
  gap: 18px;
}

:deep(.profile-dialog .el-dialog__body) {
  padding-top: 12px;
}

.profile-identity {
  display: flex;
  gap: 14px;
  align-items: center;
  padding: 16px;
  background: linear-gradient(
    135deg,
    color-mix(in srgb, var(--brand) 9%, transparent),
    color-mix(in srgb, var(--color-primary-strong) 5%, transparent)
  );
  border: 1px solid color-mix(in srgb, var(--brand) 22%, transparent);
  border-radius: 12px;
}

.profile-identity .user-avatar {
  width: 46px;
  height: 46px;
  font-size: 17px;
  border-radius: 13px;
}

.profile-identity__copy {
  display: flex;
  flex-direction: column;
  min-width: 0;
  line-height: 1.5;
}

.profile-identity__copy strong {
  color: var(--color-text);
  font-size: 17px;
  font-weight: 700;
}

.profile-identity__copy small {
  color: var(--color-text-soft);
  font-size: 12px;
}

.profile-hint {
  display: flex;
  gap: 8px;
  align-items: flex-start;
  margin: 0;
  padding: 12px 14px;
  color: var(--color-text-soft);
  font-size: 13px;
  line-height: 1.7;
  background: color-mix(in srgb, var(--brand) 7%, transparent);
  border: 1px solid color-mix(in srgb, var(--brand) 20%, transparent);
  border-radius: 10px;
}

.profile-hint .el-icon {
  flex: 0 0 auto;
  margin-top: 3px;
  color: var(--brand);
}

.profile-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 20px 18px;
}

.profile-field {
  display: flex;
  flex-direction: column;
  gap: 9px;
  color: var(--color-text-soft);
  font-size: 13px;
  font-weight: 600;
}

@media (max-width: 560px) {
  .profile-grid {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 1080px) {
  .app-layout {
    grid-template-columns: 218px minmax(0, 1fr);
  }

  .brand__text small,
  .nav-item__copy small {
    display: none;
  }

  .topbar-actions {
    gap: 8px;
  }
}

@media (max-width: 900px) {
  .app-layout {
    display: block;
    height: auto;
    min-height: 100vh;
    padding: 12px;
    overflow: visible;
  }

  .layout-sidebar {
    display: none;
  }

  .layout-main {
    height: auto;
    min-height: 0;
    padding-left: 0;
    overflow: visible;
  }

  .layout-topbar {
    min-height: 66px;
    padding: 10px 14px;
  }

  .data-mode-chip {
    display: none;
  }

  .mobile-nav {
    display: flex;
    gap: 8px;
    padding: 10px 2px 0;
    overflow-x: auto;
  }

  .mobile-nav__item {
    display: inline-flex;
    gap: 7px;
    align-items: center;
    flex: 0 0 auto;
    padding: 8px 12px;
    color: var(--text-secondary);
    font-size: 11px;
    background: var(--bg-card);
    border: 1px solid var(--border-color);
    border-radius: var(--radius-pill);
  }

  .mobile-nav__item.is-active {
    color: var(--text-primary);
    background: color-mix(in srgb, var(--brand) 14%, transparent);
    border-color: color-mix(in srgb, var(--brand) 32%, transparent);
  }

  .layout-content {
    padding-top: 14px;
    overflow: visible;
  }

  .footer-meta {
    text-align: left;
  }
}

@media (max-width: 560px) {
  .layout-topbar {
    align-items: center;
  }

  .topbar-user__name {
    display: none;
  }
}
</style>
