/**
 * 与算法后端（algo/server.py）连接的接口层。
 *
 * - 实时视频点位 field-east（操场西看台 · 东）/ gym-east（体育馆门口 · 东）
 *   的检测结果、等级、置信度、通知对象全部来自后端 /api/crowd/cameras/{id}/status；
 * - 前端「通知门槛」滑块/通知对象通过 PUT /api/crowd/cameras/{id}/thresholds 写回后端；
 * - 监控画面用 MJPEG（/mjpeg，带检测框/骨架/距离连线的动态画面）与 /frame（缩略图）。
 *
 * 开发环境通过 vite.config.ts 的 /api 代理连到后端；也可设置环境变量
 * VITE_ALGO_API=http://127.0.0.1:8765 直连（后端已开 CORS）。
 */
import type { CameraDef } from './model'
import {
  notifyOptions,
  type AlertGrade,
  type AlertThresholds,
  type AssumedHit,
  type LiveIncident,
  type NotifyTargets,
  type NotifyWho,
} from './live'

/** 与后端 config.yaml 中 id 一一对应的实时视频点位 */
export const LIVE_CAMERA_IDS = ['field-east', 'gym-east', 'teach-east', 'gate-south', 'fire-sample'] as const
export type LiveCameraId = (typeof LIVE_CAMERA_IDS)[number]

const GRADE_KEYS: AlertGrade[] = ['轻', '中', '重']
/** 后端 light 阈值默认 0.35（前端只有中/重两根滑块，轻级下限沿用后端默认） */
const BACKEND_LIGHT_DEFAULT = 0.35

const API_BASE = String((import.meta.env.VITE_ALGO_API as string | undefined) ?? '').replace(/\/+$/, '')

function apiUrl(path: string) {
  return `${API_BASE}${path}`
}

export function isLiveCamera(id: string): id is LiveCameraId {
  return (LIVE_CAMERA_IDS as readonly string[]).includes(id)
}

/** 实时识别画面（MJPEG，多帧连续推送） */
export function liveStreamUrl(cameraId: string) {
  return apiUrl(`/api/crowd/cameras/${encodeURIComponent(cameraId)}/mjpeg`)
}

/** 最新一帧叠加了检测框/距离连线的画面（JPEG） */
export function liveFrameUrl(cameraId: string, seq: number) {
  return apiUrl(`/api/crowd/cameras/${encodeURIComponent(cameraId)}/frame?t=${seq}`)
}

export interface CrowdStatus {
  camera_id: string
  level: 'none' | 'light' | 'medium' | 'heavy'
  level_brief: string
  level_short: string
  has_alert?: boolean
  grade: AlertGrade | null
  confidence: number
  count: number
  people: number
  close_persons: number
  max_cluster: number
  peak_local_density: number
  spread_m: number
  thresholds?: { light?: number; medium?: number; heavy?: number }
  notify?: Partial<Record<AlertGrade, string[]>>
  targets?: string[]
  started_at: number
  updated_at: number
  frames: number
  type?: 'crowd' | 'fire' | 'guard'
  level_text?: string
  box?: [number, number, number, number] | null
  center_brightness?: number
  spread_ratio?: number
  frame_width?: number
  frame_height?: number
  /** 安保点位（type === 'guard'）的状态：absent 不在岗 / phone 玩手机或打瞌睡 / null 在岗 */
  guard?: 'absent' | 'phone' | null
  behavior?: string
  guard_label?: string
  duration_sec?: number
}

async function getJson<T>(path: string, signal?: AbortSignal): Promise<T | null> {
  try {
    const res = await fetch(apiUrl(path), { signal, cache: 'no-store' })
    if (!res.ok) return null
    return (await res.json()) as T
  } catch {
    return null
  }
}

export async function fetchCrowdStatus(cameraId: string, signal?: AbortSignal) {
  return getJson<CrowdStatus>(`/api/crowd/cameras/${encodeURIComponent(cameraId)}/status`, signal)
}

function clampPercent(value: number, min: number, max: number) {
  return Math.min(max, Math.max(min, Math.round(value)))
}

function pickWho(list: unknown): NotifyWho[] {
  if (!Array.isArray(list)) return []
  return notifyOptions.filter((who) => list.includes(who))
}

/** 后端返回的 轻/中/重 通知对象 -> 前端 AlertThresholds */
export function thresholdsFromStatus(
  status: CrowdStatus,
  fallback: AlertThresholds,
): AlertThresholds {
  const conf = status.thresholds ?? {}
  const mid =
    typeof conf.medium === 'number' ? clampPercent(conf.medium * 100, 0, 99) : fallback.confidenceMid
  const heavyRaw =
    typeof conf.heavy === 'number' ? clampPercent(conf.heavy * 100, 1, 100) : fallback.confidenceHeavy
  const heavy = Math.max(heavyRaw, mid + 1)
  let notify = fallback.notify
  if (status.notify) {
    notify = { ...fallback.notify }
    for (const grade of GRADE_KEYS) {
      const list = status.notify[grade]
      if (Array.isArray(list)) notify[grade] = pickWho(list)
    }
  }
  return { confidenceMid: mid, confidenceHeavy: Math.min(heavy, 100), notify }
}

function toNotifyTargets(next: AlertThresholds): NotifyTargets {
  const out: NotifyTargets = { 轻: [], 中: [], 重: [] }
  for (const grade of GRADE_KEYS) out[grade] = [...next.notify[grade]]
  return out
}

/** 把前端阈值滑块 / 通知对象写回后端缓存（下一帧即生效） */
export async function pushThresholds(cameraId: string, next: AlertThresholds): Promise<boolean> {
  const medium = clampPercent(next.confidenceMid, 0, 99) / 100
  const heavy = clampPercent(next.confidenceHeavy, 1, 100) / 100
  const light = Math.min(BACKEND_LIGHT_DEFAULT, medium)
  try {
    const res = await fetch(apiUrl(`/api/crowd/cameras/${encodeURIComponent(cameraId)}/thresholds`), {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        confidence_thresholds: { light, medium, heavy: Math.max(heavy, medium) },
        notify: toNotifyTargets(next),
      }),
    })
    return res.ok
  } catch {
    return false
  }
}

/** 人员密集演示模式：normal = 默认正常视频（人少不预警）；crush = 该点位对应的密集视频 */
export type CrowdScenario = 'normal' | 'crush'

/** 人员密集实时视频点位（与后端 config.yaml 的 id 一致；fire-sample / gate-south 等非 crowd 点位不参与切换） */
export const CROWD_CAMERA_IDS = ['field-east', 'gym-east', 'teach-east'] as const

/** 安保演示模式：normal = 在岗视频；absent = 不在岗；phone = 玩手机（打瞌睡也算这条） */
export type GuardScenario = 'normal' | 'absent' | 'phone'

/** 纵火演示模式：按模拟识别事件选中的朝向 东east / 南south / 西west / 北north 切换对应视频 */
export type FireScenario = 'normal' | 'east' | 'south' | 'west' | 'north'

/** 安保在岗实时视频点位（与后端 config.yaml 的 id 一致） */
export const GUARD_CAMERA_IDS = ['gate-south'] as const

/** 切换某一路实时点位后端的演示视频（人员密集 normal/crush，安保 normal/absent/phone，火情 normal/方位） */
export async function setScenario(
  cameraId: string,
  mode: CrowdScenario | GuardScenario | FireScenario,
): Promise<boolean> {
  try {
    const res = await fetch(apiUrl(`/api/crowd/cameras/${encodeURIComponent(cameraId)}/scenario`), {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ mode }),
    })
    return res.ok
  } catch {
    return false
  }
}

export const setCrowdScenario = setScenario

/** 后端状态 -> 前端识别命中（无预警返回 null） */
export function statusHit(status: CrowdStatus | null | undefined): AssumedHit | null {
  if (!status || status.has_alert === false || status.level === 'none') return null
  const grade = status.grade ?? (status.level === 'light' ? '轻' : status.level === 'medium' ? '中' : status.level === 'heavy' ? '重' : null)
  if (!grade) return null
  const confidence = typeof status.confidence === 'number' ? status.confidence : 0
  const people = typeof status.count === 'number' ? status.count : (status.people ?? 0)
  if (status.type === 'guard') {
    const behavior = status.guard === 'absent' ? 'absent' : status.guard === 'phone' ? 'phone' : null
    if (!behavior) return null
    return {
      kind: 'guard',
      guard: behavior,
      severity: Math.min(1, Math.max(0.1, confidence)),
      spreadMeters: 0,
      people: Math.max(1, people),
      minutes: 0,
      confidence,
      grade,
    }
  }
  const spread = status.type === 'fire'
    ? Math.max(2, Math.min(14, 2 + (status.spread_ratio ?? 0) * 220))
    : typeof status.spread_m === 'number' && status.spread_m > 0 ? status.spread_m : 0.5
  return {
    kind: status.type === 'fire' ? 'fire' : 'crush',
    severity: Math.min(1, Math.max(0.1, confidence)),
    spreadMeters: spread,
    people,
    minutes: 0,
    confidence,
    grade,
  }
}

/** 后端状态 -> 地图/事件卡用的 LiveIncident */
export function statusIncident(
  camera: CameraDef,
  status: CrowdStatus,
  hit: AssumedHit,
  now = Date.now(),
): LiveIncident {
  const updated = status.updated_at > 0 ? status.updated_at * 1000 : now
  const started = status.started_at > 0 ? status.started_at * 1000 : updated
  return {
    id: `${camera.id}-${hit.kind}${hit.guard ? `-${hit.guard}` : ''}`,
    kind: hit.kind,
    guard: hit.guard,
    cameraId: camera.id,
    name: camera.name,
    lng: camera.lng,
    lat: camera.lat,
    severity: hit.severity,
    spreadMeters: hit.spreadMeters,
    people: hit.people,
    minutes: hit.minutes,
    confidence: hit.confidence,
    grade: hit.grade,
    frames: Math.max(1, Math.round(status.frames || 0)),
    startedAt: started,
    updatedAt: updated,
  }
}
