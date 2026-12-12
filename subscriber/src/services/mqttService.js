/**
 * MQTT over WebSocket service (Module D).
 * Connects directly to Eclipse Mosquitto ws://<broker_ip>:9001 for real-time
 * topic subscription management, live readings, zone meta updates, and alerts.
 */
import mqtt from 'mqtt'

export class MqttService {
  constructor() {
    this.client = null
    this.subscriptions = new Set()
    this.messageCount = 0
  }

  connect(wsUrl, { onConnect, onClose, onError, onMessage } = {}) {
    this.disconnect()
    this.client = mqtt.connect(wsUrl, {
      clientId: `microclimate-sub-${Math.random().toString(16).slice(2, 8)}`,
      reconnectPeriod: 3000,
      keepalive: 60
    })

    this.client.on('connect', () => {
      // Re-subscribe active topics on reconnect
      for (const topic of this.subscriptions) {
        this.client.subscribe(topic, { qos: 1 })
      }
      onConnect?.()
    })

    this.client.on('close', () => onClose?.())
    this.client.on('error', (err) => onError?.(err))

    this.client.on('message', (topic, payloadBuffer) => {
      this.messageCount += 1
      try {
        const payload = JSON.parse(payloadBuffer.toString('utf-8'))
        onMessage?.({
          topic,
          payload,
          receivedAt: new Date().toISOString(),
          count: this.messageCount
        })
      } catch (e) {
        console.warn('[MQTT] Non-JSON payload ignored:', topic, e)
      }
    })
  }

  subscribe(topic) {
    this.subscriptions.add(topic)
    if (this.client?.connected) {
      this.client.subscribe(topic, { qos: 1 })
    }
  }

  unsubscribe(topic) {
    this.subscriptions.delete(topic)
    if (this.client?.connected) {
      this.client.unsubscribe(topic)
    }
  }

  disconnect() {
    if (this.client) {
      this.client.end(true)
      this.client = null
    }
  }
}
