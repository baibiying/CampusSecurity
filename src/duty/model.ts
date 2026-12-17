/** 同一地点的摄像头用朝向区分，比如东、南、西、北。 */
export type Facing = 'east' | 'south' | 'west' | 'north'

export const facingOrder: Facing[] = ['east', 'south', 'west', 'north']

export function facingLabel(facing: Facing) {
  if (facing === 'east') return '东'
  if (facing === 'south') return '南'
  if (facing === 'west') return '西'
  return '北'
}

export interface PlaceDef {
  id: string
  name: string
  lng: number
  lat: number
  facings: Facing[]
}

export interface CameraDef {
  id: string
  placeId: string
  facing: Facing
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

export const campusPlaces: PlaceDef[] = [
  { id: 'gate', name: '正门广场', lng: 120.70639, lat: 31.84955, facings: facingOrder },
  { id: 'teach', name: '教学楼中庭', lng: 120.70662, lat: 31.84992, facings: facingOrder },
  { id: 'field', name: '操场西看台', lng: 120.70605, lat: 31.84972, facings: facingOrder },
  { id: 'gym', name: '体育馆门口', lng: 120.70695, lat: 31.84948, facings: facingOrder },
  { id: 'canteen', name: '食堂连廊', lng: 120.70678, lat: 31.85012, facings: facingOrder },
  { id: 'library', name: '图书馆门厅', lng: 120.70622, lat: 31.85002, facings: facingOrder },
]

/** 朝向摄像头离地点中心大约 12 米，地图上才分得开。 */
const CAMERA_OFFSET_M = 12

function cameraPoint(lng: number, lat: number, facing: Facing) {
  const north = facing === 'north' ? CAMERA_OFFSET_M : facing === 'south' ? -CAMERA_OFFSET_M : 0
  const east = facing === 'east' ? CAMERA_OFFSET_M : facing === 'west' ? -CAMERA_OFFSET_M : 0
  return {
    lat: lat + north / 111320,
    lng: lng + east / (111320 * Math.cos((lat * Math.PI) / 180)),
  }
}

export const campusCameras: CameraDef[] = campusPlaces.flatMap((place) =>
  place.facings.map((facing) => ({
    id: `${place.id}-${facing}`,
    placeId: place.id,
    facing,
    name: `${place.name} · ${facingLabel(facing)}`,
    place: place.name,
    ...cameraPoint(place.lng, place.lat, facing),
  })),
)

// 可见光火情样例视频点位，暂代未接入的红外/实时火源监控。
export const demoFireCamera: CameraDef = {
  id: 'fire-sample', placeId: 'teach', facing: 'south',
  name: '火情演示 · 可见光样例', place: '教学楼中庭',
  lng: 120.70662, lat: 31.84992,
}

export const campusView = { lng: 120.7065, lat: 31.84982, zoom: 18 }

export const campusFacts = [
  { label: '建筑面积', value: '4.4万㎡' },
  { label: '在校学生', value: '1030人' },
  { label: '办学规模', value: '6轨36班' },
  { label: '普通教室', value: '36间' },
  { label: '专用教室', value: '28间' },
  { label: '建设投入', value: '1亿多元' },
]

/** 任一摄像头都能触发这些事件。图标代表类型，地点仍是摄像头名字。 */
export const eventKinds: { kind: IncidentKind; guard?: GuardBehavior; label: string }[] = [
  { kind: 'fire', label: '纵火' },
  { kind: 'crush', label: '人员踩踏' },
  { kind: 'guard', guard: 'absent', label: '不在岗' },
  { kind: 'guard', guard: 'phone', label: '玩手机' },
]
