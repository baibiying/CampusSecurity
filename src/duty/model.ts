export type DeskId = 'community' | 'school'

export interface CameraDef {
  id: string
  name: string
  lng: number
  lat: number
  scene: 'hall' | 'road' | 'wall' | 'gate' | 'plaza' | 'post'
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

export type RuleKey =
  | 'stack'
  | 'park'
  | 'ad'
  | 'stranger'
  | 'away'
  | 'phone'
  | 'missing'

export interface Rules {
  stack: number
  park: number
  ad: number
  stranger: number
  away: number
  phone: number
  missing: number
}

export const defaultRules: Rules = {
  stack: 8,
  park: 3,
  ad: 1,
  stranger: 1,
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

export const communityCameras: CameraDef[] = [
  { id: 'c1', name: '金手指广场', lng: 120.714505, lat: 31.847044, scene: 'gate' },
  { id: 'c2', name: '小镇消防通道', lng: 120.7108, lat: 31.8459, scene: 'road' },
  { id: 'c3', name: '永锦园5幢', lng: 120.709, lat: 31.8466, scene: 'hall' },
  { id: 'c4', name: '嘉园路8幢', lng: 120.7122, lat: 31.8464, scene: 'hall' },
  { id: 'c5', name: '永联展示馆', lng: 120.713729, lat: 31.847629, scene: 'wall' },
  { id: 'c6', name: '江鲜美食街', lng: 120.7124, lat: 31.8447, scene: 'road' },
  { id: 'c7', name: '永联议事厅', lng: 120.713528, lat: 31.847286, scene: 'plaza' },
  { id: 'c8', name: '永联花海', lng: 120.705311, lat: 31.843986, scene: 'road' },
  { id: 'c9', name: '农耕园西门', lng: 120.7166, lat: 31.8426, scene: 'gate' },
  { id: 'c10', name: '永联水世界', lng: 120.719826, lat: 31.84403, scene: 'road' },
  { id: 'c11', name: '南丰小学永联校区', lng: 120.706392, lat: 31.849677, scene: 'gate' },
  { id: 'c12', name: '小镇东街', lng: 120.7161, lat: 31.8461, scene: 'plaza' },
]

export const communityLandmarks: Landmark[] = [
  { name: '金手指广场', lng: 120.714505, lat: 31.847044 },
  { name: '永联展示馆', lng: 120.713729, lat: 31.847629 },
  { name: '永联议事厅', lng: 120.713528, lat: 31.847286 },
  { name: '永联小镇', lng: 120.710302, lat: 31.845481 },
  { name: '南丰小学永联校区', lng: 120.706392, lat: 31.849677 },
  { name: '永联花海', lng: 120.705311, lat: 31.843986 },
  { name: '江南农耕文化园', lng: 120.717766, lat: 31.842327 },
  { name: '永联水世界', lng: 120.719826, lat: 31.84403 },
]

export const schoolCameras: CameraDef[] = [
  { id: 'g1', name: '永联校区正门', lng: 120.706392, lat: 31.849677, scene: 'post' },
  { id: 'g2', name: '永联校区侧门', lng: 120.70715, lat: 31.84985, scene: 'post' },
  { id: 'g3', name: '永联校区北门', lng: 120.70655, lat: 31.85025, scene: 'post' },
  { id: 'g4', name: '永联校区闸机', lng: 120.70685, lat: 31.84935, scene: 'post' },
  { id: 'g5', name: '永颐路园门', lng: 120.7057, lat: 31.84915, scene: 'post' },
  { id: 'g6', name: '文教路岗亭', lng: 120.7076, lat: 31.8492, scene: 'post' },
]

export const mapView = {
  community: { lng: 120.7124, lat: 31.8462, zoom: 17 },
  school: { lng: 120.7067, lat: 31.8497, zoom: 18 },
}

export const communityScenes: SceneDef[] = [
  {
    id: 'box5',
    group: '楼道',
    label: '5幢楼道放纸箱',
    hint: '堆着不动才报',
    cameraId: 'c3',
    shouldAlert: true,
    wait: 8,
    ruleKey: 'stack',
    seeing: '5幢 2单元楼道多了纸箱',
    quietReason: '东西还在动，先继续看',
    taskTitle: '楼道堆物',
    taskDetail: '5幢 2单元纸箱占了通道，静置已满设定时长。',
  },
  {
    id: 'box8',
    group: '楼道',
    label: '8幢楼道放纸箱',
    hint: '堆着不动才报',
    cameraId: 'c4',
    shouldAlert: true,
    wait: 8,
    ruleKey: 'stack',
    seeing: '8幢 1单元楼道放了纸箱',
    quietReason: '刚放下，还没到上报时间',
    taskTitle: '楼道堆物',
    taskDetail: '8幢 1单元纸箱堵住过道，需要人去清。',
  },
  {
    id: 'walk',
    group: '楼道',
    label: '邻居走过（不该报）',
    hint: '人走过就走了',
    cameraId: 'c3',
    shouldAlert: false,
    wait: 2,
    ruleKey: 'stack',
    seeing: '5幢楼道有人经过',
    quietReason: '只是路过，没有留下东西',
    taskTitle: '楼道有人',
    taskDetail: '不应生成工单。',
  },
  {
    id: 'fire',
    group: '通道',
    label: '车停在消防通道',
    hint: '停够时间才报',
    cameraId: 'c2',
    shouldAlert: true,
    wait: 3,
    ruleKey: 'park',
    seeing: '消防通道停了一辆白车',
    quietReason: '刚停下，先看它会不会马上开走',
    taskTitle: '消防通道停车',
    taskDetail: '永联小镇消防通道车辆停放超时，请现场劝离。',
  },
  {
    id: 'food',
    group: '通道',
    label: '车停进美食街',
    hint: '占道才报',
    cameraId: 'c6',
    shouldAlert: true,
    wait: 3,
    ruleKey: 'park',
    seeing: '美食街入口有车停着',
    quietReason: '还在观察是否只是上下客',
    taskTitle: '乱停车',
    taskDetail: '美食街禁停区车辆滞留，请通知车主驶离。',
  },
  {
    id: 'pass',
    group: '通道',
    label: '车开过不停（不该报）',
    hint: '没停就不报',
    cameraId: 'c2',
    shouldAlert: false,
    wait: 2,
    ruleKey: 'park',
    seeing: '一辆车正从消防通道开过',
    quietReason: '车辆在移动，没有停放',
    taskTitle: '车辆经过',
    taskDetail: '不应生成工单。',
  },
  {
    id: 'ad',
    group: '墙面和大门',
    label: '贴一张小广告',
    hint: '墙上多了纸就报',
    cameraId: 'c5',
    shouldAlert: true,
    wait: 1,
    ruleKey: 'ad',
    seeing: '宣传墙新贴了一张广告',
    quietReason: '确认是新张贴物',
    taskTitle: '张贴广告',
    taskDetail: '中心广场宣传墙出现非物业张贴，请清除。',
  },
  {
    id: 'known',
    group: '墙面和大门',
    label: '登记过的车来了（自动放行）',
    hint: '白名单不打扰你',
    cameraId: 'c1',
    shouldAlert: false,
    wait: 1,
    ruleKey: 'stranger',
    seeing: '金手指广场来了一辆已登记车辆',
    quietReason: '车牌在住户/访客白名单，自动放行',
    taskTitle: '已登记车辆',
    taskDetail: '不应生成工单。',
  },
  {
    id: 'unknown',
    group: '墙面和大门',
    label: '没登记的车来了',
    hint: '对不上名单就报',
    cameraId: 'c1',
    shouldAlert: true,
    wait: 1,
    ruleKey: 'stranger',
    seeing: '金手指广场来了一辆未登记车辆',
    quietReason: '正在比对车牌',
    taskTitle: '陌生车辆',
    taskDetail: '金手指广场车辆不在白名单，请门岗核实后放行或劝离。',
  },
]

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

export function camerasOf(desk: DeskId) {
  return desk === 'community' ? communityCameras : schoolCameras
}

export function scenesOf(desk: DeskId) {
  return desk === 'community' ? communityScenes : schoolScenes
}

export function ruleLabel(key: RuleKey) {
  const map: Record<RuleKey, string> = {
    stack: '楼道堆物：静置满多少分钟才报',
    park: '乱停 / 消防通道：停满多少分钟才报',
    ad: '小广告：出现满多少分钟就报',
    stranger: '陌生车辆：比对失败后多少分钟报',
    away: '离岗：离开围栏满多少分钟报',
    phone: '玩手机：持续低头满多少分钟报',
    missing: '未到岗：开班后空岗满多少分钟报',
  }
  return map[key]
}
