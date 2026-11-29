import { computed, ref } from 'vue'
import { defineStore } from 'pinia'

import http from '@/api/http'

export const useSystemStore = defineStore('system', () => {
  // 后端返回前先按构建环境变量给一个安全默认值，避免角标闪烁。
  const dataMode = ref(import.meta.env.VITE_DATA_MODE || 'demo')
  const demoMode = ref(true)

  const isDemoDataMode = computed(() => dataMode.value === 'demo')

  async function loadSystemConfig() {
    try {
      const { data } = await http.get('/system/config')
      if (data?.data_mode) {
        dataMode.value = data.data_mode
      }
      if (typeof data?.demo_mode === 'boolean') {
        demoMode.value = data.demo_mode
      }
    } catch {
      // 后端未启动时保留默认值，不影响页面渲染。
    }
    return {
      data_mode: dataMode.value,
      demo_mode: demoMode.value,
    }
  }

  return {
    dataMode,
    demoMode,
    isDemoDataMode,
    loadSystemConfig,
  }
})
