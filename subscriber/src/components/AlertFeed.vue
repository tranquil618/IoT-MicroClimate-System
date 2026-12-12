<template>
  <div class="card">
    <h3>异常告警日志（{{ alerts.length }}）</h3>
    <ul class="feed">
      <li v-for="a in alerts" :key="a.id" :class="['item', a.level]">
        <b>[{{ a.zone_id }}]</b> {{ a.message }}
        <span class="ts">{{ a.timestamp }}</span>
      </li>
    </ul>
  </div>
</template>

<script setup>
defineProps({ alerts: { type: Array, default: () => [] } })
</script>

<style scoped>
.card { background: #1e293b; border: 1px solid #334155; border-radius: 10px; padding: 14px; }
h3 { margin: 0 0 8px; font-size: 15px; }
.feed { list-style: none; padding: 0; margin: 0; display: flex; flex-direction: column; gap: 8px; }
.item { font-size: 13px; padding: 8px 10px; border-radius: 6px; background: #0f172a; border-left: 3px solid #38bdf8; }
.item.warning { border-left-color: #f59e0b; }
.item.critical { border-left-color: #ef4444; }
.ts { display: block; font-size: 11px; color: #94a3b8; margin-top: 2px; }
</style>
