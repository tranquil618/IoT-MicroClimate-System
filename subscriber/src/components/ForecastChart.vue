<template>
  <div class="card">
    <h3>历史走势与预测拟合对比图（RMSE: {{ data?.metrics?.rmse ?? '--' }} | R²: {{ data?.metrics?.r2 ?? '--' }}）</h3>
    <p class="hint">TODO (模块 D)：使用 ECharts 绘制 history 实线 + fitted 拟合线 + forecast 虚线，支持切换指标与模型。</p>
  </div>
</template>

<script setup>
defineProps({ data: { type: Object, default: null } })
</script>

<style scoped>
.card { background: #1e293b; border: 1px solid #334155; border-radius: 10px; padding: 14px; min-height: 200px; }
h3 { margin: 0 0 8px; font-size: 15px; }
.hint { font-size: 12px; color: #94a3b8; }
</style>
