<script setup>
import { onMounted, ref } from 'vue'
import { Lock, Unlock } from '@element-plus/icons-vue'

import http from '@/api/http'
import ResourcePage from '@/components/hospital/ResourcePage.vue'

const eyebrow = 'HOSPITAL ADMIN'
const title = '用户管理'
const description = '分配角色与所属科室，支持账号启停。禁用后该账号现有登录凭证立即失效，历史业务记录保留。'
const apiPath = '/users'

const roleOptions = [
  { value: 'ADMIN', label: '管理员' },
  { value: 'DOCTOR', label: '医生' },
  { value: 'TECHNICIAN', label: '技师' },
  { value: 'PHARMACIST', label: '药师' },
  { value: 'CASHIER', label: '收费员' },
]

const departmentOptions = ref([])

const columns = [
  { prop: 'username', label: '用户名', minWidth: 130 },
  { prop: 'full_name', label: '姓名', minWidth: 140 },
  { prop: 'role', label: '角色', minWidth: 110, type: 'status' },
  { prop: 'department', label: '所属科室', minWidth: 130 },
  { prop: 'is_active', label: '状态', minWidth: 100, type: 'status' },
  { prop: 'created_at', label: '创建时间', minWidth: 170, type: 'datetime' },
]

const fields = ref([])
const filters = [
  { key: 'role', label: '角色', options: roleOptions },
  {
    key: 'is_active',
    label: '账号状态',
    options: [
      { value: true, label: '启用' },
      { value: false, label: '禁用' },
    ],
  },
]

const rowActions = [
  {
    label: '禁用',
    action: 'toggle-active',
    icon: Lock,
    primary: true,
    statusField: 'is_active',
    onlyFor: [true],
    confirm: (row) => `确认禁用账号 ${row.username}？禁用后需管理员重新启用。`,
    successMessage: '账号已禁用',
  },
  {
    label: '启用',
    action: 'toggle-active',
    icon: Unlock,
    primary: true,
    statusField: 'is_active',
    onlyFor: [false],
    successMessage: '账号已启用',
  },
]

const statusMap = {
  ADMIN: { label: '管理员', class: 'is-waiting' },
  DOCTOR: { label: '医生', class: 'is-active' },
  TECHNICIAN: { label: '技师', class: 'is-neutral' },
  PHARMACIST: { label: '药师', class: 'is-neutral' },
  CASHIER: { label: '收费员', class: 'is-neutral' },
  TRUE: { label: '启用', class: 'is-active' },
  FALSE: { label: '禁用', class: 'is-cancelled' },
}

const summaryCards = [
  { key: 'total', label: '账号总数', format: 'integer', tone: 'is-brand' },
  { key: 'active', label: '启用账号', format: 'integer', tone: 'is-success' },
  { key: 'by_role.ADMIN', label: '管理员', format: 'integer' },
  { key: 'by_role.DOCTOR', label: '医生', format: 'integer' },
]

function buildFields() {
  fields.value = [
    { key: 'username', label: '用户名', required: true },
    {
      key: 'password',
      label: '初始密码',
      type: 'password',
      required: true,
      createOnly: true,
      placeholder: '至少 6 位',
    },
    { key: 'full_name', label: '姓名' },
    { key: 'role', label: '角色', type: 'select', default: 'DOCTOR', options: roleOptions },
    {
      key: 'department_id',
      label: '所属科室',
      type: 'select',
      clearableOnEmpty: true,
      options: departmentOptions.value,
    },
    { key: 'title', label: '职称' },
    { key: 'phone', label: '联系电话' },
    {
      key: 'is_active',
      label: '账号状态',
      type: 'select',
      default: true,
      options: [
        { value: true, label: '启用' },
        { value: false, label: '禁用' },
      ],
    },
  ]
}

onMounted(async () => {
  buildFields()
  try {
    const { data } = await http.get('/departments', {
      params: { page: 1, page_size: 50 },
    })
    departmentOptions.value = (data.items || []).map((item) => ({
      value: item.id,
      label: item.name,
    }))
    buildFields()
  } catch {
    // 科室选项加载失败时仍可手动输入或稍后重试。
  }
})
</script>

<template>
  <ResourcePage
    :eyebrow="eyebrow"
    :title="title"
    :description="description"
    :api-path="apiPath"
    :columns="columns"
    :fields="fields"
    :filters="filters"
    :row-actions="rowActions"
    :status-map="statusMap"
    summary-path="/users/summary"
    :summary-cards="summaryCards"
  />
</template>
