export type GuardStatus = 'normal' | 'away' | 'phone' | 'missing'
export type CivilityType =
  | '陌生车辆'
  | '张贴广告'
  | '乱停车'
  | '楼道堆物'
  | '其他'

export interface CameraFeed {
  id: string
  name: string
  area: string
  online: boolean
  lastEvent: string
  confidence: number
}

export interface CivilityEvent {
  id: string
  time: string
  type: CivilityType
  location: string
  camera: string
  confidence: number
  snapshot: string
  status: '待处置' | '已派单' | '已闭环'
  detail: string
}

export interface GuardPost {
  id: string
  school: string
  gate: string
  guard: string
  status: GuardStatus
  duration: string
  camera: string
  confidence: number
  note: string
}

export interface GuardEvent {
  id: string
  time: string
  school: string
  behavior: string
  level: '高' | '中' | '低'
  detail: string
  handled: boolean
  confidence: number
}

export const communityCameras: CameraFeed[] = [
  {
    id: 'c1',
    name: '东门入口',
    area: '永联花园一期',
    online: true,
    lastEvent: '陌生车辆 · 2 分钟前',
    confidence: 0.93,
  },
  {
    id: 'c2',
    name: '地下车库坡道',
    area: '永联花园一期',
    online: true,
    lastEvent: '乱停车 · 8 分钟前',
    confidence: 0.91,
  },
  {
    id: 'c3',
    name: '3 号楼楼道',
    area: '永联花园二期',
    online: true,
    lastEvent: '楼道堆物 · 15 分钟前',
    confidence: 0.88,
  },
  {
    id: 'c4',
    name: '中心广场宣传栏',
    area: '永联花园二期',
    online: true,
    lastEvent: '张贴广告 · 21 分钟前',
    confidence: 0.86,
  },
  {
    id: 'c5',
    name: '西门人行通道',
    area: '永联新村',
    online: false,
    lastEvent: '信号中断',
    confidence: 0,
  },
  {
    id: 'c6',
    name: '5 号楼单元门',
    area: '永联新村',
    online: true,
    lastEvent: '暂无异常',
    confidence: 0.97,
  },
]

export const civilityEvents: CivilityEvent[] = [
  {
    id: 'e1',
    time: '21:41',
    type: '陌生车辆',
    location: '永联花园一期 · 东门入口',
    camera: '东门入口',
    confidence: 0.93,
    snapshot: '车牌模糊 / 未登记白名单',
    status: '待处置',
    detail: 'AI 识别未登记车辆在入口停留超过 3 分钟，已截取画面并推送安保中心。',
  },
  {
    id: 'e2',
    time: '21:33',
    type: '乱停车',
    location: '永联花园一期 · 车库坡道',
    camera: '地下车库坡道',
    confidence: 0.91,
    snapshot: '占用消防通道',
    status: '已派单',
    detail: '车辆压线停放，遮挡坡道视线。系统已自动生成巡查工单。',
  },
  {
    id: 'e3',
    time: '21:26',
    type: '楼道堆物',
    location: '永联花园二期 · 3 号楼 2F',
    camera: '3 号楼楼道',
    confidence: 0.88,
    snapshot: '纸箱 / 旧家具占用通道',
    status: '待处置',
    detail: '连续 2 帧检测到通道可通行宽度不足阈值，判定为楼道堆物。',
  },
  {
    id: 'e4',
    time: '21:20',
    type: '张贴广告',
    location: '永联花园二期 · 中心广场',
    camera: '中心广场宣传栏',
    confidence: 0.86,
    snapshot: '非官方告示纸张',
    status: '已闭环',
    detail: '识别到宣传栏外墙新增纸质张贴，保洁已清理并回传照片。',
  },
  {
    id: 'e5',
    time: '20:58',
    type: '乱停车',
    location: '永联新村 · 西门侧位',
    camera: '西门人行通道',
    confidence: 0.9,
    snapshot: '人行道占道',
    status: '已闭环',
    detail: '夜间自动巡检发现占道停车，短信提醒车主后驶离。',
  },
]

export const civilityTrend = [
  { hour: '08:00', ai: 3, missedByPatrol: 1 },
  { hour: '10:00', ai: 5, missedByPatrol: 2 },
  { hour: '12:00', ai: 4, missedByPatrol: 1 },
  { hour: '14:00', ai: 6, missedByPatrol: 3 },
  { hour: '16:00', ai: 7, missedByPatrol: 2 },
  { hour: '18:00', ai: 9, missedByPatrol: 4 },
  { hour: '20:00', ai: 8, missedByPatrol: 5 },
  { hour: '22:00', ai: 6, missedByPatrol: 4 },
]

export const civilityByType = [
  { type: '乱停车', count: 18 },
  { type: '楼道堆物', count: 12 },
  { type: '张贴广告', count: 9 },
  { type: '陌生车辆', count: 7 },
  { type: '其他', count: 3 },
]

export const patrolCompare = [
  { name: '人工巡查覆盖', value: 38 },
  { name: 'AI 全时覆盖', value: 96 },
]

export const schoolGuards: GuardPost[] = [
  {
    id: 'g1',
    school: '永联实验小学',
    gate: '正门岗亭',
    guard: '张建国',
    status: 'normal',
    duration: '在岗 46 分钟',
    camera: '正门枪机-01',
    confidence: 0.96,
    note: '站姿规范，面向来向车辆',
  },
  {
    id: 'g2',
    school: '永联实验小学',
    gate: '侧门通道',
    guard: '李秀英',
    status: 'phone',
    duration: '玩手机 2 分 18 秒',
    camera: '侧门球机-02',
    confidence: 0.92,
    note: '检测到持续低头持握手机姿态',
  },
  {
    id: 'g3',
    school: '永联中学',
    gate: '正门岗亭',
    guard: '王强',
    status: 'normal',
    duration: '在岗 1 小时 12 分',
    camera: '正门枪机-01',
    confidence: 0.95,
    note: '接送高峰秩序维护中',
  },
  {
    id: 'g4',
    school: '永联中学',
    gate: '人行闸机',
    guard: '陈明',
    status: 'away',
    duration: '离岗 4 分 05 秒',
    camera: '闸机半球-03',
    confidence: 0.94,
    note: '电子围栏内无人，疑似短暂离岗',
  },
  {
    id: 'g5',
    school: '永联幼儿园',
    gate: '园门值守',
    guard: '赵丽',
    status: 'normal',
    duration: '在岗 33 分钟',
    camera: '园门枪机-01',
    confidence: 0.97,
    note: '家长接送登记协助中',
  },
  {
    id: 'g6',
    school: '张家港市永联学校',
    gate: '正门岗亭',
    guard: '周伟',
    status: 'missing',
    duration: '未识别到岗 11 分钟',
    camera: '正门枪机-01',
    confidence: 0.89,
    note: '目标框丢失，触发高优先级预警',
  },
]

export const guardEvents: GuardEvent[] = [
  {
    id: 'ge1',
    time: '21:44',
    school: '张家港市永联学校',
    behavior: '岗亭无人 / 未到岗',
    level: '高',
    detail: '正门监控连续 11 分钟未检测到值守人员，已通知项目主管与就近巡逻岗。',
    handled: false,
    confidence: 0.89,
  },
  {
    id: 'ge2',
    time: '21:39',
    school: '永联中学',
    behavior: '离岗',
    level: '高',
    detail: '人行闸机围栏内目标消失超过阈值，AI 判定为离岗。',
    handled: false,
    confidence: 0.94,
  },
  {
    id: 'ge3',
    time: '21:36',
    school: '永联实验小学',
    behavior: '玩手机',
    level: '中',
    detail: '侧门通道值守人员持续低头持握手机，超过 2 分钟规则阈值。',
    handled: true,
    confidence: 0.92,
  },
  {
    id: 'ge4',
    time: '20:55',
    school: '永联幼儿园',
    behavior: '短暂离岗后返回',
    level: '低',
    detail: '离岗 48 秒后重新入框，系统记录备查，未升级告警。',
    handled: true,
    confidence: 0.87,
  },
]

export const guardTrend = [
  { hour: '07:00', normal: 5, abnormal: 1 },
  { hour: '08:00', normal: 6, abnormal: 2 },
  { hour: '09:00', normal: 6, abnormal: 1 },
  { hour: '12:00', normal: 5, abnormal: 2 },
  { hour: '14:00', normal: 6, abnormal: 1 },
  { hour: '16:00', normal: 5, abnormal: 3 },
  { hour: '18:00', normal: 6, abnormal: 2 },
  { hour: '21:00', normal: 4, abnormal: 3 },
]

export const behaviorTypes = [
  { name: '离岗', count: 14 },
  { name: '玩手机', count: 11 },
  { name: '未到岗', count: 6 },
  { name: '睡岗/久坐低头', count: 4 },
]

export const detectLatency = [
  { name: '人工回看录像', minutes: 45 },
  { name: '抽查抽检', minutes: 180 },
  { name: 'AI 实时识别', minutes: 0.5 },
]
