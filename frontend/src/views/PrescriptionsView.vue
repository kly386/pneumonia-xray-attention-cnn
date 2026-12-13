<script setup>
import { Box } from '@element-plus/icons-vue'

import ResourcePage from '@/components/hospital/ResourcePage.vue'

const eyebrow = 'PRESCRIPTION DISPENSING'
const title = '处方发药'
const description =
  '药房按医生处方发药：药费缴清后才会开放发药，发药复用原处方与原账单并原子扣减库存，不再手填就诊 ID，也不再手工标记缴费状态。'
const apiPath = '/prescriptions'
const searchPlaceholder = '请输入患者、挂号号、处方号或药品查询'

const columns = [
  { prop: 'id', label: '处方号', minWidth: 90 },
  { prop: 'reg_no', label: '挂号号', minWidth: 160 },
  { prop: 'patient_name', label: '患者', minWidth: 110 },
  { prop: 'doctor_name', label: '开方医生', minWidth: 110 },
  { prop: 'drug_name', label: '药品', minWidth: 150 },
  { prop: 'drug_spec', label: '规格', minWidth: 130 },
  { prop: 'quantity', label: '数量', minWidth: 80 },
  { prop: 'usage', label: '用法用量', minWidth: 150 },
  { prop: 'pay_status', label: '药费', minWidth: 90, type: 'status' },
  { prop: 'status', label: '处方状态', minWidth: 110, type: 'status' },
  { prop: 'amount', label: '金额', minWidth: 90, type: 'currency' },
  { prop: 'created_at', label: '开方时间', minWidth: 175, type: 'datetime' },
]

const filters = [
  {
    key: 'status',
    label: '处方状态',
    default: 'ORDERED',
    options: [
      { value: 'ORDERED', label: '待发药' },
      { value: 'DISPENSED', label: '已发药' },
    ],
  },
]

const rowActions = [
  {
    label: '发药',
    action: 'dispense',
    icon: Box,
    primary: true,
    onlyFor: ['ORDERED'],
    disabledFn: (row) => String(row.pay_status).toUpperCase() !== 'PAID',
    disabledHint: '药费未缴清，请先到收费处缴费',
    confirm: (row) =>
      `确认为 ${row.patient_name || '该患者'} 发放「${row.drug_name}」× ${row.quantity}？发药后将按处方扣减库存。`,
    successMessage: '发药成功，库存已按处方扣减',
  },
]

const statusMap = {
  ORDERED: { label: '待发药', class: 'is-waiting' },
  DISPENSED: { label: '已发药', class: 'is-active' },
  PAID: { label: '已缴费', class: 'is-paid' },
  UNPAID: { label: '未缴费', class: 'is-unpaid' },
}
</script>

<template>
  <ResourcePage
    :eyebrow="eyebrow"
    :title="title"
    :description="description"
    :api-path="apiPath"
    :columns="columns"
    :filters="filters"
    :row-actions="rowActions"
    :status-map="statusMap"
    :search-placeholder="searchPlaceholder"
    empty-text="暂无待发药处方"
  />
</template>
