/**
 * HTTP REST API client for Module C (Processor).
 * Strictly follows docs/interface_spec.md Section 4.
 */

export class ProcessorApi {
  constructor(baseUrl = 'http://127.0.0.1:8000') {
    this.setBaseUrl(baseUrl)
  }

  setBaseUrl(url) {
    this.baseUrl = url.replace(/\/+$/, '')
  }

  async _get(path, params = {}) {
    const url = new URL(`${this.baseUrl}/api/v1${path}`)
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== '') {
        url.searchParams.set(k, String(v))
      }
    })
    const resp = await fetch(url.toString())
    const json = await resp.json()
    if (json.code !== 0) {
      throw new Error(json.message || `API error ${json.code}`)
    }
    return json.data
  }

  getHealth() {
    return this._get('/health')
  }

  getZones() {
    return this._get('/zones')
  }

  getHistory(zoneId, metric, limit = 200) {
    return this._get('/history', { zone_id: zoneId, metric, limit })
  }

  getPredict(zoneId, metric, { window = 72, horizon = 12, model = 'poly' } = {}) {
    return this._get('/predict', { zone_id: zoneId, metric, window, horizon, model })
  }

  getCorrelation(zoneId, window = 300) {
    return this._get('/correlation', { zone_id: zoneId, window })
  }

  getAlerts({ zoneId, level, limit = 50 } = {}) {
    return this._get('/alerts', { zone_id: zoneId, level, limit })
  }

  getExportCsvUrl({ zoneId, metric } = {}) {
    const url = new URL(`${this.baseUrl}/api/v1/export/csv`)
    if (zoneId) url.searchParams.set('zone_id', zoneId)
    if (metric) url.searchParams.set('metric', metric)
    return url.toString()
  }
}
