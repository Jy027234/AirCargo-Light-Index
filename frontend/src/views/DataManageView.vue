<template>
  <div class="data-manage-view">
    <!-- Input Section -->
    <el-card class="input-card">
      <el-tabs v-model="activeTab">
        <el-tab-pane label="文本输入" name="text">
          <div class="text-input-section">
            <el-input
              v-model="rawText"
              type="textarea"
              :rows="8"
              placeholder="粘贴 FFM、ULD装载单、运价政策等文本到这里..."
            />
            <div class="input-actions">
              <el-button type="primary" :loading="store.loading" @click="onTextIngest">
                <el-icon><el-icon-cpu /></el-icon>
                分析并重算
              </el-button>
              <el-button @click="rawText = ''">清空</el-button>
            </div>
          </div>
        </el-tab-pane>

        <el-tab-pane label="文件上传" name="file">
          <div class="file-upload-section">
            <el-upload
              drag
              action="#"
              :auto-upload="false"
              :on-change="onFileChange"
              :limit="1"
              accept=".pdf,.docx,.xlsx,.csv,.txt"
            >
              <el-icon class="el-icon--upload"><el-icon-upload-filled /></el-icon>
              <div class="el-upload__text">
                拖拽文件到此处或 <em>点击上传</em>
              </div>
              <template #tip>
                <div class="el-upload__tip">
                  支持 PDF、Word、Excel、CSV、TXT 格式
                </div>
              </template>
            </el-upload>
            <div class="input-actions" v-if="selectedFile">
              <el-button type="primary" :loading="store.loading" @click="onFileIngest">
                <el-icon><el-icon-cpu /></el-icon>
                分析文件
              </el-button>
              <el-button @click="selectedFile = null">取消</el-button>
            </div>
          </div>
        </el-tab-pane>
      </el-tabs>
    </el-card>

    <!-- Records Table -->
    <el-card class="records-card">
      <template #header>
        <div class="records-header">
          <span class="records-title">数据记录</span>
          <div class="records-actions">
            <el-button
              type="danger"
              size="small"
              :disabled="selectedIds.length === 0"
              @click="onBatchDelete"
            >
              <el-icon><el-icon-delete /></el-icon>
              批量删除 ({{ selectedIds.length }})
            </el-button>
            <el-button size="small" @click="store.fetchRecords()">
              <el-icon><el-icon-refresh /></el-icon>
              刷新
            </el-button>
          </div>
        </div>
      </template>

      <el-table
        :data="store.records"
        stripe
        style="width: 100%"
        @selection-change="onSelectionChange"
        v-loading="store.loading"
      >
        <el-table-column type="selection" width="50" />
        <el-table-column prop="id" label="ID" width="60" />
        <el-table-column prop="fact_type" label="类型" width="100">
          <template #default="{ row }">
            <el-tag size="small" :type="getFactTypeTag(row.fact_type)">
              {{ row.fact_type }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="route" label="航线" width="120" />
        <el-table-column prop="flight_no" label="航班" width="100" />
        <el-table-column prop="cargo_type" label="货类" width="140" />
        <el-table-column prop="weight_kg" label="重量(kg)" width="110">
          <template #default="{ row }">
            {{ row.weight_kg?.toFixed(1) || '-' }}
          </template>
        </el-table-column>
        <el-table-column prop="price_100kg" label="运价" width="90">
          <template #default="{ row }">
            {{ row.price_100kg || '-' }}
          </template>
        </el-table-column>
        <el-table-column prop="created_at" label="时间" width="160">
          <template #default="{ row }">
            {{ formatDate(row.created_at) }}
          </template>
        </el-table-column>
        <el-table-column label="操作" width="80" fixed="right">
          <template #default="{ row }">
            <el-button
              type="danger"
              size="small"
              link
              @click="onDelete(row.id)"
            >
              删除
            </el-button>
          </template>
        </el-table-column>
      </el-table>

      <div class="pagination-wrapper">
        <el-pagination
          v-model:current-page="currentPage"
          v-model:page-size="pageSize"
          :total="store.totalRecords"
          :page-sizes="[20, 50, 100, 200]"
          layout="total, sizes, prev, pager, next"
          @change="onPageChange"
        />
      </div>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { useAppStore } from '@/stores'
import type { UploadFile } from 'element-plus'

const store = useAppStore()
const activeTab = ref('text')
const rawText = ref('')
const selectedFile = ref<File | null>(null)
const selectedIds = ref<number[]>([])
const currentPage = ref(1)
const pageSize = ref(50)

function getFactTypeTag(type: string) {
  const map: Record<string, string> = {
    awb: 'primary',
    uld_declared: 'success',
    uld_loading: 'warning',
    rate_policy: 'danger',
  }
  return map[type] || 'info'
}

function formatDate(date: string | null) {
  if (!date) return '-'
  return new Date(date).toLocaleString('zh-CN')
}

async function onTextIngest() {
  if (!rawText.value.trim()) {
    ElMessage.warning('请输入文本内容')
    return
  }
  try {
    await store.ingestText(rawText.value)
    ElMessage.success('分析完成，指数已更新')
    rawText.value = ''
  } catch (e: any) {
    ElMessage.error(e.message || '分析失败')
  }
}

function onFileChange(file: UploadFile) {
  selectedFile.value = file.raw || null
}

async function onFileIngest() {
  if (!selectedFile.value) {
    ElMessage.warning('请选择文件')
    return
  }
  try {
    await store.ingestFile(selectedFile.value)
    ElMessage.success('文件分析完成，指数已更新')
    selectedFile.value = null
  } catch (e: any) {
    ElMessage.error(e.message || '文件分析失败')
  }
}

function onSelectionChange(rows: any[]) {
  selectedIds.value = rows.map(r => r.id)
}

async function onDelete(id: number) {
  try {
    await ElMessageBox.confirm('确定删除该记录？删除后将重新计算指数。', '确认删除', {
      confirmButtonText: '删除',
      cancelButtonText: '取消',
      type: 'warning',
    })
    await store.deleteRecord(id)
    ElMessage.success('删除成功')
  } catch (e: any) {
    if (e !== 'cancel') {
      ElMessage.error(e.message || '删除失败')
    }
  }
}

async function onBatchDelete() {
  if (selectedIds.value.length === 0) return
  try {
    await ElMessageBox.confirm(
      `确定删除选中的 ${selectedIds.value.length} 条记录？删除后将重新计算指数。`,
      '确认批量删除',
      { confirmButtonText: '删除', cancelButtonText: '取消', type: 'warning' }
    )
    await store.batchDelete(selectedIds.value)
    ElMessage.success('批量删除成功')
    selectedIds.value = []
  } catch (e: any) {
    if (e !== 'cancel') {
      ElMessage.error(e.message || '批量删除失败')
    }
  }
}

function onPageChange() {
  store.fetchRecords(pageSize.value, (currentPage.value - 1) * pageSize.value)
}

onMounted(() => {
  store.fetchRecords()
})
</script>

<style scoped>
.data-manage-view {
  padding-bottom: 24px;
}

.input-card {
  margin-bottom: 16px;
}

.text-input-section {
  padding: 8px 0;
}

.input-actions {
  margin-top: 16px;
  display: flex;
  gap: 12px;
}

.file-upload-section {
  padding: 16px 0;
}

.records-card {
  margin-bottom: 16px;
}

.records-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.records-title {
  font-size: 16px;
  font-weight: 600;
  color: #111827;
}

.records-actions {
  display: flex;
  gap: 8px;
}

.pagination-wrapper {
  margin-top: 16px;
  display: flex;
  justify-content: flex-end;
}
</style>
