/**
 * Realistic Mock Data matching docs/interface_spec.md & actual dataset statistics
 * so Member D can design and test all charts/maps before Member C finishes the API.
 */

export const MOCK_ZONES = [
  {
    zone_id: 'Zone_A',
    name: '安楼北侧基准站',
    area: '教学科研区',
    x: 270,
    y: 190,
    status: 'online',
    alert_level: 'normal',
    latest: { temperature: 9.2, humidity: 72.0, pressure: 1013.0, timestamp: '2014-03-15T12:00:00' }
  },
  {
    zone_id: 'Zone_B',
    name: '生态温室实验站',
    area: '南侧绿地与大棚区',
    x: 540,
    y: 330,
    status: 'online',
    alert_level: 'warning',
    latest: { temperature: 22.8, humidity: 93.5, pressure: 1012.2, timestamp: '2014-03-15T12:00:00' }
  },
  {
    zone_id: 'Zone_C',
    name: '博楼屋顶气象站',
    area: '高层开阔通风区',
    x: 560,
    y: 140,
    status: 'online',
    alert_level: 'critical',
    latest: { temperature: 7.8, humidity: 88.0, pressure: 994.2, timestamp: '2014-03-15T12:00:00' }
  }
]

export const MOCK_PREDICT = {
  zone_id: 'Zone_A',
  metric: 'temperature',
  model: 'poly',
  metrics: { rmse: 0.38, mae: 0.29, r2: 0.94 },
  history: [
    { timestamp: '2014-03-15T08:00:00', value: 6.0 },
    { timestamp: '2014-03-15T08:20:00', value: 6.5 },
    { timestamp: '2014-03-15T08:50:00', value: 7.2 },
    { timestamp: '2014-03-15T09:00:00', value: 7.5 },
    { timestamp: '2014-03-15T09:20:00', value: 8.1 },
    { timestamp: '2014-03-15T09:50:00', value: 8.8 },
    { timestamp: '2014-03-15T10:00:00', value: 9.2 }
  ],
  fitted: [
    { timestamp: '2014-03-15T08:00:00', value: 6.1 },
    { timestamp: '2014-03-15T08:20:00', value: 6.6 },
    { timestamp: '2014-03-15T08:50:00', value: 7.1 },
    { timestamp: '2014-03-15T09:00:00', value: 7.6 },
    { timestamp: '2014-03-15T09:20:00', value: 8.2 },
    { timestamp: '2014-03-15T09:50:00', value: 8.7 },
    { timestamp: '2014-03-15T10:00:00', value: 9.1 }
  ],
  forecast: [
    { timestamp: '2014-03-15T10:20:00', value: 9.6 },
    { timestamp: '2014-03-15T10:40:00', value: 10.1 },
    { timestamp: '2014-03-15T11:00:00', value: 10.5 },
    { timestamp: '2014-03-15T11:20:00', value: 10.8 }
  ]
}

export const MOCK_CORRELATION = {
  zone_id: 'Zone_A',
  sample_count: 280,
  matrix: {
    temperature: { temperature: 1.0, humidity: -0.53, pressure: 0.09 },
    humidity: { temperature: -0.53, humidity: 1.0, pressure: -0.27 },
    pressure: { temperature: 0.09, humidity: -0.27, pressure: 1.0 }
  },
  insights: [
    '温度与相对湿度呈显著负相关 (r = -0.53)，升温伴随相对湿度下降',
    '湿度与气压呈弱负相关 (r = -0.27)，低气压时段易出现高湿天气'
  ]
}

export const MOCK_ALERTS = [
  {
    id: 1,
    zone_id: 'Zone_C',
    metric_type: 'composite',
    value: 994.2,
    threshold: 998.0,
    level: 'critical',
    rule_code: 'STORM_PRECURSOR',
    message: '强降水/天气突变前兆：气压 994.2 hPa 且湿度 88.0%',
    timestamp: '2014-03-15T12:00:00'
  },
  {
    id: 2,
    zone_id: 'Zone_B',
    metric_type: 'humidity',
    value: 93.5,
    threshold: 92.0,
    level: 'warning',
    rule_code: 'HIGH_HUMIDITY',
    message: '高湿凝露预警：humidity = 93.5RH%（阈值 >= 92.0RH%）',
    timestamp: '2014-03-15T11:50:00'
  }
]
