<script setup>
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { Refresh, Search, UploadFilled, View } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'

import http from '@/api/http'
import { onPageTourRequest, startPageTour, startPageTourOnce } from '@/composables/usePageTour'
import { useTheme } from '@/composables/useTheme'
import { useUserStore } from '@/stores/user'

const userStore = useUserStore()
const { isDark } = useTheme()
const canWrite = computed(() => ['ADMIN', 'TECHNICIAN'].includes(userStore.role))

const activeTab = ref('pending')

const pendingKeyword = ref('')
const pendingItems = ref([])
const pendingTotal = ref(0)
const pendingPage = ref(1)
const pendingSize = ref(10)
const pendingLoading = ref(false)

const studyKeyword = ref('')
const studyStatus = ref('')
const studies = ref([])
const studyTotal = ref(0)
const studyPage = ref(1)
const studySize = ref(10)
const studyLoading = ref(false)

const uploadVisible = ref(false)
const uploadTarget = ref(null)
const uploadFile = ref(null)
const uploadKey = ref(0)
const uploading = ref(false)

const resultVisible = ref(false)
const selectedStudy = ref(null)

const studyStatusOptions = [
  { value: 'PENDING', label: '待上传' },
  { value: 'DONE', label: '已完成' },
]

function formatTime(value) {
  if (!value) return '—'
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  return new Intl.DateTimeFormat('zh-CN', {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  }).format(date)
}

function payTagType(value) {
  return String(value).toUpperCase() === 'PAID' ? 'success' : 'warning'
}

function payLabel(value) {
  return String(value).toUpperCase() === 'PAID' ? '已缴费' : '未缴费'
}

function studyStatusType(value) {
  return String(value).toUpperCase() === 'DONE' ? 'success' : 'warning'
}

function studyStatusLabel(value) {
  return String(value).toUpperCase() === 'DONE' ? '已完成' : '待上传'
}

function aiLabel(value) {
  return String(value).toUpperCase() === 'PNEUMONIA' ? '肺炎疑似' : '未见异常'
}

function aiTagType(value) {
  return String(value).toUpperCase() === 'PNEUMONIA' ? 'danger' : 'success'
}

function percent(value) {
  const number = Number(value)
  if (!Number.isFinite(number)) return '—'
  return `${(number * 100).toFixed(1)}%`
}

async function loadPending() {
  pendingLoading.value = true
  try {
    const { data } = await http.get('/exam-orders', {
      params: {
        exam_type: 'IMAGE',
        status: 'ORDERED',
        ...(pendingKeyword.value.trim() ? { keyword: pendingKeyword.value.trim() } : {}),
        page: pendingPage.value,
        page_size: pendingSize.value,
      },
    })
    pendingItems.value = data.items || []
    pendingTotal.value = Number(data.total || 0)
  } catch (error) {
    pendingItems.value = []
    pendingTotal.value = 0
    ElMessage.error(error.userMessage || '待登记检查加载失败')
  } finally {
    pendingLoading.value = false
  }
}

async function loadStudies() {
  studyLoading.value = true
  try {
    const { data } = await http.get('/studies', {
      params: {
        ...(studyKeyword.value.trim() ? { keyword: studyKeyword.value.trim() } : {}),
        ...(studyStatus.value ? { status: studyStatus.value } : {}),
        page: studyPage.value,
        page_size: studySize.value,
      },
    })
    studies.value = data.items || []
    studyTotal.value = Number(data.total || 0)
  } catch (error) {
    studies.value = []
    studyTotal.value = 0
    ElMessage.error(error.userMessage || '影像检查加载失败')
  } finally {
    studyLoading.value = false
  }
}

function searchPending() {
  pendingPage.value = 1
  loadPending()
}

function searchStudies() {
  studyPage.value = 1
  loadStudies()
}

function resetPending() {
  pendingKeyword.value = ''
  pendingPage.value = 1
  loadPending()
}

function resetStudies() {
  studyKeyword.value = ''
  studyStatus.value = ''
  studyPage.value = 1
  loadStudies()
}

async function registerStudy(row) {
  if (String(row.pay_status).toUpperCase() !== 'PAID') {
    ElMessage.warning('检查费尚未缴清，请患者先到收费处缴费后再登记')
    return
  }
  try {
    const { data } = await http.post(`/studies/from-order/${row.id}`)
    ElMessage.success(data?.message || '影像检查已登记')
    await Promise.all([loadPending(), loadStudies()])
    activeTab.value = 'studies'
  } catch (error) {
    ElMessage.error(error.userMessage || '登记失败')
  }
}

function openUpload(row) {
  if (String(row.pay_status).toUpperCase() !== 'PAID') {
    ElMessage.warning('检查费尚未缴清，请患者先到收费处缴费后再上传影像')
    return
  }
  uploadTarget.value = row
  uploadFile.value = null
  uploadKey.value += 1
  uploadVisible.value = true
}

function onFileChange(file) {
  uploadFile.value = file?.raw || null
}

function onFileRemove() {
  uploadFile.value = null
}

function closeUpload() {
  uploadVisible.value = false
  uploadTarget.value = null
  uploadFile.value = null
}

async function submitUpload() {
  if (!uploadTarget.value) return
  if (!uploadFile.value) {
    ElMessage.warning('请先选择一张胸片（JPG / PNG）')
    return
  }

  uploading.value = true
  try {
    const form = new FormData()
    form.append('file', uploadFile.value)
    const { data } = await http.post(
      `/studies/${uploadTarget.value.id}/upload`,
      form,
      { headers: { 'Content-Type': 'multipart/form-data' } },
    )
    ElMessage.success(data?.message || '影像已上传并完成 AI 辅助筛查')
    const uploaded = data?.study || null
    closeUpload()
    await Promise.all([loadPending(), loadStudies()])
    if (uploaded) {
      selectedStudy.value = uploaded
      resultVisible.value = true
    }
  } catch (error) {
    ElMessage.error(error.userMessage || '上传失败')
  } finally {
    uploading.value = false
  }
}

function viewResult(row) {
  selectedStudy.value = row
  resultVisible.value = true
}

const STUDIES_TOUR_STEPS = [
  {
    element: '#tour-studies-hero',
    popover: {
      title: '影像检查工作台',
      description: '这里汇总待登记的影像申请和已完成检查，检查费缴清后才能登记与上传。',
    },
  },
  {
    element: '#tour-studies-tabs',
    popover: {
      title: '待登记 / 检查记录',
      description: '两个页签分别处理待登记申请和已完成检查记录。',
    },
  },
  {
    element: '#tour-studies-pending',
    popover: {
      title: '待登记申请',
      description: '技师可在此登记检查并上传胸片；医生账号为只读，仅查看结果。',
    },
  },
  {
    element: '#tour-studies-pending-table',
    popover: {
      title: '检查列表',
      description: '登记后检查进入记录页签，上传胸片会自动回填 AI 结果与热力图。',
    },
  },
]

let removeTourListener = null

onMounted(() => {
  loadPending()
  loadStudies()
  startPageTourOnce({
    storageKey: 'hasSeenTour_studies',
    isDark: isDark.value,
    delay: 800,
    steps: STUDIES_TOUR_STEPS,
  })
  removeTourListener = onPageTourRequest(() => {
    startPageTour({
      storageKey: 'hasSeenTour_studies',
      isDark: isDark.value,
      steps: STUDIES_TOUR_STEPS,
    })
  }, '/studies')
})

onBeforeUnmount(() => {
  removeTourListener?.()
})
</script>

<template>
  <main class="studies-page page-shell">
    <header id="tour-studies-hero" class="studies-hero">
      <div>
        <p class="studies-eyebrow">RADIOLOGY WORKFLOW</p>
        <h1>影像检查</h1>
        <p class="studies-description">
          检查费缴清后，技师可登记检查并上传胸片；AI 结果与热力图自动回填，医生可在本页查看本人申请对应的结果。
        </p>
      </div>
      <el-button :icon="Refresh" plain @click="loadPending(); loadStudies()">刷新</el-button>
    </header>

    <section id="tour-studies-tabs" class="studies-card glass-panel">
      <el-tabs v-model="activeTab">
        <el-tab-pane :label="`待登记申请（${pendingTotal}）`" name="pending">
          <div id="tour-studies-pending" class="studies-toolbar">
            <el-input
              v-model="pendingKeyword"
              class="studies-search"
              placeholder="请输入申请单号或患者查询"
              clearable
              @keyup.enter="searchPending"
            >
              <template #prefix><el-icon><Search /></el-icon></template>
            </el-input>
            <el-button type="primary" :icon="Search" @click="searchPending">查询</el-button>
            <el-button @click="resetPending">重置</el-button>
          </div>

          <el-alert
            v-if="!canWrite"
            class="studies-alert"
            type="info"
            :closable="false"
            show-icon
            title="医生账号仅查看影像检查与 AI 结果，登记与上传由技师完成。"
          />

          <el-table
            id="tour-studies-pending-table"
            v-loading="pendingLoading"
            :data="pendingItems"
            stripe
            empty-text="暂无待登记的影像检查申请"
          >
            <el-table-column prop="order_no" label="申请单号" min-width="165" />
            <el-table-column prop="patient_name" label="患者" min-width="110" />
            <el-table-column prop="item" label="检查项目" min-width="210" />
            <el-table-column prop="doctor_name" label="开单医生" min-width="110" />
            <el-table-column label="缴费" min-width="95">
              <template #default="{ row }">
                <el-tag :type="payTagType(row.pay_status)" effect="plain" size="small">
                  {{ payLabel(row.pay_status) }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column label="费用" min-width="90">
              <template #default="{ row }">
                {{ row.amount == null ? '—' : `¥${Number(row.amount).toFixed(2)}` }}
              </template>
            </el-table-column>
            <el-table-column label="开单时间" min-width="170">
              <template #default="{ row }">{{ formatTime(row.created_at) }}</template>
            </el-table-column>
            <el-table-column label="操作" width="130" fixed="right" align="center">
              <template #default="{ row }">
                <el-button
                  v-if="canWrite"
                  link
                  type="primary"
                  :disabled="row.pay_status !== 'PAID'"
                  @click="registerStudy(row)"
                >
                  登记检查
                </el-button>
                <span v-else class="studies-muted">等待技师登记</span>
              </template>
            </el-table-column>
          </el-table>

          <div class="studies-pagination">
            <el-pagination
              v-model:current-page="pendingPage"
              v-model:page-size="pendingSize"
              :page-sizes="[5, 10, 20, 50]"
              :total="pendingTotal"
              layout="total, sizes, prev, pager, next"
              background
              @current-change="loadPending"
              @size-change="searchPending"
            />
          </div>
        </el-tab-pane>

        <el-tab-pane :label="`检查记录（${studyTotal}）`" name="studies">
          <div class="studies-toolbar">
            <el-input
              v-model="studyKeyword"
              class="studies-search"
              placeholder="请输入申请单号、患者或项目查询"
              clearable
              @keyup.enter="searchStudies"
            >
              <template #prefix><el-icon><Search /></el-icon></template>
            </el-input>
            <el-select
              v-model="studyStatus"
              class="studies-filter"
              placeholder="全部状态"
              clearable
            >
              <el-option
                v-for="option in studyStatusOptions"
                :key="option.value"
                :label="option.label"
                :value="option.value"
              />
            </el-select>
            <el-button type="primary" :icon="Search" @click="searchStudies">查询</el-button>
            <el-button @click="resetStudies">重置</el-button>
          </div>

          <el-table
            v-loading="studyLoading"
            :data="studies"
            stripe
            empty-text="暂无影像检查记录"
          >
            <el-table-column prop="order_no" label="申请单号" min-width="165" />
            <el-table-column prop="patient_name" label="患者" min-width="110" />
            <el-table-column prop="item" label="检查项目" min-width="200" />
            <el-table-column label="状态" min-width="100">
              <template #default="{ row }">
                <el-tag :type="studyStatusType(row.status)" effect="plain" size="small">
                  {{ studyStatusLabel(row.status) }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column label="缴费" min-width="95">
              <template #default="{ row }">
                <el-tag :type="payTagType(row.pay_status)" effect="plain" size="small">
                  {{ payLabel(row.pay_status) }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="technician_name" label="技师" min-width="110" />
            <el-table-column label="检查时间" min-width="170">
              <template #default="{ row }">{{ formatTime(row.exam_time || row.created_at) }}</template>
            </el-table-column>
            <el-table-column label="AI 结果" min-width="170">
              <template #default="{ row }">
                <template v-if="row.ai">
                  <el-tag :type="aiTagType(row.ai.label)" effect="light" size="small">
                    {{ aiLabel(row.ai.label) }}
                  </el-tag>
                  <span class="studies-confidence">肺炎概率 {{ percent(row.ai.prob_pneumonia) }}</span>
                </template>
                <span v-else class="studies-muted">待上传影像</span>
              </template>
            </el-table-column>
            <el-table-column label="操作" width="150" fixed="right" align="center">
              <template #default="{ row }">
                <el-button
                  v-if="canWrite && row.status === 'PENDING'"
                  link
                  type="primary"
                  :icon="UploadFilled"
                  @click="openUpload(row)"
                >
                  上传胸片
                </el-button>
                <el-button
                  v-if="row.ai"
                  link
                  type="success"
                  :icon="View"
                  @click="viewResult(row)"
                >
                  查看 AI 结果
                </el-button>
                <span
                  v-if="!row.ai && (!canWrite || row.status !== 'PENDING')"
                  class="studies-muted"
                >暂无结果</span>
              </template>
            </el-table-column>
          </el-table>

          <div class="studies-pagination">
            <el-pagination
              v-model:current-page="studyPage"
              v-model:page-size="studySize"
              :page-sizes="[5, 10, 20, 50]"
              :total="studyTotal"
              layout="total, sizes, prev, pager, next"
              background
              @current-change="loadStudies"
              @size-change="searchStudies"
            />
          </div>
        </el-tab-pane>
      </el-tabs>
    </section>

    <el-dialog
      v-model="uploadVisible"
      title="上传胸片并运行 AI 辅助筛查"
      width="520px"
      :close-on-click-modal="false"
      @closed="closeUpload"
    >
      <el-alert
        class="studies-alert"
        type="info"
        :closable="false"
        show-icon
        title="上传后将调用本地 ONNX 模型推理并生成 Grad-CAM 热力图，结果仅作辅助参考。"
      />
      <p v-if="uploadTarget" class="studies-upload-context">
        申请单 {{ uploadTarget.order_no }} · 患者 {{ uploadTarget.patient_name || '—' }}
      </p>
      <el-upload
        :key="uploadKey"
        drag
        :auto-upload="false"
        :limit="1"
        accept=".jpg,.jpeg,.png"
        :on-change="onFileChange"
        :on-remove="onFileRemove"
      >
        <el-icon class="el-icon--upload"><UploadFilled /></el-icon>
        <div class="el-upload__text">拖拽胸片到此处，或<em>点击选择</em></div>
        <template #tip>
          <div class="el-upload__tip">支持 JPG / PNG，单张不超过 10MB</div>
        </template>
      </el-upload>
      <template #footer>
        <el-button @click="closeUpload">取消</el-button>
        <el-button type="primary" :loading="uploading" @click="submitUpload">上传并分析</el-button>
      </template>
    </el-dialog>

    <el-dialog
      v-model="resultVisible"
      title="AI 辅助筛查结果"
      width="760px"
      destroy-on-close
    >
      <template v-if="selectedStudy">
        <div class="studies-result-head">
          <div>
            <strong>{{ selectedStudy.patient_name || '患者' }}</strong>
            <small>{{ selectedStudy.order_no || '—' }} · {{ selectedStudy.item || '影像检查' }}</small>
          </div>
          <el-tag
            v-if="selectedStudy.ai"
            :type="aiTagType(selectedStudy.ai.label)"
            effect="dark"
          >
            {{ aiLabel(selectedStudy.ai.label) }}
          </el-tag>
        </div>

        <template v-if="selectedStudy.ai">
          <div class="studies-result-metrics">
            <div>
              <small>AI 判定</small>
              <strong>{{ aiLabel(selectedStudy.ai.label) }}</strong>
            </div>
            <div>
              <small>置信度</small>
              <strong>{{ percent(selectedStudy.ai.confidence) }}</strong>
            </div>
            <div>
              <small>肺炎概率</small>
              <strong>{{ percent(selectedStudy.ai.prob_pneumonia) }}</strong>
            </div>
            <div>
              <small>生成时间</small>
              <strong>{{ formatTime(selectedStudy.ai.created_at) }}</strong>
            </div>
          </div>

          <div class="studies-images">
            <figure>
              <figcaption>原始胸片</figcaption>
              <el-image
                v-if="selectedStudy.ai.original_url"
                :src="selectedStudy.ai.original_url"
                :preview-src-list="[selectedStudy.ai.original_url]"
                fit="contain"
                class="studies-image"
              />
              <span v-else class="studies-muted">原图不可用</span>
            </figure>
            <figure>
              <figcaption>Grad-CAM 热力图</figcaption>
              <el-image
                v-if="selectedStudy.ai.heatmap_url"
                :src="selectedStudy.ai.heatmap_url"
                :preview-src-list="[selectedStudy.ai.heatmap_url]"
                fit="contain"
                class="studies-image"
              />
              <span v-else class="studies-muted">当前模型未生成热力图</span>
            </figure>
          </div>

          <el-alert
            type="warning"
            :closable="false"
            show-icon
            title="AI 结果仅作辅助参考，请医生结合病史与影像学表现复核。"
          />
        </template>
        <el-empty v-else description="该检查尚未上传影像，暂无 AI 结果" />
      </template>
    </el-dialog>
  </main>
</template>

<style scoped>
.studies-page {
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.studies-hero {
  display: flex;
  align-items: flex-end;
  justify-content: space-between;
  gap: 24px;
}

.studies-eyebrow {
  margin: 0 0 6px;
  color: var(--brand);
  font-size: 12px;
  font-weight: 600;
  letter-spacing: 0.18em;
}

.studies-hero h1 {
  margin: 0;
  color: var(--text-primary);
  font-size: 26px;
}

.studies-description {
  max-width: 720px;
  margin: 8px 0 0;
  color: var(--text-secondary);
  line-height: 1.7;
}

.studies-card {
  padding: 12px 20px 20px;
}

.studies-toolbar {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  margin: 4px 0 16px;
}

.studies-search {
  width: 280px;
}

.studies-filter {
  width: 150px;
}

.studies-alert {
  margin-bottom: 14px;
}

.studies-muted {
  color: var(--text-tertiary);
  font-size: 12px;
}

.studies-confidence {
  margin-left: 8px;
  color: var(--text-secondary);
  font-size: 12px;
}

.studies-pagination {
  display: flex;
  justify-content: flex-end;
  margin-top: 16px;
}

.studies-upload-context {
  margin: 0 0 12px;
  color: var(--text-secondary);
  font-size: 13px;
}

.studies-result-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 18px;
}

.studies-result-head strong {
  display: block;
  color: var(--text-primary);
  font-size: 18px;
}

.studies-result-head small {
  color: var(--text-tertiary);
}

.studies-result-metrics {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(140px, 1fr));
  gap: 12px;
  margin-bottom: 18px;
}

.studies-result-metrics div {
  padding: 12px 14px;
  border: 1px solid var(--border-color);
  border-radius: var(--radius-md);
  background: var(--surface-subtle);
}

.studies-result-metrics small {
  display: block;
  color: var(--text-tertiary);
  font-size: 12px;
}

.studies-result-metrics strong {
  color: var(--text-primary);
}

.studies-images {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
  gap: 16px;
  margin-bottom: 18px;
}

.studies-images figure {
  margin: 0;
}

.studies-images figcaption {
  margin-bottom: 8px;
  color: var(--text-secondary);
  font-size: 13px;
}

.studies-image {
  width: 100%;
  height: 280px;
  border: 1px solid var(--border-color);
  border-radius: var(--radius-md);
  background: #0b1220;
}

@media (max-width: 900px) {
  .studies-hero {
    flex-direction: column;
    align-items: flex-start;
  }

  .studies-search,
  .studies-filter {
    width: 100%;
  }
}
</style>
