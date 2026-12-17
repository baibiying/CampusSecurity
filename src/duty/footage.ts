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

/**
 * 模拟事件的画面说明。实际画面统一由算法后端提供：
 * 后端逐帧读取对应演示视频并叠加检测框/骨架/关键点等模型标注，前端用 MJPEG 播放。
 */
export const monitorFootage: Record<IncidentKind, { title: string; detail: string }> = {
  fire: {
    title: '火情可见光样例',
    detail: '依据火源中心亮度、温度（红色通道）与围绕中心的扩散/flicker 变化估计火源置信度，区分红色帽子与移动亮物体。',
  },
  crush: {
    title: '人群密集画面',
    detail: '人群检测与姿态骨架、人与人距离/过近连线标注。',
  },
  guard: {
    title: '保安在岗监测',
    detail: '在岗/不在岗/玩手机演示：岗位区域 ROI、人员检测框、姿态骨架与行为标注。',
  },
}
