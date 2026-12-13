<script setup>
import { onBeforeUnmount, onMounted, ref } from 'vue'
import { Connection, Grid, Lock } from '@element-plus/icons-vue'

import http from '@/api/http'
import AppDisclaimer from '@/components/AppDisclaimer.vue'
import { onPageTourRequest, startPageTour, startPageTourOnce } from '@/composables/usePageTour'
import { useTheme } from '@/composables/useTheme'

const { isDark } = useTheme()

const roles = ref([])
const dictionaries = ref({})
const loading = ref(false)

const dictionaryGroups = [
  { key: 'roles', label: '角色', icon: Lock },
  { key: 'department_types', label: '科室类型', icon: Grid },
  { key: 'registration_statuses', label: '挂号状态', icon: Connection },
  { key: 'exam_types', label: '检查类型', icon: Connection },
  { key: 'exam_order_statuses', label: '检查申请状态', icon: Connection },
  { key: 'pay_statuses', label: '缴费状态', icon: Connection },
]

const SETTINGS_TOUR_STEPS = [
  {
    element: '#tour-settings-hero',
    popover: {
      title: '系统设置',
      description: '系统设置只读展示角色权限矩阵与基础字典，不在此处修改业务数据。',
    },
  },
  {
    element: '#tour-settings-roles',
    popover: {
      title: '角色权限矩阵',
      description: '查看每种角色可见的菜单范围，实际访问还会由后端接口权限二次校验。',
    },
  },
  {
    element: '#tour-settings-dicts',
    popover: {
      title: '基础字典',
      description: '这里汇总角色、科室类型、挂号与检查状态等枚举值。',
    },
  },
  {
    element: '#tour-settings-disclaimer',
    popover: {
      title: '免责声明',
      description: '系统仅用于课程示例与科研参考，不能替代执业医师的临床判断。',
    },
  },
]

let removeTourListener = null

onMounted(async () => {
  loading.value = true
  try {
    const [rolesRes, dictRes] = await Promise.all([
      http.get('/settings/roles'),
      http.get('/settings/dictionaries'),
    ])
    roles.value = rolesRes.data?.items || []
    dictionaries.value = dictRes.data || {}
  } catch {
    roles.value = []
    dictionaries.value = {}
  } finally {
    loading.value = false
  }

  startPageTourOnce({
    storageKey: 'hasSeenTour_settings',
    isDark: isDark.value,
    delay: 800,
    steps: SETTINGS_TOUR_STEPS,
  })
  removeTourListener = onPageTourRequest(() => {
    startPageTour({
      storageKey: 'hasSeenTour_settings',
      isDark: isDark.value,
      steps: SETTINGS_TOUR_STEPS,
    })
  }, '/settings')
})

onBeforeUnmount(() => {
  removeTourListener?.()
})
</script>

<template>
  <main class="settings-page page-shell">
    <header id="tour-settings-hero" class="settings-hero glass-panel">
      <p class="page-eyebrow">SYSTEM SETTINGS · READ ONLY</p>
      <h1 class="page-title">系统设置</h1>
      <p class="page-description">
        角色权限矩阵与基础字典为代码常量，只读展示。角色决定菜单可见性与接口访问权限，
        ADMIN 自动放行全部接口。
      </p>
    </header>

    <section id="tour-settings-roles" v-loading="loading" class="settings-section">
      <header class="section-heading">
        <div>
          <p class="page-eyebrow">ROLE MATRIX</p>
          <h2>角色权限矩阵</h2>
        </div>
      </header>

      <el-table :data="roles" class="settings-table glass-panel" stripe empty-text="暂无数据">
        <el-table-column prop="role" label="角色值" min-width="140">
          <template #default="{ row }">
            <span class="mono role-code">{{ row.role }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="label" label="角色名" min-width="100" />
        <el-table-column label="可见菜单" min-width="420">
          <template #default="{ row }">
            <span v-for="menu in row.menus" :key="menu" class="menu-chip">{{ menu }}</span>
          </template>
        </el-table-column>
      </el-table>
    </section>

    <section id="tour-settings-dicts" class="settings-section">
      <header class="section-heading">
        <div>
          <p class="page-eyebrow">DICTIONARIES</p>
          <h2>基础字典</h2>
        </div>
      </header>

      <div class="dictionary-grid">
        <section
          v-for="group in dictionaryGroups"
          :key="group.key"
          class="dictionary-card glass-panel"
        >
          <header class="dictionary-card__head">
            <el-icon><component :is="group.icon" /></el-icon>
            <h3>{{ group.label }}</h3>
          </header>
          <dl class="dictionary-list">
            <div v-for="item in dictionaries[group.key] || []" :key="item.value">
              <dt class="mono">{{ item.value }}</dt>
              <dd>{{ item.label }}</dd>
            </div>
          </dl>
        </section>
      </div>
    </section>

    <section id="tour-settings-disclaimer" class="settings-section">
      <header class="section-heading">
        <div>
          <p class="page-eyebrow">DISCLAIMER</p>
          <h2>免责声明</h2>
        </div>
      </header>
      <AppDisclaimer />
    </section>
  </main>
</template>

<style scoped>
.settings-page {
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.settings-hero {
  padding: clamp(24px, 3vw, 36px);
}

.settings-section {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.section-heading h2 {
  margin: 2px 0 0;
  color: var(--text-primary);
  font-size: 20px;
}

.settings-table {
  width: 100%;
  padding: 8px;
  overflow: hidden;
}

.role-code {
  color: var(--brand);
  font-weight: 600;
}

.menu-chip {
  display: inline-block;
  padding: 3px 9px;
  margin: 2px 4px 2px 0;
  color: var(--text-secondary);
  font-size: 12px;
  background: color-mix(in srgb, var(--text-primary) 5%, transparent);
  border: 1px solid var(--border-color);
  border-radius: var(--radius-pill);
}

.dictionary-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(260px, 1fr));
  gap: 14px;
}

.dictionary-card {
  padding: 18px;
}

.dictionary-card__head {
  display: flex;
  gap: 9px;
  align-items: center;
  padding-bottom: 12px;
  margin-bottom: 12px;
  border-bottom: 1px solid var(--border-color);
}

.dictionary-card__head .el-icon {
  color: var(--brand);
}

.dictionary-card__head h3 {
  margin: 0;
  color: var(--text-primary);
  font-size: 15px;
}

.dictionary-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
  margin: 0;
}

.dictionary-list > div {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.dictionary-list dt {
  color: var(--text-secondary);
  font-family: var(--font-mono);
  font-size: 12px;
}

.dictionary-list dd {
  margin: 0;
  color: var(--text-primary);
  font-size: 13px;
}
</style>
