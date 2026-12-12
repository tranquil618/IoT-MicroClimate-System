<template>
  <div class="card">
    <h3>交互式地理位置视图（当前选中：{{ selectedZoneId }}）</h3>
    <p class="hint">TODO (模块 D)：结合 ECharts registerMap 加载 public/campus_map.svg，按告警等级渲染点位并支持点击切换。</p>
    <div class="zone-list">
      <button
        v-for="z in zones"
        :key="z.zone_id"
        :class="['zone-btn', { active: z.zone_id === selectedZoneId }]"
        @click="$emit('select', z.zone_id)"
      >
        {{ z.zone_id }} · {{ z.name }} ({{ z.alert_level }})
      </button>
    </div>
  </div>
</template>

<script setup>
defineProps({
  zones: { type: Array, default: () => [] },
  selectedZoneId: { type: String, default: 'Zone_A' }
})
defineEmits(['select'])
</script>

<style scoped>
.card { background: #1e293b; border: 1px solid #334155; border-radius: 10px; padding: 14px; }
h3 { margin: 0 0 8px; font-size: 15px; }
.hint { margin: 0 0 10px; font-size: 12px; color: #94a3b8; }
.zone-list { display: flex; flex-wrap: wrap; gap: 8px; }
.zone-btn { background: #0f172a; color: #e2e8f0; border: 1px solid #475569; border-radius: 8px; padding: 8px 12px; cursor: pointer; }
.zone-btn.active { border-color: #38bdf8; background: #0c4a6e; }
</style>
