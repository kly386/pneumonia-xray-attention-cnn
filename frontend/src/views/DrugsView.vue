<script setup>
import ResourcePage from '@/components/hospital/ResourcePage.vue'

const eyebrow = 'PHARMACY'
const title = '药房管理'
const description =
  '维护药品目录与库存，库存不足会触发预警。发药已统一到「处方发药」页面，必须复用医生处方并在药费缴清后扣减库存。'
const apiPath = '/drugs'

const columns = [
  { prop: 'name', label: '药品名称', minWidth: 170 },
  { prop: 'spec', label: '规格', minWidth: 150 },
  { prop: 'price', label: '单价', minWidth: 110, type: 'currency' },
  { prop: 'stock', label: '库存', minWidth: 100 },
  { prop: 'is_low_stock', label: '库存预警', minWidth: 110, type: 'status' },
  { prop: 'created_at', label: '入库时间', minWidth: 170, type: 'datetime' },
]

const fields = [
  { key: 'name', label: '药品名称', required: true },
  { key: 'spec', label: '规格' },
  { key: 'price', label: '单价', type: 'number', default: 0 },
  { key: 'stock', label: '库存', type: 'number', default: 0 },
]

const filters = [
  {
    key: 'low_stock',
    label: '库存状态',
    options: [
      { value: true, label: '库存预警' },
      { value: false, label: '库存充足' },
    ],
  },
]

const statusMap = {
  TRUE: { label: '库存偏低', class: 'is-waiting' },
  FALSE: { label: '库存充足', class: 'is-active' },
}

const summaryCards = [
  { key: 'total', label: '药品品种', format: 'integer', tone: 'is-brand' },
  { key: 'low_stock', label: '库存预警', format: 'integer', tone: 'is-waiting' },
  { key: 'out_of_stock', label: '缺药品种', format: 'integer', tone: 'is-danger' },
  { key: 'stock_value', label: '库存金额', format: 'currency' },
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
    :status-map="statusMap"
    summary-path="/drugs/summary"
    :summary-cards="summaryCards"
  />
</template>
