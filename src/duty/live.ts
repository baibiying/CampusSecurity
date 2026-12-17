import { campusCameras, campusPlaces, type CameraDef, type GuardBehavior, type IncidentKind } from './model'

const gate = campusPlaces.find((place) => place.id === 'gate') ?? campusPlaces[0]

/** 相对正门的方位，方便值班时判断往哪边赶。 */
export function placeFromGate(lng: number, lat: number) {
  const north = (lat - gate.lat) * 111320
  const east = (lng - gate.lng) * 111320 * Math.cos((gate.lat * Math.PI) / 180)
  const dist = Math.hypot(east, north)
  const angle = (Math.atan2(east, north) * 180) / Math.PI
  const dirs = ['正北', '东北', '正东', '东南', '正南', '西南', '正西', '西北']
  const dir = dirs[Math.round((((angle + 360) % 360) / 45)) % 8]
  return {
    dir: dist < 18 ? '正门附近' : `正门${dir}`,
    dist: Math.round(dist),
    east: Math.round(east),
    north: Math.round(north),
  }
}

/** 一路监控推上来的一帧。recognition 是假定的识别结果，不是从像素算出来的。 */
export interface CameraFrame {
  cameraId: string
  seq: number
  at: number
  recognition: null | AssumedHit
}

export type AlertGrade = '轻' | '中' | '重'

export const notifyOptions = ['保安', '学校安全负责人', '120'] as const

export type NotifyWho = (typeof notifyOptions)[number]

export interface NotifyTargets {
  轻: NotifyWho[]
  中: NotifyWho[]
  重: NotifyWho[]
}

export const defaultNotify: NotifyTargets = { 轻: ['保安'], 中: ['学校安全负责人'], 重: ['120'] }

export function notifyLabel(who: readonly string[]) {
  return who.length ? who.join('、') : '未填写'
}

export function alertNotice(grade: AlertGrade, notify: NotifyTargets) {
  const who = notifyLabel(notify[grade])
  if (grade === '重') return { grade, who, tone: 'heavy' as const }
  if (grade === '中') return { grade, who, tone: 'mid' as const }
  return { grade, who, tone: 'light' as const }
}

export type Handling = '待通知' | '已通知' | '处理中'

/** 识别之后先通知，再进入处理。时间是演示用的，不是真实派单。 */
export function incidentHandling(startedAt: number, now: number): Handling {
  const age = Math.max(0, now - startedAt)
  if (age < 20_000) return '待通知'
  if (age < 60_000) return '已通知'
  return '处理中'
}

/**
 * 轻中重看模型对这一帧的置信度，纵火、踩踏、安保异常用同一套线。
 * 米数、人数、分钟只描述现场，不决定等级。
 */
export interface AlertThresholds {
  confidenceMid: number
  confidenceHeavy: number
  notify: NotifyTargets
}

export const defaultThresholds: AlertThresholds = {
  confidenceMid: 50,
  confidenceHeavy: 80,
  notify: defaultNotify,
}

/** 升一级要过线，降一级要退回一截，避免数字来回抖时通知对象跟着跳。 */
function gradeFor(value: number, previous: AlertGrade, mid: number, heavy: number, gap: number): AlertGrade {
  const downMid = Math.max(0, mid - gap)
  const downHeavy = Math.max(mid, heavy - gap)
  if (previous === '重') {
    if (value < downMid) return '轻'
    if (value < downHeavy) return '中'
    return '重'
  }
  if (previous === '中') {
    if (value >= heavy) return '重'
    if (value < downMid) return '轻'
    return '中'
  }
  if (value >= heavy) return '重'
  if (value >= mid) return '中'
  return '轻'
}

export interface AssumedHit {
  kind: IncidentKind
  guard?: GuardBehavior
  severity: number
  spreadMeters: number
  people: number
  minutes: number
  confidence: number
  grade: AlertGrade
}

export interface ArmedWatch {
  cameraId: string
  kind: IncidentKind
  guard?: GuardBehavior
  sinceSeq: number
  startedAt: number
}

export interface LiveIncident {
  id: string
  kind: IncidentKind
  cameraId: string
  name: string
  lng: number
  lat: number
  severity: number
  spreadMeters: number
  people: number
  minutes: number
  confidence: number
  guard?: GuardBehavior
  grade: AlertGrade
  frames: number
  startedAt: number
  updatedAt: number
}

export function formatClock(at: number) {
  const date = new Date(at)
  const time = date.toLocaleTimeString('zh-CN', { hour12: false })
  return `${date.getFullYear()}年${date.getMonth() + 1}月${date.getDate()}日 ${time}`
}

export function formatDuration(ms: number) {
  const total = Math.max(0, Math.round(ms / 1000))
  const hours = Math.floor(total / 3600)
  const minutes = Math.floor((total % 3600) / 60)
  const seconds = total % 60
  if (hours > 0) return `${hours} 小时 ${minutes} 分`
  if (minutes > 0) return `${minutes} 分 ${seconds} 秒`
  return `${seconds} 秒`
}

/** 人数够挤时才叠层。十几人只是挤在一起，近二十人才到三层。 */
export function crowdLayers(people: number) {
  if (people >= 18) return 3
  if (people >= 12) return 2
  return 1
}

interface Motion {
  seq: number
  clock: number
  spread: number
  people: number
  minutes: number
  severity: number
  pace: number
  grade: AlertGrade
}

const motions = new Map<string, Motion>()

function clamp(value: number, min: number, max: number) {
  return Math.min(max, Math.max(min, value))
}

/** 每个事件自己乱走一小步：方向、步长、快慢都变，但不离开局部事件的范围。 */
function motionFor(id: string, seq: number) {
  let state = motions.get(id)
  if (!state) {
    state = {
      seq,
      clock: 0,
      spread: 0,
      people: 0,
      minutes: 0,
      severity: 0,
      pace: 0.55 + Math.random() * 0.7,
      grade: '轻',
    }
    motions.set(id, state)
    return state
  }
  if (state.seq === seq) return state
  const steps = Math.min(3, Math.max(1, seq - state.seq))
  for (let i = 0; i < steps; i += 1) {
    state.pace = clamp(state.pace + (Math.random() - 0.5) * 0.28, 0.3, 1.8)
    state.clock += 0.8 * state.pace
    if (Math.random() < 0.38) continue
    const toward = Math.random() < 0.5 ? -1 : 1
    state.spread = clamp(state.spread + toward * (0.12 + Math.random() * 0.28) * state.pace, -1.2, 1.2)
    if (Math.random() < 0.62) {
      const peopleStep = Math.random() < 0.82 ? 1 : 2
      state.people = clamp(state.people + (Math.random() < 0.5 ? -peopleStep : peopleStep), -3, 3)
    }
    state.minutes = clamp(state.minutes + (Math.random() - 0.5) * 0.12 * state.pace, -0.5, 0.5)
    state.severity = clamp(state.severity + (Math.random() - 0.5) * 0.04 * state.pace, -0.08, 0.08)
  }
  state.seq = seq
  return state
}

/** 假定模型已经给出这一帧的置信度。识别本身不在这里算。 */
function modelConfidence(clock: number, noise: number) {
  return clamp(0.32 + 0.48 * (1 - Math.exp(-clock / 240)) + noise, 0.12, 0.92)
}

function assume(
  kind: IncidentKind,
  motion: Motion,
  thresholds: AlertThresholds,
  guard?: GuardBehavior,
): AssumedHit {
  const clock = motion.clock
  const confidence = modelConfidence(clock, motion.severity)
  motion.grade = gradeFor(
    Math.round(confidence * 100),
    motion.grade,
    thresholds.confidenceMid,
    thresholds.confidenceHeavy,
    5,
  )
  if (kind === 'fire') {
    const spread = clamp(2.4 + 6 * (1 - Math.exp(-clock / 240)) + motion.spread, 1.5, 9)
    const severity = clamp(0.16 + 0.32 * (1 - Math.exp(-clock / 240)) + motion.severity, 0.1, 0.58)
    return { kind, severity, spreadMeters: spread, people: 0, minutes: 0, confidence, grade: motion.grade }
  }
  if (kind === 'guard') {
    const minutes = clamp(0.6 + 4.5 * (1 - Math.exp(-clock / 240)) + motion.minutes, 0.4, 8)
    const severity = clamp(0.2 + minutes / 10 + motion.severity, 0.15, 0.7)
    return {
      kind,
      guard: guard ?? 'absent',
      severity,
      spreadMeters: 0,
      people: 0,
      minutes,
      confidence,
      grade: motion.grade,
    }
  }
  const people = clamp(Math.round(8 + 12 * (1 - Math.exp(-clock / 240)) + motion.people), 5, 24)
  const spread = clamp(2.2 + people * 0.12 + motion.spread * 0.4, 2, 6)
  const severity = clamp(0.2 + Math.max(0, people - 8) / 30 + motion.severity, 0.12, 0.72)
  return { kind, severity, spreadMeters: spread, people, minutes: 0, confidence, grade: motion.grade }
}

export function ingestFrames(
  armed: ArmedWatch[],
  seq: number,
  cameras: CameraDef[] = campusCameras,
  at = Date.now(),
  thresholds: AlertThresholds = defaultThresholds,
): { frames: CameraFrame[]; incidents: LiveIncident[] } {
  const liveIds = new Set(armed.map((item) => `${item.cameraId}-${item.kind}`))
  for (const id of motions.keys()) {
    if (!liveIds.has(id)) motions.delete(id)
  }

  const frames: CameraFrame[] = cameras.map((camera) => {
    const watch = armed.find((item) => item.cameraId === camera.id)
    return {
      cameraId: camera.id,
      seq,
      at,
      recognition: watch
        ? assume(watch.kind, motionFor(`${camera.id}-${watch.kind}`, seq), thresholds, watch.guard)
        : null,
    }
  })

  const incidents: LiveIncident[] = frames.flatMap((frame) => {
    if (!frame.recognition) return []
    const camera = cameras.find((item) => item.id === frame.cameraId)
    if (!camera) return []
    const watch = armed.find((item) => item.cameraId === frame.cameraId)
    return [
      {
        id: `${frame.cameraId}-${frame.recognition.kind}`,
        kind: frame.recognition.kind,
        cameraId: camera.id,
        name: camera.name,
        lng: camera.lng,
        lat: camera.lat,
        severity: frame.recognition.severity,
        spreadMeters: frame.recognition.spreadMeters,
        people: frame.recognition.people,
        minutes: frame.recognition.minutes,
        confidence: frame.recognition.confidence,
        guard: frame.recognition.guard,
        grade: frame.recognition.grade,
        frames: watch ? seq - watch.sinceSeq + 1 : 1,
        startedAt: watch?.startedAt ?? frame.at,
        updatedAt: frame.at,
      },
    ]
  })

  return { frames, incidents }
}
