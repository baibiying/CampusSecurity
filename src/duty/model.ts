export interface CameraDef {
  id: string
  name: string
  lng: number
  lat: number
  scene: 'post'
}

export interface Landmark {
  name: string
  lng: number
  lat: number
}

export interface SceneDef {
  id: string
  group: string
  label: string
  hint: string
  cameraId: string
  shouldAlert: boolean
  /** 观察满这么多“演示分钟”再决定报不报。1 秒 = 1 分钟 */
  wait: number
  ruleKey: RuleKey
  seeing: string
  quietReason: string
  taskTitle: string
  taskDetail: string
}

export type RuleKey = 'away' | 'phone' | 'missing'

export interface Rules {
  away: number
  phone: number
  missing: number
}

export const defaultRules: Rules = {
  away: 2,
  phone: 2,
  missing: 6,
}

export const staff = [
  { id: 's1', name: '刘海峰', role: '安保员', area: '永联花园' },
  { id: 's2', name: '马超', role: '安保员', area: '永联新村' },
  { id: 's3', name: '何丽', role: '物业值班', area: '楼道保洁' },
  { id: 's4', name: '蒋涛', role: '项目主管', area: '全域' },
  { id: 's5', name: '沈军', role: '学校驻点', area: '校门' },
]

export const schoolCameras: CameraDef[] = [
  { id: 'g1', name: '永联校区正门', lng: 120.706392, lat: 31.849677, scene: 'post' },
  { id: 'g2', name: '永联校区侧门', lng: 120.70715, lat: 31.84985, scene: 'post' },
  { id: 'g3', name: '永联校区北门', lng: 120.70655, lat: 31.85025, scene: 'post' },
  { id: 'g4', name: '永联校区闸机', lng: 120.70685, lat: 31.84935, scene: 'post' },
  { id: 'g5', name: '永颐路园门', lng: 120.7057, lat: 31.84915, scene: 'post' },
  { id: 'g6', name: '文教路岗亭', lng: 120.7076, lat: 31.8492, scene: 'post' },
]

export const schoolView = { lng: 120.7067, lat: 31.8497, zoom: 18 }

export const schoolScenes: SceneDef[] = [
  {
    id: 'phone',
    group: '岗亭行为',
    label: '侧门保安玩手机',
    hint: '持续低头才报',
    cameraId: 'g2',
    shouldAlert: true,
    wait: 2,
    ruleKey: 'phone',
    seeing: '南丰小学永联校区侧门保安在看手机',
    quietReason: '刚低头，可能在看对讲或登记本',
    taskTitle: '玩手机',
    taskDetail: '侧门值守持续持握手机，已超过设定时长。',
  },
  {
    id: 'away',
    group: '岗亭行为',
    label: '闸机保安离岗',
    hint: '人离开围栏才报',
    cameraId: 'g4',
    shouldAlert: true,
    wait: 2,
    ruleKey: 'away',
    seeing: '南丰小学永联校区闸机岗亭里没人了',
    quietReason: '人还在画面边缘，先确认是不是真走了',
    taskTitle: '离岗',
    taskDetail: '人行闸机值守离开岗位，请立即补位。',
  },
  {
    id: 'missing',
    group: '岗亭行为',
    label: '正门到点没人',
    hint: '班次开始仍无人',
    cameraId: 'g6',
    shouldAlert: true,
    wait: 6,
    ruleKey: 'missing',
    seeing: '南丰小学永联校区文教路岗亭是空的',
    quietReason: '还没到未到岗时限',
    taskTitle: '未到岗',
    taskDetail: '正门班次已开始，监控仍未看到值守人员。',
  },
  {
    id: 'stand',
    group: '正常情况',
    label: '正门正常站岗（不该报）',
    hint: '人在岗就不报',
    cameraId: 'g1',
    shouldAlert: false,
    wait: 2,
    ruleKey: 'away',
    seeing: '南丰小学永联校区正门保安在岗亭内',
    quietReason: '人在围栏里，姿态正常',
    taskTitle: '在岗',
    taskDetail: '不应生成告警。',
  },
  {
    id: 'glance',
    group: '正常情况',
    label: '低头看了眼对讲（不该报）',
    hint: '一下就抬头',
    cameraId: 'g3',
    shouldAlert: false,
    wait: 2,
    ruleKey: 'phone',
    seeing: '南丰小学永联校区北门保安低头看了一下',
    quietReason: '低头时间很短，已恢复站姿',
    taskTitle: '短暂低头',
    taskDetail: '不应生成告警。',
  },
]

export const campusFacts = [
  { label: '建筑面积', value: '4.4万㎡' },
  { label: '在校学生', value: '1030人' },
  { label: '办学规模', value: '6轨36班' },
  { label: '普通教室', value: '36间' },
  { label: '专用教室', value: '28间' },
  { label: '建设投入', value: '1亿多元' },
]

export function ruleLabel(key: RuleKey) {
  const map: Record<RuleKey, string> = {
    away: '离岗：离开围栏满多少分钟报',
    phone: '玩手机：持续低头满多少分钟报',
    missing: '未到岗：开班后空岗满多少分钟报',
  }
  return map[key]
}
