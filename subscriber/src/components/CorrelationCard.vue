<template>
  <div class="card">
    <h3>温-湿-压皮尔逊相关性分析（样本数：{{ data?.sample_count ?? 0 }}）</h3>
    <p class="hint">TODO (模块 D)：使用 ECharts Heatmap 渲染 3×3 相关系数矩阵与散点图。</p>
    <ul class="insights">
      <li v-for="(item, idx) in data?.insights || []" :key="idx">{{ item }}</li>
    </ul>
  </div>
</template>

<script setup>
defineProps({ data: { type: Object, default: null } })
</script>

<style scoped>
.card { background: #1e293b; border: 1px solid #334155; border-radius: 10px; padding: 14px; }
h3 { margin: 0 0 8px; font-size: 15px; }
.hint { font-size: 12px; color: #94a3b8; }
.insights { margin: 8px 0 0; padding-left: 18px; font-size: 13px; color: #cbd5e1; }
</style>
