<template>
  <div class="home-view">
    <!-- Index Cards -->
    <el-row :gutter="16" class="card-row">
      <el-col :xs="12" :sm="8" :md="6" :lg="4" v-for="item in store.overview" :key="item.code">
        <el-card class="index-card" :style="{ borderTop: `4px solid ${getColor(item.code)}` }">
          <div class="card-label">{{ item.name }}</div>
          <div class="card-value">
            {{ formatValue(item.value) }}
            <span class="card-unit">{{ item.unit || '' }}</span>
          </div>
          <div class="card-desc">{{ item.explanation }}</div>
        </el-card>
      </el-col>
    </el-row>

    <!-- Trend Chart -->
    <el-row class="chart-row">
      <el-col :span="24">
        <el-card>
          <template #header>
            <div class="chart-header">
              <span class="chart-title">综合景气指数趋势</span>
              <el-radio-group v-model="timeRange" size="small" @change="onTimeRangeChange">
                <el-radio-button label="7">7天</el-radio-button>
                <el-radio-button label="30">30天</el-radio-button>
                <el-radio-button label="90">90天</el-radio-button>
              </el-radio-group>
            </div>
          </template>
          <v-chart class="trend-chart" :option="trendOption" autoresize />
        </el-card>
      </el-col>
    </el-row>

    <!-- Route Table -->
    <el-row class="table-row">
      <el-col :span="24">
        <el-card>
          <template #header>
            <div class="table-header">
              <span class="table-title">航线指数</span>
              <el-button type="primary" size="small" @click="store.recalculate()">
                <el-icon><el-icon-refresh /></el-icon>
                重算指数
              </el-button>
            </div>
          </template>
          <el-table :data="store.routes" stripe style="width: 100%">
            <el-table-column prop="route" label="航线" width="140" />
            <el-table-column prop="name" label="指标" width="160" />
            <el-table-column prop="value" label="值" width="120">
              <template #default="{ row }">
                <span class="value-cell">{{ row.value }}{{ row.unit || '' }}</span>
              </template>
            </el-table-column>
            <el-table-column prop="explanation" label="说明" />
          </el-table>
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { use } from 'echarts/core'
import { CanvasRenderer } from 'echarts/renderers'
import { LineChart } from 'echarts/charts'
import { GridComponent, TooltipComponent, LegendComponent, DataZoomComponent } from 'echarts/components'
import VChart from 'vue-echarts'
import { useAppStore } from '@/stores'

use([CanvasRenderer, LineChart, GridComponent, TooltipComponent, LegendComponent, DataZoomComponent])

const store = useAppStore()
const timeRange = ref('30')

const colorMap: Record<string, string> = {
  PI: '#3b82f6',
  CI: '#10b981',
  LFI: '#f59e0b',
  CSI: '#8b5cf6',
  DI: '#06b6d4',
  ULDI: '#ec4899',
  CEI: '#f59e0b',
}

function getColor(code: string) {
  return colorMap[code] || '#6b7280'
}

function formatValue(v: number) {
  return Number.isFinite(v) ? v.toFixed(2) : '-'
}

const trendOption = computed(() => {
  const cei = store.overview.find(i => i.code === 'CEI')
  const value = cei?.value ?? 0

  // Generate mock trend data based on current value
  const days = parseInt(timeRange.value)
  const dates: string[] = []
  const values: number[] = []
  const now = new Date()
  for (let i = days - 1; i >= 0; i--) {
    const d = new Date(now)
    d.setDate(d.getDate() - i)
    dates.push(`${d.getMonth() + 1}/${d.getDate()}`)
    // Simulate some variation around current value
    const variation = (Math.random() - 0.5) * 10
    values.push(Number((value + variation).toFixed(2)))
  }
  // Ensure last point matches current value
  values[values.length - 1] = value

  return {
    tooltip: { trigger: 'axis' },
    grid: { left: '3%', right: '4%', bottom: '10%', top: '10%', containLabel: true },
    xAxis: { type: 'category', data: dates, boundaryGap: false },
    yAxis: { type: 'value', min: (value: number) => Math.floor(value * 0.8) },
    dataZoom: [{ type: 'inside', start: 0, end: 100 }],
    series: [{
      name: '综合景气指数',
      type: 'line',
      data: values,
      smooth: true,
      symbol: 'circle',
      symbolSize: 8,
      lineStyle: { color: '#f59e0b', width: 3 },
      itemStyle: { color: '#f59e0b' },
      areaStyle: {
        color: {
          type: 'linear',
          x: 0, y: 0, x2: 0, y2: 1,
          colorStops: [
            { offset: 0, color: 'rgba(245, 158, 11, 0.3)' },
            { offset: 1, color: 'rgba(245, 158, 11, 0.02)' },
          ],
        },
      },
    }],
  }
})

function onTimeRangeChange() {
  // In a full implementation, this would fetch real historical data
}

onMounted(() => {
  store.fetchOverview()
  store.fetchRoutes()
})
</script>

<style scoped>
.home-view {
  padding-bottom: 24px;
}

.card-row {
  margin-bottom: 16px;
}

.index-card {
  margin-bottom: 16px;
  transition: transform 0.2s, box-shadow 0.2s;
}

.index-card:hover {
  transform: translateY(-4px);
  box-shadow: 0 12px 24px rgba(17, 24, 39, 0.1);
}

.card-label {
  color: #6b7280;
  font-size: 14px;
  margin-bottom: 8px;
}

.card-value {
  font-size: 32px;
  font-weight: 700;
  color: #111827;
  line-height: 1.2;
}

.card-unit {
  font-size: 16px;
  color: #6b7280;
  margin-left: 4px;
  font-weight: 400;
}

.card-desc {
  color: #9ca3af;
  font-size: 12px;
  margin-top: 8px;
  line-height: 1.4;
}

.chart-row {
  margin-bottom: 16px;
}

.chart-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.chart-title {
  font-size: 16px;
  font-weight: 600;
  color: #111827;
}

.trend-chart {
  height: 320px;
}

.table-row {
  margin-bottom: 16px;
}

.table-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.table-title {
  font-size: 16px;
  font-weight: 600;
  color: #111827;
}

.value-cell {
  font-weight: 600;
  color: #111827;
}
</style>
