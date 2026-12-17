import { guardLabel, kindLabel, type GuardBehavior, type IncidentKind } from './model'
import type { AlertGrade } from './live'

/** 登录时只选身份。保安是哪一位，由账号决定。 */
export const identities = ['保安', '学校安全负责人'] as const

export type Identity = (typeof identities)[number]

/** 校门口这几位保安，账号就是名字。 */
export const guardNames = ['张三', '李四', '王五'] as const

export type GuardName = (typeof guardNames)[number]

/** 120 是通知对象，不是看这个页面的角色。 */
export const viewRoles = [...guardNames, '学校安全负责人'] as const

export type ViewRole = (typeof viewRoles)[number]

export function isGuardName(name: string): name is GuardName {
  return (guardNames as readonly string[]).includes(name)
}

export type MonthHandler = GuardName | '学校安全负责人' | '120'

export type MonthStatus = '待通知' | '已通知' | '处理中' | '已解决'

export interface MonthRecord {
  id: string
  /** 越大越新，用来排序。 */
  order: number
  when: string
  place: string
  kind: IncidentKind
  guard?: GuardBehavior
  /** 模型置信度，页面上写成概率。 */
  confidence: number
  status: MonthStatus
  handler: MonthHandler
}

/**
 * 2026 年 12 月的演示台账。处理人按当时的分配写死，不跟地图上正在演的事件走。
 * 轻交给具体的一位保安，中交给学校安全负责人，重交给 120。
 */
export const monthRecords: MonthRecord[] = [
  { id: 'm17a', order: 202612170805, when: '12月17日 08:05', place: '食堂连廊 · 南', kind: 'guard', guard: 'phone', confidence: 29, status: '已通知', handler: '张三' },
  { id: 'm17b', order: 202612170712, when: '12月17日 07:12', place: '图书馆门厅 · 西', kind: 'guard', guard: 'absent', confidence: 24, status: '待通知', handler: '李四' },
  { id: 'm16', order: 202612161728, when: '12月16日 17:28', place: '正门广场 · 东', kind: 'guard', guard: 'absent', confidence: 42, status: '处理中', handler: '张三' },
  { id: 'm15', order: 202612150950, when: '12月15日 09:50', place: '教学楼中庭 · 东', kind: 'crush', confidence: 84, status: '已解决', handler: '120' },
  { id: 'm14', order: 202612141106, when: '12月14日 11:06', place: '教学楼中庭 · 西', kind: 'guard', guard: 'phone', confidence: 33, status: '已解决', handler: '李四' },
  { id: 'm13', order: 202612131655, when: '12月13日 16:55', place: '体育馆门口 · 南', kind: 'crush', confidence: 66, status: '处理中', handler: '学校安全负责人' },
  { id: 'm11', order: 202612111540, when: '12月11日 15:40', place: '操场西看台 · 东', kind: 'guard', guard: 'absent', confidence: 47, status: '已解决', handler: '张三' },
  { id: 'm10', order: 202612101320, when: '12月10日 13:20', place: '图书馆门厅 · 东', kind: 'fire', confidence: 58, status: '已解决', handler: '学校安全负责人' },
  { id: 'm9', order: 202612090822, when: '12月9日 08:22', place: '图书馆门厅 · 北', kind: 'guard', guard: 'phone', confidence: 36, status: '已解决', handler: '王五' },
  { id: 'm8', order: 202612081112, when: '12月8日 11:12', place: '操场西看台 · 南', kind: 'fire', confidence: 55, status: '已通知', handler: '学校安全负责人' },
  { id: 'm7', order: 202612071048, when: '12月7日 10:48', place: '操场西看台 · 西', kind: 'crush', confidence: 71, status: '已解决', handler: '学校安全负责人' },
  { id: 'm6', order: 202612061605, when: '12月6日 16:05', place: '体育馆门口 · 西', kind: 'guard', guard: 'absent', confidence: 44, status: '已解决', handler: '李四' },
  { id: 'm5', order: 202612051432, when: '12月5日 14:32', place: '食堂连廊 · 北', kind: 'fire', confidence: 86, status: '已解决', handler: '120' },
  { id: 'm4', order: 202612041218, when: '12月4日 12:18', place: '食堂连廊 · 东', kind: 'guard', guard: 'phone', confidence: 38, status: '已解决', handler: '张三' },
  { id: 'm3', order: 202612030915, when: '12月3日 09:15', place: '教学楼中庭 · 南', kind: 'fire', confidence: 62, status: '已解决', handler: '学校安全负责人' },
  { id: 'm2', order: 202612020740, when: '12月2日 07:40', place: '正门广场 · 南', kind: 'guard', guard: 'absent', confidence: 41, status: '已解决', handler: '王五' },
]

export function monthGrade(confidence: number): AlertGrade {
  if (confidence >= 80) return '重'
  if (confidence >= 50) return '中'
  return '轻'
}

export function monthTypeLabel(record: Pick<MonthRecord, 'kind' | 'guard'>) {
  return record.kind === 'guard' ? guardLabel(record.guard) : kindLabel(record.kind)
}

/** 某一位保安只看自己名下的；学校安全负责人看全校。 */
export function monthFor(role: ViewRole) {
  const rows = role === '学校安全负责人' ? monthRecords : monthRecords.filter((item) => item.handler === role)
  return [...rows].sort((a, b) => b.order - a.order)
}

export function monthScope(role: ViewRole) {
  if (role === '学校安全负责人') return '全校本月事件，包含各位保安、学校安全负责人和 120 的处理记录。'
  return `只列出本月分配给${role}的事件。`
}

export function roleLabel(role: ViewRole) {
  return role === '学校安全负责人' ? role : `${role} · 保安`
}

export const demoPassword = '123456'

/** 选中某个身份时，账号框里先放上的名字。 */
export function defaultAccount(identity: Identity) {
  return identity === '保安' ? guardNames[0] : '学校安全负责人'
}

/** 保安看账号是张三、李四还是王五；学校安全负责人只有自己这一个账号。 */
export function matchLogin(identity: Identity, account: string, password: string): ViewRole | null {
  if (password !== demoPassword) return null
  const name = account.trim()
  if (identity === '保安') return isGuardName(name) ? name : null
  return name === '学校安全负责人' ? name : null
}
