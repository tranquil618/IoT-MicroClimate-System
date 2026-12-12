<template>
  <div class="card">
    <h3>Topic 动态订阅管理（接收计数：{{ msgCount }}）</h3>
    <p class="hint">TODO (模块 D)：实现勾选/输入 Topic 动态 subscribe / unsubscribe 与延迟展示。</p>
    <div class="tags">
      <span v-for="t in topics" :key="t" class="tag">{{ t }}</span>
    </div>
  </div>
</template>

<script setup>
defineProps({
  topics: { type: Array, default: () => [] },
  msgCount: { type: Number, default: 0 }
})
</script>

<style scoped>
.card { background: #1e293b; border: 1px solid #334155; border-radius: 10px; padding: 14px; }
h3 { margin: 0 0 8px; font-size: 15px; }
.hint { margin: 0 0 10px; font-size: 12px; color: #94a3b8; }
.tags { display: flex; flex-wrap: wrap; gap: 6px; }
.tag { background: #0f172a; border: 1px solid #38bdf8; color: #7dd3fc; padding: 3px 8px; border-radius: 6px; font-size: 12px; }
</style>
