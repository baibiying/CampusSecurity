export interface CameraDef {
  id: string
  name: string
  place: string
  lng: number
  lat: number
}

export interface Landmark {
  name: string
  lng: number
  lat: number
}

export type IncidentKind = 'fire' | 'crush' | 'guard'

/** 安保异常的两种样子：岗位上没有人，或者人在但一直看手机。 */
export type GuardBehavior = 'absent' | 'phone'

export function kindLabel(kind: IncidentKind) {
  if (kind === 'fire') return '纵火'
  if (kind === 'crush') return '人员踩踏'
  return '安保异常'
}

export function guardLabel(guard?: GuardBehavior) {
  return guard === 'phone' ? '玩手机' : '不在岗'
}

export const campusCameras: CameraDef[] = [
  { id: 'gate', name: '正门广场', place: '校门', lng: 120.70639, lat: 31.84955 },
  { id: 'teach', name: '教学楼中庭', place: '教学楼', lng: 120.70662, lat: 31.84992 },
  { id: 'field', name: '操场西看台', place: '操场', lng: 120.70605, lat: 31.84972 },
  { id: 'gym', name: '体育馆门口', place: '体育馆', lng: 120.70695, lat: 31.84948 },
  { id: 'canteen', name: '食堂连廊', place: '食堂', lng: 120.70678, lat: 31.85012 },
  { id: 'library', name: '图书馆门厅', place: '图书馆', lng: 120.70622, lat: 31.85002 },
]

export const campusView = { lng: 120.7065, lat: 31.84982, zoom: 18 }

export const campusFacts = [
  { label: '建筑面积', value: '4.4万㎡' },
  { label: '在校学生', value: '1030人' },
  { label: '办学规模', value: '6轨36班' },
  { label: '普通教室', value: '36间' },
  { label: '专用教室', value: '28间' },
  { label: '建设投入', value: '1亿多元' },
]

/** 演示用：点一下，相当于这一路监控已经认出了事件。算法本身不在这里。 */
export const incidentTriggers: { cameraId: string; kind: IncidentKind; guard?: GuardBehavior; label: string }[] = [
  { cameraId: 'teach', kind: 'fire', label: '教学楼中庭纵火' },
  { cameraId: 'gym', kind: 'fire', label: '体育馆门口纵火' },
  { cameraId: 'field', kind: 'crush', label: '操场西看台踩踏' },
  { cameraId: 'canteen', kind: 'crush', label: '食堂连廊踩踏' },
  { cameraId: 'gate', kind: 'guard', guard: 'absent', label: '正门广场不在岗' },
  { cameraId: 'gate', kind: 'guard', guard: 'phone', label: '正门广场玩手机' },
]
