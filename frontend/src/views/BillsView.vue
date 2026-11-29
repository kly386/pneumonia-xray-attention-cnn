<script setup>
import { Coin } from '@element-plus/icons-vue'

import ResourcePage from '@/components/hospital/ResourcePage.vue'

const eyebrow = 'BILLING CENTER'
const title = '收费管理'
const description = '统一管理挂号费、检查费与药费。缴费状态单向流转，重复缴费将被拒绝；已缴费账单不可修改或删除。'
const apiPath = '/bills'

const itemTypeOptions = [
  { value: 'REGISTRATION', label: '挂号费' },
  { value: 'EXAM', label: '检查费' },
  { value: 'DRUG', label: '药费' },
]

const payStatusOptions = [
  { value: 'UNPAID', label: '未缴费' },
  { value: 'PAID', label: '已缴费' },
]

const columns = [
  { prop: 'id', label: '账单号', minWidth: 90 },
  { prop: 'patient_name', label: '患者', minWidth: 120 },
  { prop: 'item_type', label: '项目类型', minWidth: 110, type: 'status' },
  { prop: 'item_desc', label: '收费项目', minWidth: 190 },
  { prop: 'amount', label: '金额', minWidth: 110, type: 'currency' },
  { prop: 'pay_status', label: '缴费状态', minWidth: 110, type: 'status' },
  { prop: 'paid_at', label: '缴费时间', minWidth: 170, type: 'datetime' },
  { prop: 'cashier_name', label: '收费员', minWidth: 120 },
]

const fields = [
  { key: 'patient_id', label: '患者 ID', type: 'number', required: true },
  { key: 'item_type', label: '项目类型', type: 'select', required: true, options: itemTypeOptions },
  { key: 'item_id', label: '项目 ID', type: 'number', required: true },
  { key: 'amount', label: '金额', type: 'number', required: true },
]

const filters = [
  { key: 'pay_status', label: '缴费状态', options: payStatusOptions },
  { key: 'item_type', label: '项目类型', options: itemTypeOptions },
]

const rowActions = [
  {
    label: '收费',
    action: 'pay',
    icon: Coin,
    primary: true,
    statusField: 'pay_status',
    onlyFor: ['UNPAID'],
    confirm: (row) => `确认为账单 #${row.id} 收费 ¥${Number(row.amount || 0).toFixed(2)}？`,
    successMessage: '缴费成功',
  },
]

const statusMap = {
  REGISTRATION: { label: '挂号费', class: 'is-neutral' },
  EXAM: { label: '检查费', class: 'is-waiting' },
  DRUG: { label: '药费', class: 'is-active' },
  UNPAID: { label: '未缴费', class: 'is-waiting' },
  PAID: { label: '已缴费', class: 'is-active' },
}

const summaryCards = [
  { key: 'total', label: '账单总数', format: 'integer', tone: 'is-brand' },
  { key: 'paid_count', label: '已缴费', format: 'integer', tone: 'is-success' },
  { key: 'unpaid_count', label: '待缴费', format: 'integer', tone: 'is-waiting' },
  { key: 'paid_amount', label: '已收金额', format: 'currency', tone: 'is-success' },
  { key: 'unpaid_amount', label: '待收金额', format: 'currency', tone: 'is-waiting' },
]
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
    summary-path="/bills/summary"
    :summary-cards="summaryCards"
  />
</template>
