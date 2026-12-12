<template>
  <div class="dashboard">
    <header class="topbar">
      <div>
        <h1>智慧微气候分布式监测与预测大屏</h1>
        <span class="subtitle">MQTT Subscriber + Data Analytics Console</span>
      </div>
      <div class="controls">
        <label>
          Broker WS:
          <input v-model="brokerWsUrl" placeholder="ws://127.0.0.1:9001" />
        </label>
        <label>
          Processor API:
          <input v-model="apiUrl" placeholder="http://127.0.0.1:8000" />
        </label>
        <label class="toggle">
          <input type="checkbox" v-model="mockMode" /> Mock 演示模式
        </label>
        <button @click="connectAll">{{ connected ? '已连接' : '连接系统' }}</button>
      </div>
    </header>

    <main class="grid">
      <section class="panel left">
        <TopicManager :topics="activeTopics" :msgCount="msgCount" />
        <ZoneMap
          :zones="zones"
          :selectedZoneId="selectedZoneId"
          @select="(id) => (selectedZoneId = id)"
        />
        <AlertFeed :alerts="alerts" />
      </section>

      <section class="panel right">
        <RealtimeCards :zone="currentZone" />
        <ForecastChart :data="predictData" />
        <CorrelationCard :data="correlationData" />
      </section>
    </main>
  </div>
</template>

<script setup>
import { computed, ref } from 'vue'
import TopicManager from './components/TopicManager.vue'
import ZoneMap from './components/ZoneMap.vue'
import RealtimeCards from './components/RealtimeCards.vue'
import ForecastChart from './components/ForecastChart.vue'
import CorrelationCard from './components/CorrelationCard.vue'
import AlertFeed from './components/AlertFeed.vue'
import { MOCK_ALERTS, MOCK_CORRELATION, MOCK_PREDICT, MOCK_ZONES } from './services/mockData'
import { MqttService } from './services/mqttService'
import { ProcessorApi } from './services/apiService'

const brokerWsUrl = ref('ws://127.0.0.1:9001')
const apiUrl = ref('http://127.0.0.1:8000')
const mockMode = ref(true)
const connected = ref(false)
const msgCount = ref(0)

const activeTopics = ref(['microclimate/+/temperature', 'microclimate/+/humidity', 'microclimate/+/pressure', 'microclimate/+/meta', 'microclimate/+/alert'])
const zones = ref([...MOCK_ZONES])
const selectedZoneId = ref('Zone_A')
const predictData = ref(MOCK_PREDICT)
const correlationData = ref(MOCK_CORRELATION)
const alerts = ref([...MOCK_ALERTS])

const currentZone = computed(
  () => zones.value.find((z) => z.zone_id === selectedZoneId.value) || zones.value[0]
)

const mqttService = new MqttService()
const api = new ProcessorApi(apiUrl.value)

async function connectAll() {
  if (mockMode.value) {
    connected.value = true
    return
  }
  api.setBaseUrl(apiUrl.value)
  mqttService.connect(brokerWsUrl.value, {
    onConnect: () => {
      connected.value = true
      activeTopics.value.forEach((t) => mqttService.subscribe(t))
    },
    onClose: () => (connected.value = false),
    onMessage: ({ count }) => {
      msgCount.value = count
      // TODO (模块 D): 按 docs/interface_spec.md 更新对应区域实时数值与告警列表
    }
  })
}
</script>

<style scoped>
.dashboard { padding: 16px 20px; }
.topbar { display: flex; justify-content: space-between; align-items: center; gap: 12px; padding-bottom: 14px; border-bottom: 1px solid #334155; flex-wrap: wrap; }
.topbar h1 { margin: 0; font-size: 20px; color: #f8fafc; }
.subtitle { font-size: 12px; color: #94a3b8; }
.controls { display: flex; gap: 10px; align-items: center; flex-wrap: wrap; font-size: 13px; }
.controls input[type='text'], .controls input:not([type]) { background: #1e293b; border: 1px solid #475569; color: #e2e8f0; padding: 5px 8px; border-radius: 6px; width: 170px; }
.controls button { background: #0ea5e9; color: #0f172a; font-weight: 600; border: none; padding: 6px 14px; border-radius: 6px; cursor: pointer; }
.grid { display: grid; grid-template-columns: 1fr 1.25fr; gap: 16px; margin-top: 16px; }
.panel { display: flex; flex-direction: column; gap: 16px; }
</style>
