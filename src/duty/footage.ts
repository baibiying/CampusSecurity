import type { IncidentKind } from './model'

/** 对照用的画面，不是永联校区自己的信号。 */
export const monitorFootage: Record<
  IncidentKind,
  { title: string; detail: string; href?: string; gif?: string; mp4?: string; startAt?: number }
> = {
  fire: {
    title: '楼道监控起火',
    detail: '一楼左侧监控拍到的电动车起火，2025年3月21日。',
    href: 'https://baijiahao.baidu.com/s?id=1842013107528266088',
    gif: '/footage/lobby-fire.gif',
  },
  crush: {
    title: '人群拥挤画面',
    detail: '央视新闻播出的韩国首尔梨泰院人群画面，2022年10月29日。',
    href: 'https://baijiahao.baidu.com/s?id=1748292350006290433',
    gif: '/footage/itaewon-crowd.gif?v=3',
  },
  guard: {
    title: '值班室里的保安',
    detail: '保安趴在值班室的桌上，报纸盖着头。',
    gif: '/footage/gate-guard.png?v=2',
  },
}
