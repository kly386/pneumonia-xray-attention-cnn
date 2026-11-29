<script setup>
import ResourcePage from '@/components/hospital/ResourcePage.vue'

const eyebrow = 'PATIENT RECORDS'
const title = '患者管理'
const description = '维护脱敏患者主索引。就诊卡号留空时自动生成，已有挂号、收费或 AI 筛查记录的患者不允许删除。'
const apiPath = '/patients'

const columns = [
  { prop: 'patient_no', label: '就诊卡号', minWidth: 150 },
  { prop: 'name_masked', label: '脱敏姓名', minWidth: 120 },
  { prop: 'gender', label: '性别', minWidth: 90, type: 'status' },
  { prop: 'birth_date', label: '出生日期', minWidth: 130 },
  { prop: 'phone', label: '联系电话', minWidth: 140 },
  { prop: 'created_at', label: '建档时间', minWidth: 170, type: 'datetime' },
]

const genderOptions = [
  { value: 'MALE', label: '男' },
  { value: 'FEMALE', label: '女' },
  { value: 'OTHER', label: '其他' },
]

const fields = [
  { key: 'name_masked', label: '脱敏姓名', required: true, placeholder: '如 张*' },
  {
    key: 'patient_no',
    label: '就诊卡号',
    createOnly: true,
    clearableOnEmpty: true,
    placeholder: '留空自动生成',
  },
  { key: 'gender', label: '性别', type: 'select', options: genderOptions, clearableOnEmpty: true },
  { key: 'birth_date', label: '出生日期', placeholder: 'YYYY-MM-DD' },
  { key: 'phone', label: '联系电话' },
  { key: 'address', label: '联系地址', type: 'textarea' },
]

const filters = [{ key: 'gender', label: '性别', options: genderOptions }]

const statusMap = {
  MALE: { label: '男', class: 'is-neutral' },
  FEMALE: { label: '女', class: 'is-active' },
  OTHER: { label: '其他', class: 'is-waiting' },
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
