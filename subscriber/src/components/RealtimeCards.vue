<template>
  <div class="cards" v-if="zone">
    <div class="metric">
      <div class="label">当前温度 ({{ zone.zone_id }})</div>
      <div class="val">{{ zone.latest?.temperature ?? '--' }} ℃</div>
    </div>
    <div class="metric">
      <div class="label">相对湿度</div>
      <div class="val">{{ zone.latest?.humidity ?? '--' }} %</div>
    </div>
    <div class="metric">
      <div class="label">大气压强</div>
      <div class="val">{{ zone.latest?.pressure ?? '--' }} hPa</div>
    </div>
  </div>
</template>

<script setup>
defineProps({ zone: { type: Object, default: null } })
</script>

<style scoped>
.cards { display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; }
.metric { background: #1e293b; border: 1px solid #334155; border-radius: 10px; padding: 14px; }
.label { font-size: 12px; color: #94a3b8; }
.val { font-size: 24px; font-weight: 700; margin-top: 6px; color: #38bdf8; }
</style>
