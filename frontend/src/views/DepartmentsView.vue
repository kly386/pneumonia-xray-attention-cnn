<script setup>
import ResourcePage from '@/components/hospital/ResourcePage.vue'

const eyebrow = 'HOSPITAL ADMIN'
const title = '科室管理'
const description = '维护全院科室目录与分类。科室编码唯一，已被用户或挂号引用的科室不能删除。'
const apiPath = '/departments'

const columns = [
  { prop: 'id', label: 'ID', minWidth: 80 },
  { prop: 'name', label: '科室名称', minWidth: 150 },
  { prop: 'code', label: '科室编码', minWidth: 140 },
  { prop: 'type', label: '科室类型', minWidth: 130, type: 'status' },
  { prop: 'created_at', label: '创建时间', minWidth: 170, type: 'datetime' },
]

const fields = [
  { key: 'name', label: '科室名称', required: true },
  { key: 'code', label: '科室编码', required: true, createOnly: true, placeholder: '如 INTERNAL' },
  {
    key: 'type',
    label: '科室类型',
    type: 'select',
    default: 'OUTPATIENT',
    options: [
      { value: 'OUTPATIENT', label: '门诊科室' },
      { value: 'MEDTECH', label: '医技科室' },
      { value: 'PHARMACY', label: '药房' },
      { value: 'ADMIN', label: '行政科室' },
    ],
  },
]

const filters = [
  {
    key: 'type',
    label: '科室类型',
    options: [
      { value: 'OUTPATIENT', label: '门诊科室' },
      { value: 'MEDTECH', label: '医技科室' },
      { value: 'PHARMACY', label: '药房' },
      { value: 'ADMIN', label: '行政科室' },
    ],
  },
]

const statusMap = {
  OUTPATIENT: { label: '门诊科室', class: 'is-neutral' },
  MEDTECH: { label: '医技科室', class: 'is-active' },
  PHARMACY: { label: '药房', class: 'is-active' },
  ADMIN: { label: '行政科室', class: 'is-waiting' },
}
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
    :status-map="statusMap"
  />
</template>
