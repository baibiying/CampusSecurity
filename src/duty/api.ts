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
export const LIVE_CAMERA_IDS = ['field-east', 'gym-east'] as const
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
  has_alert: boolean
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

/** 后端状态 -> 前端识别命中（无预警返回 null） */
export function statusHit(status: CrowdStatus | null | undefined): AssumedHit | null {
  if (!status || !status.has_alert || !status.grade) return null
  const confidence = typeof status.confidence === 'number' ? status.confidence : 0
  const people = typeof status.count === 'number' ? status.count : (status.people ?? 0)
  const spread = typeof status.spread_m === 'number' && status.spread_m > 0 ? status.spread_m : 0.5
  return {
    kind: 'crush',
    severity: Math.min(1, Math.max(0.1, confidence)),
    spreadMeters: spread,
    people,
    minutes: 0,
    confidence,
    grade: status.grade,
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
    id: `${camera.id}-${hit.kind}`,
    kind: hit.kind,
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
