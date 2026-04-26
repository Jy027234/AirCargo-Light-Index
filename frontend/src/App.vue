<template>
  <div class="app-wrapper">
    <el-header class="app-header">
      <div class="header-content">
        <div class="brand">
          <el-icon size="24" color="#fff"><el-icon-eleme /></el-icon>
          <span class="brand-title">AirCargo Light Index</span>
        </div>
        <el-menu
          :default-active="activeMenu"
          mode="horizontal"
          background-color="#111827"
          text-color="#fff"
          active-text-color="#60a5fa"
          :ellipsis="false"
          router
          class="nav-menu"
        >
          <el-menu-item index="/">
            <el-icon><el-icon-data-analysis /></el-icon>
            <span>仪表盘</span>
          </el-menu-item>
          <el-menu-item index="/data">
            <el-icon><el-icon-document /></el-icon>
            <span>数据管理</span>
          </el-menu-item>
          <el-menu-item index="/trend">
            <el-icon><el-icon-trend-charts /></el-icon>
            <span>指数趋势</span>
          </el-menu-item>
          <el-menu-item index="/governance">
            <el-icon><el-icon-check /></el-icon>
            <span>解析治理</span>
            <el-badge v-if="store.pendingReviewCount > 0" :value="store.pendingReviewCount" class="nav-badge" />
          </el-menu-item>
        </el-menu>
      </div>
    </el-header>

    <el-main class="app-main">
      <router-view />
    </el-main>

    <el-footer class="app-footer">
      <span>AirCargo Light Index v1.0.0 — 轻量化航空货运指数计算系统</span>
    </el-footer>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import { useAppStore } from '@/stores'

const route = useRoute()
const store = useAppStore()
const activeMenu = computed(() => route.path)

onMounted(() => {
  store.fetchReviewQueue('pending', 0, 1)
})
</script>

<style scoped>
.app-wrapper {
  min-height: 100vh;
  display: flex;
  flex-direction: column;
  background: #f3f4f6;
}

.app-header {
  background: #111827;
  padding: 0;
  height: 64px;
  position: sticky;
  top: 0;
  z-index: 100;
}

.header-content {
  max-width: 1400px;
  margin: 0 auto;
  display: flex;
  align-items: center;
  justify-content: space-between;
  height: 100%;
  padding: 0 24px;
}

.brand {
  display: flex;
  align-items: center;
  gap: 12px;
}

.brand-title {
  color: #fff;
  font-size: 20px;
  font-weight: 700;
  letter-spacing: 0.5px;
}

.nav-menu {
  border-bottom: none;
}

.nav-badge {
  margin-left: 6px;
}

.app-main {
  flex: 1;
  max-width: 1400px;
  width: 100%;
  margin: 0 auto;
  padding: 24px;
}

.app-footer {
  background: #fff;
  text-align: center;
  color: #9ca3af;
  font-size: 13px;
  padding: 16px;
  border-top: 1px solid #e5e7eb;
}
</style>
