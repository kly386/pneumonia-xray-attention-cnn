<script setup>
import { onMounted, ref } from 'vue'

import http from '@/api/http'
import ResourcePage from '@/components/hospital/ResourcePage.vue'

const eyebrow = 'EXAMINATION ORDERS'
const title = '检查申请'
const description = '医生在就诊中开具影像 / 检验检查申请，自动生成待缴费检查费账单；技师可查看待执行申请。'
const apiPath = '/exam-orders'
const searchPlaceholder = '请输入申请单号或检查项目查询'

const columns = [
  { prop: 'order_no', label: '申请单号', minWidth: 165 },
  { prop: 'patient_name', label: '患者', minWidth: 110 },
  { prop: 'item', label: '检查项目', minWidth: 210 },
  { prop: 'exam_type', label: '类型', minWidth: 100, type: 'status' },
  { prop: 'status', label: '状态', minWidth: 110, type: 'status' },
  { prop: 'pay_status', label: '缴费', minWidth: 90, type: 'status' },
  { prop: 'amount', label: '费用', minWidth: 90, type: 'currency' },
  { prop: 'created_at', label: '开单时间', minWidth: 175, type: 'datetime' },
]

const examTypeOptions = [
  { value: 'IMAGE', label: '影像检查' },
  { value: 'LAB', label: '检验检查' },
]
const orderStatusOptions = [
  { value: 'ORDERED', label: '已申请' },
  { value: 'EXECUTED', label: '已执行' },
  { value: 'REPORTED', label: '已出报告' },
]

const filters = [
  { key: 'exam_type', label: '检查类型', options: examTypeOptions },
  { key: 'status', label: '申请状态', options: orderStatusOptions },
]

const statusMap = {
  IMAGE: { label: '影像', class: 'is-neutral' },
  LAB: { label: '检验', class: 'is-active' },
  ORDERED: { label: '已申请', class: 'is-ordered' },
  EXECUTED: { label: '已执行', class: 'is-active' },
  REPORTED: { label: '已出报告', class: 'is-success' },
  UNPAID: { label: '未缴费', class: 'is-unpaid' },
  PAID: { label: '已缴费', class: 'is-paid' },
}

const visitOptions = ref([])
const fields = ref([])

function buildFields() {
  fields.value = [
    {
      key: 'visit_id',
      label: '就诊记录',
      type: 'select',
      required: true,
      options: visitOptions.value,
      placeholder: '选择接诊中的患者',
    },
    {
      key: 'exam_type',
      label: '检查类型',
      type: 'select',
      required: true,
      options: examTypeOptions,
    },
    {
      key: 'item',
      label: '检查项目',
      required: true,
      placeholder: '如 胸部 X 光片（AI 辅助筛查）',
    },
  ]
}

onMounted(async () => {
  buildFields()
  try {
    const { data } = await http.get('/visits', {
      params: { status: 'IN_PROGRESS', page: 1, page_size: 100 },
    })
    visitOptions.value = (data.items || []).map((item) => ({
      value: item.id,
      label: `${item.patient_name || '患者'} · ${item.patient_no || '—'}（就诊 #${item.id}）`,
    }))
    buildFields()
  } catch {
    // 就诊选项加载失败时保留空选项，列表仍可正常使用。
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
    :status-map="statusMap"
    :search-placeholder="searchPlaceholder"
  />
</template>
