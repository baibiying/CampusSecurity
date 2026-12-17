import type { IncidentKind } from './model'

/** 底部画面条用的对照画面，不是永联校区此刻的信号。同一地点的四路共用一路画面。 */
export const placeFeeds: Record<string, { src: string; title: string }> = {
  gate: { src: '/footage/feed-yard.jpg', title: '楼顶活动' },
  teach: { src: '/footage/feed-class.jpg', title: '教室' },
  field: { src: '/footage/feed-track.jpg', title: '操场跑道' },
  gym: { src: '/footage/feed-track.jpg', title: '操场跑道' },
  canteen: { src: '/footage/feed-hall.jpg', title: '教学楼走廊' },
  library: { src: '/footage/feed-hall.jpg', title: '教学楼走廊' },
}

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

/** 玩手机单独用柜台前的画面。传来的是一帧，不是会动的片段。 */
export const guardPhoneFootage = {
  title: '柜台前的保安',
  detail: '保安站在柜台前，手里拿着手机。',
  gif: '/footage/guard-phone.png?v=1',
}
