<template>
  <div class="trend-view">
    <!-- Controls -->
    <el-card class="control-card">
      <div class="control-row">
        <div class="control-group">
          <span class="control-label">时间范围：</span>
          <el-radio-group v-model="timeRange" size="small" @change="updateCharts">
            <el-radio-button label="7">近7天</el-radio-button>
            <el-radio-button label="30">近30天</el-radio-button>
            <el-radio-button label="90">近90天</el-radio-button>
          </el-radio-group>
        </div>
        <div class="control-group">
          <span class="control-label">指数选择：</span>
          <el-checkbox-group v-model="selectedCodes" size="small" @change="updateCharts">
            <el-checkbox-button label="PI">运价指数</el-checkbox-button>
            <el-checkbox-button label="CI">容量指数</el-checkbox-button>
            <el-checkbox-button label="LFI">载运率</el-checkbox-button>
            <el-checkbox-button label="CSI">货物结构</el-checkbox-button>
            <el-checkbox-button label="CEI">综合景气</el-checkbox-button>
          </el-checkbox-group>
        </div>
      </div>
    </el-card>

    <!-- Multi-line Trend Chart -->
    <el-row class="chart-row">
      <el-col :span="24">
        <el-card>
          <template #header>
            <span class="chart-title">多指数对比趋势</span>
          </template>
          <v-chart class="multi-chart" :option="multiLineOption" autoresize />
        </el-card>
      </el-col>
    </el-row>

    <!-- Change Bar Chart -->
    <el-row class="chart-row">
      <el-col :span="24">
        <el-card>
          <template #header>
            <span class="chart-title">指数变化幅度</span>
          </template>
          <v-chart class="bar-chart" :option="changeBarOption" autoresize />
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { use } from 'echarts/core'
import { CanvasRenderer } from 'echarts/renderers'
import { LineChart, BarChart } from 'echarts/charts'
import { GridComponent, TooltipComponent, LegendComponent, DataZoomComponent } from 'echarts/components'
import VChart from 'vue-echarts'
import { useAppStore } from '@/stores'

use([CanvasRenderer, LineChart, BarChart, GridComponent, TooltipComponent, LegendComponent, DataZoomComponent])

const store = useAppStore()
const timeRange = ref('30')
const selectedCodes = ref(['PI', 'CEI'])

const colorMap: Record<string, string> = {
  PI: '#3b82f6',
  CI: '#10b981',
  LFI: '#f59e0b',
  CSI: '#8b5cf6',
  DI: '#06b6d4',
  ULDI: '#ec4899',
  CEI: '#f59e0b',
}

const nameMap: Record<string, string> = {
  PI: '运价指数',
  CI: '容量指数',
  LFI: '载运率指数',
  CSI: '货物结构指数',
  DI: '密度指数',
  ULDI: 'ULD利用效率',
  CEI: '综合景气指数',
}

function generateMockTrend(code: string, days: number) {
  const item = store.overview.find(i => i.code === code)
  const baseValue = item?.value ?? 100
  const dates: string[] = []
  const values: number[] = []
  const now = new Date()

  for (let i = days - 1; i >= 0; i--) {
    const d = new Date(now)
    d.setDate(d.getDate() - i)
    dates.push(`${d.getMonth() + 1}/${d.getDate()}`)
    const variation = (Math.random() - 0.5) * (baseValue * 0.15)
    values.push(Number((baseValue + variation).toFixed(2)))
  }
  values[values.length - 1] = baseValue
  return { dates, values }
}

const multiLineOption = computed(() => {
  const days = parseInt(timeRange.value)
  const firstCode = selectedCodes.value[0] || 'CEI'
  const { dates } = generateMockTrend(firstCode, days)

  const series = selectedCodes.value.map(code => {
    const { values } = generateMockTrend(code, days)
    return {
      name: nameMap[code] || code,
      type: 'line',
      data: values,
      smooth: true,
      symbol: 'circle',
      symbolSize: 6,
      lineStyle: { color: colorMap[code], width: 2.5 },
      itemStyle: { color: colorMap[code] },
    }
  })

  return {
    tooltip: { trigger: 'axis' },
    legend: { data: series.map(s => s.name), bottom: 0 },
    grid: { left: '3%', right: '4%', bottom: '15%', top: '10%', containLabel: true },
    xAxis: { type: 'category', data: dates, boundaryGap: false },
    yAxis: { type: 'value' },
    dataZoom: [{ type: 'inside', start: 0, end: 100 }],
    series,
  }
})

const changeBarOption = computed(() => {
  const codes = selectedCodes.value.length > 0 ? selectedCodes.value : ['PI', 'CI', 'LFI', 'CSI', 'CEI']
  const data = codes.map(code => {
    const item = store.overview.find(i => i.code === code)
    const value = item?.value ?? 0
    // Simulate change from previous period
    const change = (Math.random() - 0.4) * 15
    return {
      name: nameMap[code] || code,
      value: Number(change.toFixed(2)),
      current: value,
    }
  })

  return {
    tooltip: {
      trigger: 'axis',
      formatter: (params: any) => {
        const p = params[0]
        const d = data[p.dataIndex]
        if (!d) return ''
        return `${d.name}<br/>变化: ${d.value > 0 ? '+' : ''}${d.value}%<br/>当前值: ${d.current}`
      },
    },
    grid: { left: '3%', right: '4%', bottom: '5%', top: '10%', containLabel: true },
    xAxis: { type: 'category', data: data.map(d => d.name) },
    yAxis: { type: 'value', axisLabel: { formatter: '{value}%' } },
    series: [{
      type: 'bar',
      data: data.map(d => ({
        value: d.value,
        itemStyle: {
          color: d.value >= 0 ? '#10b981' : '#ef4444',
        },
      })),
      barWidth: '50%',
    }],
  }
})

function updateCharts() {
  // Trigger re-computation
}

onMounted(() => {
  store.fetchOverview()
})
</script>

<style scoped>
.trend-view {
  padding-bottom: 24px;
}

.control-card {
  margin-bottom: 16px;
}

.control-row {
  display: flex;
  flex-wrap: wrap;
  gap: 24px;
  align-items: center;
}

.control-group {
  display: flex;
  align-items: center;
  gap: 8px;
}

.control-label {
  font-size: 14px;
  color: #4b5563;
  font-weight: 500;
}

.chart-row {
  margin-bottom: 16px;
}

.chart-title {
  font-size: 16px;
  font-weight: 600;
  color: #111827;
}

.multi-chart {
  height: 360px;
}

.bar-chart {
  height: 300px;
}
</style>
