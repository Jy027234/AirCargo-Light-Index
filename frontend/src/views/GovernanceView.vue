<template>
  <div class="governance-view">
    <!-- Stats Cards -->
    <el-row :gutter="16" class="stats-row">
      <el-col :xs="12" :sm="6" v-for="stat in statsCards" :key="stat.label">
        <el-card class="stat-card" :style="{ borderLeft: `4px solid ${stat.color}` }">
          <div class="stat-label">{{ stat.label }}</div>
          <div class="stat-value" :style="{ color: stat.color }">{{ stat.value }}</div>
        </el-card>
      </el-col>
    </el-row>

    <!-- Tabs -->
    <el-card class="main-card">
      <el-tabs v-model="activeTab" @tab-change="onTabChange">
        <el-tab-pane label="待复核" name="reviews">
          <div class="tab-toolbar">
            <el-button type="primary" size="small" @click="store.fetchReviewQueue()">
              <el-icon><el-icon-refresh /></el-icon> 刷新
            </el-button>
            <el-button
              v-if="selectedReviews.length > 0"
              type="success"
              size="small"
              @click="batchConfirm"
            >
              批量确认 ({{ selectedReviews.length }})
            </el-button>
          </div>

          <el-table
            :data="store.reviewQueue"
            stripe
            v-loading="store.loading"
            @selection-change="onSelectionChange"
            style="width: 100%"
          >
            <el-table-column type="selection" width="40" />
            <el-table-column prop="parse_job_id" label="任务ID" width="90" />
            <el-table-column prop="field_name" label="字段" width="120">
              <template #default="{ row }">
                <el-tag size="small">{{ row.field_name }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="field_value" label="当前值" width="160" />
            <el-table-column prop="confidence" label="置信度" width="100">
              <template #default="{ row }">
                <el-progress
                  :percentage="Math.round((row.confidence || 0) * 100)"
                  :color="confidenceColor"
                  :stroke-width="10"
                  :show-text="true"
                />
              </template>
            </el-table-column>
            <el-table-column prop="status" label="状态" width="100">
              <template #default="{ row }">
                <el-tag :type="statusTagType(row.status)" size="small">
                  {{ statusLabel(row.status) }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column label="操作" width="220" fixed="right">
              <template #default="{ row }">
                <el-button type="success" size="small" @click="confirmItem(row)">确认</el-button>
                <el-button type="primary" size="small" @click="openCorrectDialog(row)">修正</el-button>
                <el-button type="danger" size="small" @click="rejectItem(row)">拒绝</el-button>
              </template>
            </el-table-column>
          </el-table>

          <el-empty v-if="store.reviewQueue.length === 0 && !store.loading" description="暂无待复核项目" />
        </el-tab-pane>

        <el-tab-pane label="解析任务" name="jobs">
          <div class="tab-toolbar">
            <el-button type="primary" size="small" @click="store.fetchParseJobs()">
              <el-icon><el-icon-refresh /></el-icon> 刷新
            </el-button>
          </div>

          <el-table :data="store.parseJobs" stripe v-loading="store.loading" style="width: 100%">
            <el-table-column prop="id" label="ID" width="70" />
            <el-table-column prop="detected_template" label="模板" width="120">
              <template #default="{ row }">
                <el-tag size="small" type="info">{{ row.detected_template || '未知' }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="template_confidence" label="模板置信度" width="110">
              <template #default="{ row }">
                {{ row.template_confidence ? (row.template_confidence * 100).toFixed(0) + '%' : '-' }}
              </template>
            </el-table-column>
            <el-table-column prop="status" label="状态" width="100">
              <template #default="{ row }">
                <el-tag :type="jobStatusTagType(row.status)" size="small">
                  {{ jobStatusLabel(row.status) }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="llm_model_used" label="模型" width="120" />
            <el-table-column prop="llm_latency_ms" label="耗时(ms)" width="100" />
            <el-table-column prop="needs_review" label="需复核" width="90">
              <template #default="{ row }">
                <el-tag v-if="row.needs_review" type="warning" size="small">是</el-tag>
                <span v-else>-</span>
              </template>
            </el-table-column>
            <el-table-column prop="created_at" label="创建时间" width="170">
              <template #default="{ row }">
                {{ formatDate(row.created_at) }}
              </template>
            </el-table-column>
            <el-table-column label="操作" width="120" fixed="right">
              <template #default="{ row }">
                <el-button link type="primary" size="small" @click="viewJobResults(row.id)">
                  查看结果
                </el-button>
              </template>
            </el-table-column>
          </el-table>
        </el-tab-pane>

        <el-tab-pane label="解析结果" name="results">
          <div class="tab-toolbar">
            <el-select v-model="selectedJobId" placeholder="选择任务" size="small" clearable @change="onJobSelect">
              <el-option
                v-for="job in store.parseJobs"
                :key="job.id"
                :label="`任务 #${job.id} - ${job.detected_template || '未知'}`"
                :value="job.id"
              />
            </el-select>
            <el-button type="primary" size="small" @click="store.fetchParseJobs()">
              <el-icon><el-icon-refresh /></el-icon> 刷新任务列表
            </el-button>
          </div>

          <el-table :data="store.parseResults" stripe v-loading="store.loading" style="width: 100%">
            <el-table-column prop="id" label="ID" width="70" />
            <el-table-column prop="fact_type" label="类型" width="90" />
            <el-table-column prop="route" label="航线" width="100" />
            <el-table-column prop="awb_no" label="运单号" width="130" />
            <el-table-column prop="weight_kg" label="重量" width="90" />
            <el-table-column prop="overall_confidence" label="置信度" width="100">
              <template #default="{ row }">
                <el-progress
                  :percentage="Math.round((row.overall_confidence || 0) * 100)"
                  :color="confidenceColor"
                  :stroke-width="10"
                />
              </template>
            </el-table-column>
            <el-table-column prop="status" label="状态" width="100">
              <template #default="{ row }">
                <el-tag :type="resultStatusTagType(row.status)" size="small">
                  {{ resultStatusLabel(row.status) }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="is_imported" label="已入库" width="90">
              <template #default="{ row }">
                <el-tag v-if="row.is_imported" type="success" size="small">已入库</el-tag>
                <span v-else>未入库</span>
              </template>
            </el-table-column>
            <el-table-column label="操作" width="180" fixed="right">
              <template #default="{ row }">
                <el-button
                  v-if="row.status !== 'approved' && row.status !== 'rejected'"
                  type="success"
                  size="small"
                  @click="approveResult(row.id)"
                >
                  入库
                </el-button>
                <el-button
                  v-if="row.status !== 'rejected'"
                  type="danger"
                  size="small"
                  @click="rejectResult(row.id)"
                >
                  拒绝
                </el-button>
              </template>
            </el-table-column>
          </el-table>

          <el-empty v-if="store.parseResults.length === 0 && !store.loading" description="请选择任务查看解析结果" />
        </el-tab-pane>
      </el-tabs>
    </el-card>

    <!-- Correct Dialog -->
    <el-dialog v-model="correctDialogVisible" title="修正字段值" width="400px">
      <el-form label-width="80px">
        <el-form-item label="字段">
          <el-input v-model="correctForm.fieldName" disabled />
        </el-form-item>
        <el-form-item label="原值">
          <el-input v-model="correctForm.originalValue" disabled />
        </el-form-item>
        <el-form-item label="修正值">
          <el-input v-model="correctForm.correctedValue" placeholder="输入正确值" />
        </el-form-item>
        <el-form-item label="备注">
          <el-input v-model="correctForm.notes" type="textarea" :rows="2" placeholder="可选备注" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="correctDialogVisible = false">取消</el-button>
        <el-button type="primary" @click="submitCorrection">确认修正</el-button>
      </template>
    </el-dialog>

    <!-- Job Results Dialog -->
    <el-dialog v-model="jobDialogVisible" title="任务解析结果" width="900px">
      <el-table :data="jobResults" stripe max-height="400">
        <el-table-column prop="fact_type" label="类型" width="90" />
        <el-table-column prop="route" label="航线" width="100" />
        <el-table-column prop="awb_no" label="运单号" width="130" />
        <el-table-column prop="weight_kg" label="重量" width="90" />
        <el-table-column prop="overall_confidence" label="置信度" width="100">
          <template #default="{ row }">
            {{ row.overall_confidence ? (row.overall_confidence * 100).toFixed(0) + '%' : '-' }}
          </template>
        </el-table-column>
        <el-table-column prop="status" label="状态" width="100">
          <template #default="{ row }">
            <el-tag :type="resultStatusTagType(row.status)" size="small">
              {{ resultStatusLabel(row.status) }}
            </el-tag>
          </template>
        </el-table-column>
      </el-table>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useAppStore } from '@/stores'
import type { ReviewQueueItem } from '@/types'

const store = useAppStore()
const activeTab = ref('reviews')
const selectedReviews = ref<number[]>([])
const selectedJobId = ref<number | null>(null)

// Dialogs
const correctDialogVisible = ref(false)
const correctForm = ref({ itemId: 0, fieldName: '', originalValue: '', correctedValue: '', notes: '' })
const jobDialogVisible = ref(false)
const jobResults = ref<any[]>([])

const statsCards = computed(() => [
  {
    label: '总任务数',
    value: store.govStats?.total_jobs ?? 0,
    color: '#3b82f6',
  },
  {
    label: '待复核',
    value: store.govStats?.pending_review ?? 0,
    color: '#f59e0b',
  },
  {
    label: '已通过',
    value: store.govStats?.approved ?? 0,
    color: '#10b981',
  },
  {
    label: '平均置信度',
    value: store.govStats?.avg_confidence
      ? (store.govStats.avg_confidence * 100).toFixed(1) + '%'
      : '0%',
    color: '#8b5cf6',
  },
])

const confidenceColor = [
  { color: '#ef4444', percentage: 40 },
  { color: '#f59e0b', percentage: 70 },
  { color: '#10b981', percentage: 100 },
]

function onTabChange(tab: string) {
  if (tab === 'reviews') store.fetchReviewQueue()
  if (tab === 'jobs') store.fetchParseJobs()
}

function onSelectionChange(selection: ReviewQueueItem[]) {
  selectedReviews.value = selection.map(s => s.id)
}

function onJobSelect(jobId: number) {
  if (jobId) store.fetchParseResults(jobId)
}

async function confirmItem(row: ReviewQueueItem) {
  await store.reviewAction(row.id, 'confirm')
}

async function rejectItem(row: ReviewQueueItem) {
  await store.reviewAction(row.id, 'reject')
}

function openCorrectDialog(row: ReviewQueueItem) {
  correctForm.value = {
    itemId: row.id,
    fieldName: row.field_name,
    originalValue: row.field_value || '',
    correctedValue: row.field_value || '',
    notes: '',
  }
  correctDialogVisible.value = true
}

async function submitCorrection() {
  await store.reviewAction(
    correctForm.value.itemId,
    'correct',
    correctForm.value.correctedValue,
    correctForm.value.notes
  )
  correctDialogVisible.value = false
}

async function batchConfirm() {
  await store.batchReviewAction(selectedReviews.value, 'confirm')
}

async function approveResult(resultId: number) {
  await store.approveResult(resultId)
}

async function rejectResult(resultId: number) {
  await store.rejectResult(resultId)
}

async function viewJobResults(jobId: number) {
  const res = await store.fetchParseResults(jobId)
  jobResults.value = store.parseResults
  jobDialogVisible.value = true
}

function statusLabel(status: string) {
  const map: Record<string, string> = {
    pending: '待复核',
    confirmed: '已确认',
    corrected: '已修正',
    rejected: '已拒绝',
  }
  return map[status] || status
}

function statusTagType(status: string) {
  const map: Record<string, any> = {
    pending: 'warning',
    confirmed: 'success',
    corrected: 'primary',
    rejected: 'danger',
  }
  return map[status] || 'info'
}

function jobStatusLabel(status: string) {
  const map: Record<string, string> = {
    pending: '待处理',
    parsing: '解析中',
    validating: '校验中',
    reviewing: '复核中',
    approved: '已通过',
    rejected: '已拒绝',
  }
  return map[status] || status
}

function jobStatusTagType(status: string) {
  const map: Record<string, any> = {
    pending: 'info',
    parsing: 'primary',
    validating: 'warning',
    reviewing: 'warning',
    approved: 'success',
    rejected: 'danger',
  }
  return map[status] || 'info'
}

function resultStatusLabel(status: string) {
  const map: Record<string, string> = {
    pending: '待处理',
    pending_review: '待复核',
    approved: '已通过',
    corrected: '已修正',
    rejected: '已拒绝',
  }
  return map[status] || status
}

function resultStatusTagType(status: string) {
  const map: Record<string, any> = {
    pending: 'info',
    pending_review: 'warning',
    approved: 'success',
    corrected: 'primary',
    rejected: 'danger',
  }
  return map[status] || 'info'
}

function formatDate(d: string | null) {
  if (!d) return '-'
  return new Date(d).toLocaleString('zh-CN')
}

onMounted(() => {
  store.fetchReviewQueue()
  store.fetchGovernanceStats()
  store.fetchParseJobs()
})
</script>

<style scoped>
.governance-view {
  padding-bottom: 24px;
}

.stats-row {
  margin-bottom: 16px;
}

.stat-card {
  margin-bottom: 16px;
}

.stat-label {
  color: #6b7280;
  font-size: 13px;
  margin-bottom: 6px;
}

.stat-value {
  font-size: 28px;
  font-weight: 700;
  line-height: 1.2;
}

.main-card {
  min-height: 500px;
}

.tab-toolbar {
  display: flex;
  gap: 12px;
  margin-bottom: 16px;
  align-items: center;
}
</style>
