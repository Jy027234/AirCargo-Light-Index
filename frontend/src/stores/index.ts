import { ref, computed } from 'vue'
import { defineStore } from 'pinia'
import type { IndexItem, RouteItem, RecordItem, TrendPoint, ParseJobItem, ParseResultItem, ReviewQueueItem, GovernanceStats } from '@/types'
import client, { retryRequest } from '@/api/client'

interface CacheEntry<T> {
  data: T
  timestamp: number
}

const CACHE_TTL_MS = 30000 // 30 seconds cache

function isCacheValid<T>(entry: CacheEntry<T> | null): entry is CacheEntry<T> {
  if (!entry) return false
  return Date.now() - entry.timestamp < CACHE_TTL_MS
}

export const useAppStore = defineStore('app', () => {
  // State
  const overview = ref<IndexItem[]>([])
  const routes = ref<RouteItem[]>([])
  const records = ref<RecordItem[]>([])
  const totalRecords = ref(0)
  const history = ref<TrendPoint[]>([])
  const loading = ref(false)

  // Localized loading states
  const loadingOverview = ref(false)
  const loadingRoutes = ref(false)
  const loadingRecords = ref(false)
  const loadingHistory = ref(false)
  const loadingIngest = ref(false)
  const loadingRecalc = ref(false)
  const loadingGovernance = ref(false)

  // Governance state
  const parseJobs = ref<ParseJobItem[]>([])
  const totalJobs = ref(0)
  const parseResults = ref<ParseResultItem[]>([])
  const reviewQueue = ref<ReviewQueueItem[]>([])
  const totalReviews = ref(0)
  const govStats = ref<GovernanceStats | null>(null)

  // Cache
  let _overviewCache: CacheEntry<IndexItem[]> | null = null
  let _routesCache: CacheEntry<RouteItem[]> | null = null
  let _recordsCache: CacheEntry<RecordItem[]> | null = null

  // Getters
  const hasData = computed(() => overview.value.length > 0)
  const pendingReviewCount = computed(() => reviewQueue.value.filter(r => r.status === 'pending').length)
  const isAnyLoading = computed(() =>
    loadingOverview.value || loadingRoutes.value || loadingRecords.value ||
    loadingHistory.value || loadingIngest.value || loadingRecalc.value || loadingGovernance.value
  )

  // Actions
  async function fetchOverview(useCache = true) {
    if (useCache && isCacheValid(_overviewCache)) {
      overview.value = _overviewCache.data
      return
    }
    loadingOverview.value = true
    try {
      const res = await retryRequest({ method: 'get', url: '/index/overview' })
      overview.value = (res as any).data.data || []
      _overviewCache = { data: overview.value, timestamp: Date.now() }
    } finally {
      loadingOverview.value = false
    }
  }

  async function fetchRoutes(useCache = true) {
    if (useCache && isCacheValid(_routesCache)) {
      routes.value = _routesCache.data
      return
    }
    loadingRoutes.value = true
    try {
      const res = await retryRequest({ method: 'get', url: '/index/routes' })
      routes.value = (res as any).data.data || []
      _routesCache = { data: routes.value, timestamp: Date.now() }
    } finally {
      loadingRoutes.value = false
    }
  }

  async function fetchRecords(limit = 200, offset = 0, useCache = true) {
    const cacheKey = `${limit}-${offset}`
    if (useCache && isCacheValid(_recordsCache)) {
      records.value = _recordsCache.data
      return
    }
    loadingRecords.value = true
    try {
      const res = await retryRequest({ method: 'get', url: '/records', params: { limit, offset } })
      records.value = (res as any).data.data || []
      totalRecords.value = (res as any).data.total || 0
      _recordsCache = { data: records.value, timestamp: Date.now() }
    } finally {
      loadingRecords.value = false
    }
  }

  async function fetchHistory(code?: string, days = 30) {
    loadingHistory.value = true
    try {
      const res = await retryRequest({ method: 'get', url: '/index/history', params: { code, days } })
      history.value = (res as any).data.data || []
    } finally {
      loadingHistory.value = false
    }
  }

  async function ingestText(text: string, sourceType = 'mixed') {
    loadingIngest.value = true
    try {
      await client.post('/ingest/text', {
        source_name: 'manual',
        source_type: sourceType,
        raw_text: text,
      })
      invalidateCache()
      await Promise.all([fetchOverview(false), fetchRoutes(false), fetchRecords(200, 0, false)])
    } finally {
      loadingIngest.value = false
    }
  }

  async function ingestFile(file: File, sourceType = 'mixed') {
    loadingIngest.value = true
    try {
      const formData = new FormData()
      formData.append('file', file)
      formData.append('source_type', sourceType)
      await client.post('/ingest/file', formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
      })
      invalidateCache()
      await Promise.all([fetchOverview(false), fetchRoutes(false), fetchRecords(200, 0, false)])
    } finally {
      loadingIngest.value = false
    }
  }

  async function deleteRecord(id: number) {
    await client.delete(`/records/${id}`)
    invalidateCache()
    await Promise.all([fetchOverview(false), fetchRoutes(false), fetchRecords(200, 0, false)])
  }

  async function batchDelete(ids: number[]) {
    await client.post('/records/batch-delete', { ids })
    invalidateCache()
    await Promise.all([fetchOverview(false), fetchRoutes(false), fetchRecords(200, 0, false)])
  }

  async function recalculate() {
    loadingRecalc.value = true
    try {
      await client.post('/index/recalculate')
      invalidateCache()
      await Promise.all([fetchOverview(false), fetchRoutes(false)])
    } finally {
      loadingRecalc.value = false
    }
  }

  // Governance actions
  async function fetchParseJobs(status?: string, skip = 0, limit = 20) {
    loadingGovernance.value = true
    try {
      const res = await retryRequest({ method: 'get', url: '/governance/jobs', params: { status, skip, limit } })
      parseJobs.value = (res as any).data.data || []
      totalJobs.value = (res as any).data.total || 0
    } finally {
      loadingGovernance.value = false
    }
  }

  async function fetchParseResults(jobId: number, status?: string) {
    loadingGovernance.value = true
    try {
      const res = await retryRequest({ method: 'get', url: `/governance/jobs/${jobId}/results`, params: { status } })
      parseResults.value = (res as any).data.data || []
    } finally {
      loadingGovernance.value = false
    }
  }

  async function fetchReviewQueue(status = 'pending', skip = 0, limit = 50) {
    loadingGovernance.value = true
    try {
      const res = await retryRequest({ method: 'get', url: '/governance/reviews', params: { status, skip, limit } })
      reviewQueue.value = (res as any).data.data || []
      totalReviews.value = (res as any).data.total || 0
    } finally {
      loadingGovernance.value = false
    }
  }

  async function reviewAction(itemId: number, action: string, correctedValue?: string, reviewNotes?: string) {
    await client.post(`/governance/reviews/${itemId}/action`, {
      action,
      corrected_value: correctedValue,
      review_notes: reviewNotes,
      reviewed_by: 'admin',
    })
    await fetchReviewQueue()
    await fetchGovernanceStats()
  }

  async function batchReviewAction(itemIds: number[], action: string) {
    await client.post('/governance/reviews/batch-action', {
      item_ids: itemIds,
      action,
      reviewed_by: 'admin',
    })
    await fetchReviewQueue()
    await fetchGovernanceStats()
  }

  async function approveResult(resultId: number) {
    await client.post(`/governance/results/${resultId}/approve`)
    invalidateCache()
    await fetchReviewQueue()
    await Promise.all([fetchOverview(false), fetchRoutes(false), fetchRecords(200, 0, false)])
  }

  async function rejectResult(resultId: number) {
    await client.post(`/governance/results/${resultId}/reject`)
    await fetchReviewQueue()
  }

  async function correctResult(resultId: number, correctedFields: Record<string, any>) {
    await client.post(`/governance/results/${resultId}/correct`, correctedFields)
    invalidateCache()
    await fetchReviewQueue()
    await Promise.all([fetchOverview(false), fetchRoutes(false), fetchRecords(200, 0, false)])
  }

  async function fetchGovernanceStats() {
    const res = await client.get('/governance/stats')
    govStats.value = res.data
  }

  function invalidateCache() {
    _overviewCache = null
    _routesCache = null
    _recordsCache = null
  }

  return {
    overview,
    routes,
    records,
    totalRecords,
    history,
    loading,
    loadingOverview,
    loadingRoutes,
    loadingRecords,
    loadingHistory,
    loadingIngest,
    loadingRecalc,
    loadingGovernance,
    hasData,
    parseJobs,
    totalJobs,
    parseResults,
    reviewQueue,
    totalReviews,
    govStats,
    pendingReviewCount,
    isAnyLoading,
    fetchOverview,
    fetchRoutes,
    fetchRecords,
    fetchHistory,
    ingestText,
    ingestFile,
    deleteRecord,
    batchDelete,
    recalculate,
    fetchParseJobs,
    fetchParseResults,
    fetchReviewQueue,
    reviewAction,
    batchReviewAction,
    approveResult,
    rejectResult,
    correctResult,
    fetchGovernanceStats,
    invalidateCache,
  }
})
