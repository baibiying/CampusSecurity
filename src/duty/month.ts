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
 * 时间故意扎在几个忙时段里，同一小时同类型会叠到 2～4，避免曲线全是 1。
 */
export const monthRecords: MonthRecord[] = [
  // 17 日早晨：不在岗扎堆；上午玩手机；中午纵火+踩踏；傍晚玩手机
  { id: 'm17a', order: 202612170748, when: '12月17日 07:48', place: '图书馆门厅 · 西', kind: 'guard', guard: 'absent', confidence: 24, status: '待通知', handler: '李四' },
  { id: 'm17b', order: 202612170712, when: '12月17日 07:12', place: '正门广场 · 北', kind: 'guard', guard: 'absent', confidence: 38, status: '待通知', handler: '王五' },
  { id: 'm17c', order: 202612170805, when: '12月17日 08:05', place: '食堂连廊 · 南', kind: 'guard', guard: 'phone', confidence: 29, status: '已通知', handler: '张三' },
  { id: 'm17d', order: 202612170819, when: '12月17日 08:19', place: '教学楼中庭 · 北', kind: 'guard', guard: 'phone', confidence: 33, status: '已通知', handler: '李四' },
  { id: 'm17e', order: 202612170841, when: '12月17日 08:41', place: '正门广场 · 南', kind: 'guard', guard: 'phone', confidence: 22, status: '已通知', handler: '张三' },
  { id: 'm17f', order: 202612171218, when: '12月17日 12:18', place: '食堂连廊 · 东', kind: 'fire', confidence: 52, status: '处理中', handler: '学校安全负责人' },
  { id: 'm17g', order: 202612171233, when: '12月17日 12:33', place: '体育馆门口 · 南', kind: 'fire', confidence: 61, status: '已通知', handler: '学校安全负责人' },
  { id: 'm17h', order: 202612171240, when: '12月17日 12:40', place: '操场西看台 · 西', kind: 'crush', confidence: 76, status: '已通知', handler: '学校安全负责人' },
  { id: 'm17i', order: 202612171807, when: '12月17日 18:07', place: '教学楼中庭 · 东', kind: 'guard', guard: 'phone', confidence: 27, status: '待通知', handler: '张三' },
  { id: 'm17j', order: 202612171822, when: '12月17日 18:22', place: '体育馆门口 · 西', kind: 'guard', guard: 'absent', confidence: 35, status: '待通知', handler: '王五' },
  { id: 'm17k', order: 202612171848, when: '12月17日 18:48', place: '食堂连廊 · 西', kind: 'guard', guard: 'phone', confidence: 31, status: '待通知', handler: '李四' },

  // 16 日：早上一处；傍晚不在岗连发
  { id: 'm16a', order: 202612160816, when: '12月16日 08:16', place: '操场西看台 · 南', kind: 'crush', confidence: 64, status: '已通知', handler: '学校安全负责人' },
  { id: 'm16b', order: 202612160850, when: '12月16日 08:50', place: '教学楼中庭 · 北', kind: 'crush', confidence: 58, status: '已通知', handler: '学校安全负责人' },
  { id: 'm16c', order: 202612161705, when: '12月16日 17:05', place: '图书馆门厅 · 北', kind: 'guard', guard: 'absent', confidence: 42, status: '处理中', handler: '张三' },
  { id: 'm16d', order: 202612161718, when: '12月16日 17:18', place: '正门广场 · 东', kind: 'guard', guard: 'absent', confidence: 36, status: '处理中', handler: '李四' },
  { id: 'm16e', order: 202612161728, when: '12月16日 17:28', place: '体育馆门口 · 北', kind: 'guard', guard: 'absent', confidence: 44, status: '处理中', handler: '王五' },
  { id: 'm16f', order: 202612161741, when: '12月16日 17:41', place: '食堂连廊 · 南', kind: 'guard', guard: 'absent', confidence: 31, status: '已通知', handler: '张三' },

  // 15 日：上午踩踏+纵火叠在一起；夜里单独纵火
  { id: 'm15a', order: 202612150918, when: '12月15日 09:18', place: '体育馆门口 · 北', kind: 'crush', confidence: 69, status: '已解决', handler: '学校安全负责人' },
  { id: 'm15b', order: 202612150935, when: '12月15日 09:35', place: '教学楼中庭 · 东', kind: 'crush', confidence: 84, status: '已解决', handler: '120' },
  { id: 'm15c', order: 202612150950, when: '12月15日 09:50', place: '食堂连廊 · 北', kind: 'fire', confidence: 57, status: '已解决', handler: '学校安全负责人' },
  { id: 'm15d', order: 202612152015, when: '12月15日 20:15', place: '图书馆门厅 · 西', kind: 'fire', confidence: 91, status: '已解决', handler: '120' },
  { id: 'm15e', order: 202612152042, when: '12月15日 20:42', place: '正门广场 · 西', kind: 'fire', confidence: 55, status: '已解决', handler: '学校安全负责人' },

  // 14 日：中午玩手机连着三起；傍晚踩踏
  { id: 'm14a', order: 202612141106, when: '12月14日 11:06', place: '教学楼中庭 · 西', kind: 'guard', guard: 'phone', confidence: 33, status: '已解决', handler: '李四' },
  { id: 'm14b', order: 202612141118, when: '12月14日 11:18', place: '图书馆门厅 · 东', kind: 'guard', guard: 'phone', confidence: 28, status: '已解决', handler: '张三' },
  { id: 'm14c', order: 202612141141, when: '12月14日 11:41', place: '正门广场 · 南', kind: 'guard', guard: 'phone', confidence: 41, status: '已解决', handler: '王五' },
  { id: 'm14d', order: 202612141648, when: '12月14日 16:48', place: '正门广场 · 东', kind: 'crush', confidence: 69, status: '处理中', handler: '学校安全负责人' },

  // 13 日：下午踩踏两起
  { id: 'm13a', order: 202612131620, when: '12月13日 16:20', place: '操场西看台 · 南', kind: 'crush', confidence: 54, status: '已解决', handler: '学校安全负责人' },
  { id: 'm13b', order: 202612131655, when: '12月13日 16:55', place: '体育馆门口 · 南', kind: 'crush', confidence: 66, status: '处理中', handler: '学校安全负责人' },

  // 12 日：中午纵火三起；晚上不在岗
  { id: 'm12a', order: 202612121308, when: '12月12日 13:08', place: '食堂连廊 · 南', kind: 'fire', confidence: 83, status: '已解决', handler: '120' },
  { id: 'm12b', order: 202612121322, when: '12月12日 13:22', place: '教学楼中庭 · 西', kind: 'fire', confidence: 58, status: '已解决', handler: '学校安全负责人' },
  { id: 'm12c', order: 202612121336, when: '12月12日 13:36', place: '图书馆门厅 · 南', kind: 'fire', confidence: 72, status: '已解决', handler: '学校安全负责人' },
  { id: 'm12d', order: 202612121920, when: '12月12日 19:20', place: '体育馆门口 · 南', kind: 'guard', guard: 'absent', confidence: 46, status: '已解决', handler: '李四' },
  { id: 'm12e', order: 202612121944, when: '12月12日 19:44', place: '操场西看台 · 北', kind: 'guard', guard: 'absent', confidence: 39, status: '已解决', handler: '王五' },

  // 11 日：上午踩踏；下午不在岗两起
  { id: 'm11a', order: 202612110918, when: '12月11日 09:18', place: '食堂连廊 · 西', kind: 'crush', confidence: 81, status: '已解决', handler: '120' },
  { id: 'm11b', order: 202612111540, when: '12月11日 15:40', place: '操场西看台 · 东', kind: 'guard', guard: 'absent', confidence: 47, status: '已解决', handler: '张三' },
  { id: 'm11c', order: 202612111556, when: '12月11日 15:56', place: '正门广场 · 西', kind: 'guard', guard: 'absent', confidence: 34, status: '已解决', handler: '李四' },

  // 10 日：中午纵火两起+玩手机；傍晚踩踏
  { id: 'm10a', order: 202612101320, when: '12月10日 13:20', place: '图书馆门厅 · 东', kind: 'fire', confidence: 58, status: '已解决', handler: '学校安全负责人' },
  { id: 'm10b', order: 202612101338, when: '12月10日 13:38', place: '体育馆门口 · 东', kind: 'fire', confidence: 86, status: '已解决', handler: '120' },
  { id: 'm10c', order: 202612101352, when: '12月10日 13:52', place: '教学楼中庭 · 北', kind: 'guard', guard: 'phone', confidence: 25, status: '已解决', handler: '李四' },
  { id: 'm10d', order: 202612101805, when: '12月10日 18:05', place: '正门广场 · 南', kind: 'crush', confidence: 63, status: '已解决', handler: '学校安全负责人' },
  { id: 'm10e', order: 202612101827, when: '12月10日 18:27', place: '操场西看台 · 西', kind: 'crush', confidence: 71, status: '已解决', handler: '学校安全负责人' },

  // 9 日：早晨玩手机两起；下午纵火
  { id: 'm9a', order: 202612090808, when: '12月9日 08:08', place: '食堂连廊 · 东', kind: 'guard', guard: 'phone', confidence: 29, status: '已解决', handler: '张三' },
  { id: 'm9b', order: 202612090822, when: '12月9日 08:22', place: '图书馆门厅 · 北', kind: 'guard', guard: 'phone', confidence: 36, status: '已解决', handler: '王五' },
  { id: 'm9c', order: 202612091440, when: '12月9日 14:40', place: '操场西看台 · 东', kind: 'fire', confidence: 74, status: '已解决', handler: '学校安全负责人' },

  // 8 日：上午纵火三起
  { id: 'm8a', order: 202612081105, when: '12月8日 11:05', place: '教学楼中庭 · 南', kind: 'fire', confidence: 55, status: '已通知', handler: '学校安全负责人' },
  { id: 'm8b', order: 202612081112, when: '12月8日 11:12', place: '操场西看台 · 南', kind: 'fire', confidence: 62, status: '已通知', handler: '学校安全负责人' },
  { id: 'm8c', order: 202612081129, when: '12月8日 11:29', place: '体育馆门口 · 北', kind: 'fire', confidence: 88, status: '已解决', handler: '120' },

  // 7 日：上午踩踏两起；下午不在岗
  { id: 'm7a', order: 202612071022, when: '12月7日 10:22', place: '正门广场 · 东', kind: 'crush', confidence: 54, status: '已解决', handler: '学校安全负责人' },
  { id: 'm7b', order: 202612071048, when: '12月7日 10:48', place: '操场西看台 · 西', kind: 'crush', confidence: 71, status: '已解决', handler: '学校安全负责人' },
  { id: 'm7c', order: 202612071615, when: '12月7日 16:15', place: '教学楼中庭 · 南', kind: 'guard', guard: 'absent', confidence: 49, status: '已解决', handler: '张三' },

  // 5 日：早晨不在岗三起；下午纵火
  { id: 'm5a', order: 202612050905, when: '12月5日 09:05', place: '正门广场 · 西', kind: 'guard', guard: 'absent', confidence: 37, status: '已解决', handler: '李四' },
  { id: 'm5b', order: 202612050918, when: '12月5日 09:18', place: '食堂连廊 · 北', kind: 'guard', guard: 'absent', confidence: 42, status: '已解决', handler: '张三' },
  { id: 'm5c', order: 202612050941, when: '12月5日 09:41', place: '图书馆门厅 · 南', kind: 'guard', guard: 'absent', confidence: 28, status: '已解决', handler: '王五' },
  { id: 'm5d', order: 202612051432, when: '12月5日 14:32', place: '食堂连廊 · 北', kind: 'fire', confidence: 86, status: '已解决', handler: '120' },

  // 4 日：中午玩手机两起
  { id: 'm4a', order: 202612041218, when: '12月4日 12:18', place: '食堂连廊 · 东', kind: 'guard', guard: 'phone', confidence: 38, status: '已解决', handler: '张三' },
  { id: 'm4b', order: 202612041236, when: '12月4日 12:36', place: '教学楼中庭 · 东', kind: 'guard', guard: 'phone', confidence: 26, status: '已解决', handler: '李四' },
  { id: 'm4c', order: 202612040830, when: '12月4日 08:30', place: '图书馆门厅 · 南', kind: 'crush', confidence: 63, status: '已解决', handler: '学校安全负责人' },

  // 3 日：上午纵火两起
  { id: 'm3a', order: 202612030915, when: '12月3日 09:15', place: '教学楼中庭 · 南', kind: 'fire', confidence: 62, status: '已解决', handler: '学校安全负责人' },
  { id: 'm3b', order: 202612030938, when: '12月3日 09:38', place: '体育馆门口 · 西', kind: 'fire', confidence: 77, status: '已解决', handler: '学校安全负责人' },
  { id: 'm3c', order: 202612031548, when: '12月3日 15:48', place: '操场西看台 · 北', kind: 'guard', guard: 'absent', confidence: 45, status: '已解决', handler: '张三' },

  // 2 日：夜里纵火两起；白天零散
  { id: 'm2a', order: 202612020740, when: '12月2日 07:40', place: '正门广场 · 南', kind: 'guard', guard: 'absent', confidence: 41, status: '已解决', handler: '王五' },
  { id: 'm2b', order: 202612021205, when: '12月2日 12:05', place: '教学楼中庭 · 北', kind: 'guard', guard: 'phone', confidence: 28, status: '已解决', handler: '李四' },
  { id: 'm2c', order: 202612022110, when: '12月2日 21:10', place: '体育馆门口 · 东', kind: 'fire', confidence: 88, status: '已解决', handler: '120' },
  { id: 'm2d', order: 202612022128, when: '12月2日 21:28', place: '食堂连廊 · 西', kind: 'fire', confidence: 53, status: '已解决', handler: '学校安全负责人' },

  // 1 日：早晨不在岗两起；傍晚玩手机三起
  { id: 'm1a', order: 202612010720, when: '12月1日 07:20', place: '正门广场 · 北', kind: 'guard', guard: 'absent', confidence: 40, status: '已解决', handler: '王五' },
  { id: 'm1b', order: 202612010744, when: '12月1日 07:44', place: '图书馆门厅 · 西', kind: 'guard', guard: 'absent', confidence: 32, status: '已解决', handler: '李四' },
  { id: 'm1c', order: 202612011812, when: '12月1日 18:12', place: '操场西看台 · 东', kind: 'guard', guard: 'phone', confidence: 24, status: '已解决', handler: '王五' },
  { id: 'm1d', order: 202612011840, when: '12月1日 18:40', place: '食堂连廊 · 西', kind: 'guard', guard: 'phone', confidence: 31, status: '已解决', handler: '张三' },
  { id: 'm1e', order: 202612011855, when: '12月1日 18:55', place: '教学楼中庭 · 南', kind: 'guard', guard: 'phone', confidence: 37, status: '已解决', handler: '李四' },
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
