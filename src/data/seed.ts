export type CivilityType = '陌生车辆' | '张贴广告' | '乱停车' | '楼道堆物'
export type TicketStatus = '待处置' | '处理中' | '已闭环'
export type GuardStatus = 'normal' | 'away' | 'phone' | 'missing'
export type AlertStatus = '待处理' | '已确认' | '处理中' | '已解除'

export interface Staff {
  id: string
  name: string
  role: '安保员' | '项目主管' | '物业值班'
  phone: string
  area: string
  onDuty: boolean
}

export interface Camera {
  id: string
  name: string
  area: string
  online: boolean
}

export interface CivilityTicket {
  id: string
  createdAt: string
  type: CivilityType
  location: string
  cameraId: string
  cameraName: string
  confidence: number
  status: TicketStatus
  detail: string
  evidence: string
  assigneeId: string | null
  note: string
  closedAt: string | null
  closeResult: string
}

export interface GuardPost {
  id: string
  school: string
  gate: string
  guardName: string
  cameraName: string
  status: GuardStatus
  since: string
  confidence: number
  note: string
}

export interface GuardAlert {
  id: string
  createdAt: string
  postId: string
  school: string
  gate: string
  guardName: string
  behavior: '离岗' | '玩手机' | '未到岗'
  confidence: number
  status: AlertStatus
  detail: string
  handlerId: string | null
  note: string
  resolvedAt: string | null
}

export interface AppSettings {
  civilityConfidence: number
  awaySeconds: number
  phoneSeconds: number
  missingMinutes: number
  autoDispatch: boolean
  liveFeed: boolean
}

export const staffSeed: Staff[] = [
  { id: 's1', name: '刘海峰', role: '安保员', phone: '138****2103', area: '永联花园一期', onDuty: true },
  { id: 's2', name: '马超', role: '安保员', phone: '139****8821', area: '永联花园二期', onDuty: true },
  { id: 's3', name: '何丽', role: '物业值班', phone: '137****6610', area: '永联新村', onDuty: true },
  { id: 's4', name: '蒋涛', role: '项目主管', phone: '136****4408', area: '全域', onDuty: true },
  { id: 's5', name: '沈军', role: '安保员', phone: '135****1192', area: '学校驻点', onDuty: true },
]

export const cameraSeed: Camera[] = [
  { id: 'c1', name: '东门入口', area: '永联花园一期', online: true },
  { id: 'c2', name: '地下车库坡道', area: '永联花园一期', online: true },
  { id: 'c3', name: '3号楼楼道', area: '永联花园二期', online: true },
  { id: 'c4', name: '中心广场宣传栏', area: '永联花园二期', online: true },
  { id: 'c5', name: '西门人行通道', area: '永联新村', online: false },
  { id: 'c6', name: '5号楼单元门', area: '永联新村', online: true },
]

export const ticketSeed: CivilityTicket[] = [
  {
    id: 'T-20261216-001',
    createdAt: '2026-12-16T21:41:00',
    type: '陌生车辆',
    location: '永联花园一期 · 东门入口',
    cameraId: 'c1',
    cameraName: '东门入口',
    confidence: 0.93,
    status: '待处置',
    detail: '未登记白名单车辆在入口停留超过 3 分钟。',
    evidence: '车牌模糊 / 未匹配访客预约',
    assigneeId: null,
    note: '',
    closedAt: null,
    closeResult: '',
  },
  {
    id: 'T-20261216-002',
    createdAt: '2026-12-16T21:33:00',
    type: '乱停车',
    location: '永联花园一期 · 车库坡道',
    cameraId: 'c2',
    cameraName: '地下车库坡道',
    confidence: 0.91,
    status: '处理中',
    detail: '车辆压线停放，疑似占用消防通道。',
    evidence: '车身压黄线 / 遮挡坡道视线',
    assigneeId: 's1',
    note: '已通知车主，等待驶离',
    closedAt: null,
    closeResult: '',
  },
  {
    id: 'T-20261216-003',
    createdAt: '2026-12-16T21:26:00',
    type: '楼道堆物',
    location: '永联花园二期 · 3号楼 2F',
    cameraId: 'c3',
    cameraName: '3号楼楼道',
    confidence: 0.88,
    status: '待处置',
    detail: '通道可通行宽度不足阈值，判定为楼道堆物。',
    evidence: '纸箱 / 旧家具占用通道',
    assigneeId: null,
    note: '',
    closedAt: null,
    closeResult: '',
  },
  {
    id: 'T-20261216-004',
    createdAt: '2026-12-16T20:58:00',
    type: '张贴广告',
    location: '永联花园二期 · 中心广场',
    cameraId: 'c4',
    cameraName: '中心广场宣传栏',
    confidence: 0.86,
    status: '已闭环',
    detail: '宣传栏外墙新增非官方纸质张贴。',
    evidence: '墙面广告纸',
    assigneeId: 's2',
    note: '已清理',
    closedAt: '2026-12-16T21:18:00',
    closeResult: '现场清除并拍照回传',
  },
]

export const postSeed: GuardPost[] = [
  {
    id: 'p1',
    school: '永联实验小学',
    gate: '正门岗亭',
    guardName: '张建国',
    cameraName: '正门枪机-01',
    status: 'normal',
    since: '2026-12-16T21:00:00',
    confidence: 0.96,
    note: '站姿规范',
  },
  {
    id: 'p2',
    school: '永联实验小学',
    gate: '侧门通道',
    guardName: '李秀英',
    cameraName: '侧门球机-02',
    status: 'phone',
    since: '2026-12-16T21:36:00',
    confidence: 0.92,
    note: '持续低头持握手机',
  },
  {
    id: 'p3',
    school: '永联中学',
    gate: '正门岗亭',
    guardName: '王强',
    cameraName: '正门枪机-01',
    status: 'normal',
    since: '2026-12-16T20:30:00',
    confidence: 0.95,
    note: '秩序维护中',
  },
  {
    id: 'p4',
    school: '永联中学',
    gate: '人行闸机',
    guardName: '陈明',
    cameraName: '闸机半球-03',
    status: 'away',
    since: '2026-12-16T21:39:00',
    confidence: 0.94,
    note: '围栏内无人',
  },
  {
    id: 'p5',
    school: '永联幼儿园',
    gate: '园门值守',
    guardName: '赵丽',
    cameraName: '园门枪机-01',
    status: 'normal',
    since: '2026-12-16T21:10:00',
    confidence: 0.97,
    note: '接送协助中',
  },
  {
    id: 'p6',
    school: '张家港市永联学校',
    gate: '正门岗亭',
    guardName: '周伟',
    cameraName: '正门枪机-01',
    status: 'missing',
    since: '2026-12-16T21:33:00',
    confidence: 0.89,
    note: '目标框丢失',
  },
]

export const alertSeed: GuardAlert[] = [
  {
    id: 'A-20261216-001',
    createdAt: '2026-12-16T21:44:00',
    postId: 'p6',
    school: '张家港市永联学校',
    gate: '正门岗亭',
    guardName: '周伟',
    behavior: '未到岗',
    confidence: 0.89,
    status: '待处理',
    detail: '正门监控连续未检测到值守人员。',
    handlerId: null,
    note: '',
    resolvedAt: null,
  },
  {
    id: 'A-20261216-002',
    createdAt: '2026-12-16T21:39:00',
    postId: 'p4',
    school: '永联中学',
    gate: '人行闸机',
    guardName: '陈明',
    behavior: '离岗',
    confidence: 0.94,
    status: '待处理',
    detail: '人行闸机围栏内目标消失超过阈值。',
    handlerId: null,
    note: '',
    resolvedAt: null,
  },
  {
    id: 'A-20261216-003',
    createdAt: '2026-12-16T21:36:00',
    postId: 'p2',
    school: '永联实验小学',
    gate: '侧门通道',
    guardName: '李秀英',
    behavior: '玩手机',
    confidence: 0.92,
    status: '已确认',
    detail: '侧门值守人员持续低头持握手机超过规则阈值。',
    handlerId: 's5',
    note: '已电话提醒本人',
    resolvedAt: null,
  },
]

export const settingsSeed: AppSettings = {
  civilityConfidence: 0.85,
  awaySeconds: 90,
  phoneSeconds: 120,
  missingMinutes: 10,
  autoDispatch: false,
  liveFeed: true,
}

export const civilityPool: Array<Pick<CivilityTicket, 'type' | 'location' | 'cameraId' | 'cameraName' | 'detail' | 'evidence'>> = [
  {
    type: '乱停车',
    location: '永联新村 · 西门侧位',
    cameraId: 'c5',
    cameraName: '西门人行通道',
    detail: '人行道占道停车，影响通行。',
    evidence: '车轮压行人通道',
  },
  {
    type: '楼道堆物',
    location: '永联新村 · 5号楼 1F',
    cameraId: 'c6',
    cameraName: '5号楼单元门',
    detail: '单元门口堆放快递纸箱与杂物。',
    evidence: '纸箱遮挡消防栓',
  },
  {
    type: '张贴广告',
    location: '永联花园一期 · 东门公告栏旁',
    cameraId: 'c1',
    cameraName: '东门入口',
    detail: '墙面新增长条广告纸。',
    evidence: '非物业张贴物',
  },
  {
    type: '陌生车辆',
    location: '永联花园二期 · 地库入口',
    cameraId: 'c2',
    cameraName: '地下车库坡道',
    detail: '未预约车辆尝试进入地库。',
    evidence: '车牌未在白名单',
  },
]
