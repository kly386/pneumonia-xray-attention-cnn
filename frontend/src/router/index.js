import { createRouter, createWebHistory } from 'vue-router'

import { pinia } from '@/stores'
import { useUserStore } from '@/stores/user'


const routes = [
  {
    path: '/login',
    name: 'login',
    component: () => import('@/views/LoginView.vue'),
    meta: {
      title: '登录',
      guestOnly: true,
    },
  },
  {
    path: '/',
    component: () => import('@/layouts/AppLayout.vue'),
    meta: {
      requiresAuth: true,
    },
    children: [
      {
        path: '',
        redirect: { name: 'home' },
      },
      {
        path: 'home',
        name: 'home',
        component: () => import('@/views/HomeView.vue'),
        meta: {
          title: '工作台首页',
          group: '概览',
        },
      },
      {
        path: 'workspace',
        name: 'workspace',
        component: () => import('@/views/WorkspaceView.vue'),
        meta: {
          title: '辅助筛查工作台',
          group: 'AI 辅助',
        },
      },
      {
        path: 'holo-body',
        name: 'holo-body',
        component: () => import('@/views/HoloBody.vue'),
        meta: {
          title: '全息人体',
          group: 'AI 辅助',
        },
      },
      {
        path: 'history',
        name: 'history',
        component: () => import('@/views/HistoryView.vue'),
        meta: {
          title: '历史记录',
          group: 'AI 辅助',
        },
      },
      {
        path: 'dashboard',
        name: 'dashboard',
        component: () => import('@/views/DashboardView.vue'),
        meta: {
          title: '数据看板',
          group: '概览',
        },
      },
      {
        path: 'hospital-stats',
        name: 'hospital-stats',
        component: () => import('@/views/HospitalStatsView.vue'),
        meta: {
          title: '统计看板',
          group: '概览',
          roles: ['ADMIN'],
        },
      },
      {
        path: 'model-info',
        name: 'model-info',
        component: () => import('@/views/ModelInfoView.vue'),
        meta: {
          title: '模型信息',
          group: '系统设置',
        },
      },
      {
        path: 'settings',
        name: 'settings',
        component: () => import('@/views/settings/SettingsView.vue'),
        meta: {
          title: '系统设置',
          group: '系统设置',
          roles: ['ADMIN'],
        },
      },
      {
        path: 'departments',
        name: 'departments',
        component: () => import('@/views/DepartmentsView.vue'),
        meta: {
          title: '科室管理',
          group: '系统设置',
          roles: ['ADMIN'],
        },
      },
      {
        path: 'users',
        name: 'users',
        component: () => import('@/views/UsersView.vue'),
        meta: {
          title: '用户管理',
          group: '系统设置',
          roles: ['ADMIN'],
        },
      },
      {
        path: 'patients',
        name: 'patients',
        component: () => import('@/views/PatientsView.vue'),
        meta: {
          title: '患者管理',
          group: '门诊业务',
          roles: ['ADMIN', 'DOCTOR'],
        },
      },
      {
        path: 'registrations',
        name: 'registrations',
        component: () => import('@/views/RegistrationsView.vue'),
        meta: {
          title: '挂号管理',
          group: '门诊业务',
          roles: ['ADMIN', 'DOCTOR'],
        },
      },
      {
        // 兼容旧链接 /registration，统一跳转到 /registrations。
        path: 'registration',
        redirect: { name: 'registrations' },
      },
      {
        path: 'records',
        name: 'records',
        component: () => import('@/views/MedicalRecordsView.vue'),
        meta: {
          title: '病历管理',
          group: '门诊业务',
          roles: ['ADMIN', 'DOCTOR'],
        },
      },
      {
        path: 'exam-orders',
        name: 'exam-orders',
        component: () => import('@/views/ExamOrdersView.vue'),
        meta: {
          title: '检查申请',
          group: '门诊业务',
          roles: ['ADMIN', 'DOCTOR'],
        },
      },
      {
        path: 'studies',
        name: 'studies',
        component: () => import('@/views/StudiesView.vue'),
        meta: {
          title: '影像检查',
          group: '门诊业务',
          roles: ['ADMIN', 'DOCTOR', 'TECHNICIAN'],
        },
      },
      {
        path: 'lab-results',
        name: 'lab-results',
        component: () => import('@/views/LabResultsView.vue'),
        meta: {
          title: '检验检查',
          group: '门诊业务',
          roles: ['ADMIN', 'DOCTOR', 'TECHNICIAN'],
        },
      },
      {
        path: 'reports',
        name: 'reports',
        component: () => import('@/views/ReportsView.vue'),
        meta: {
          title: '报告中心',
          group: '门诊业务',
          roles: ['ADMIN', 'DOCTOR', 'TECHNICIAN'],
        },
      },
      {
        path: 'bills',
        name: 'bills',
        component: () => import('@/views/BillsView.vue'),
        meta: {
          title: '收费管理',
          group: '门诊业务',
          roles: ['ADMIN', 'CASHIER'],
        },
      },
      {
        path: 'drugs',
        name: 'drugs',
        component: () => import('@/views/DrugsView.vue'),
        meta: {
          title: '药房管理',
          group: '门诊业务',
          roles: ['ADMIN', 'PHARMACIST'],
        },
      },
      {
        path: 'prescriptions',
        name: 'prescriptions',
        component: () => import('@/views/PrescriptionsView.vue'),
        meta: {
          title: '处方发药',
          group: '门诊业务',
          roles: ['ADMIN', 'PHARMACIST'],
        },
      },
    ],
  },
  {
    path: '/:pathMatch(.*)*',
    name: 'not-found',
    component: () => import('@/views/NotFoundView.vue'),
    meta: {
      title: '页面不存在',
    },
  },
]

const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes,
  scrollBehavior() {
    return { top: 0, behavior: 'smooth' }
  },
})

router.beforeEach((to) => {
  const userStore = useUserStore(pinia)

  if (userStore.token && !userStore.isAuthenticated) {
    userStore.clearSession()
  }

  if (to.meta.requiresAuth && !userStore.isAuthenticated) {
    return {
      name: 'login',
      query: {
        redirect: to.fullPath,
      },
    }
  }

  if (to.meta.guestOnly && userStore.isAuthenticated) {
    return { name: 'home' }
  }

  const allowedRoles = to.meta.roles
  if (allowedRoles?.length && !allowedRoles.includes(userStore.role)) {
    return { name: 'home' }
  }

  return true
})

router.afterEach((to) => {
  document.title = to.meta.title
    ? `${to.meta.title} | 智慧医院管理系统`
    : '智慧医院管理系统（含 AI 肺炎影像辅助诊断）'
})

export default router