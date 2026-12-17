import { Link } from 'react-router-dom'
import {
  ArrowRight,
  Camera,
  ScanEye,
  Shield,
  Sparkles,
  UserRoundCog,
} from 'lucide-react'

const flows = [
  {
    title: '接入现有监控',
    desc: '小区 / 校门摄像头视频流直连',
    icon: Camera,
  },
  {
    title: 'AI 行为识别',
    desc: '不文明行为 + 保安异常姿态',
    icon: ScanEye,
  },
  {
    title: '实时告警派单',
    desc: '高置信度事件秒级触达',
    icon: Shield,
  },
  {
    title: '人工复核闭环',
    desc: '到场处置、留痕、复盘',
    icon: UserRoundCog,
  },
]

export function Home() {
  return (
    <>
      <section className="hero">
        <div className="hero-kicker">
          <Sparkles size={14} />
          社区服务命题 Demo · 永联村
        </div>
        <h1>让监控会看：AI 识别不文明与离岗行为</h1>
        <p>
          围绕黑客松两大命题：小区不文明行为 AI 巡查，以及学校门口保安异常行为 AI
          识别。复用已有摄像头，把「靠人盯、靠抽查」变成「全时识别、即时处置」。
        </p>
        <div className="hero-actions">
          <Link className="btn btn-primary" to="/patrol">
            社区文明巡查 <ArrowRight size={16} />
          </Link>
          <Link className="btn btn-ghost" to="/attendance">
            校门在岗识别
          </Link>
        </div>
      </section>

      <section className="section">
        <div className="section-head">
          <div>
            <h2>命题对照</h2>
            <p>直接对应现场痛点与已有监控条件</p>
          </div>
        </div>
        <div className="grid-2">
          <article className="card prompt-card">
            <span className="tag">命题一 · 社区服务</span>
            <h3>社区安防与文明行为巡查</h3>
            <p>
              陌生车辆、贴广告、乱停车、楼道堆物等主要依靠保安人工巡查和事后处理：人力成本高、无法
              24 小时覆盖、易漏查。小区已有监控采集画面，但缺少自动识别能力。
            </p>
            <div className="chip-row">
              <span className="chip">复用现有摄像头</span>
              <span className="chip">AI 自动检出</span>
              <span className="chip">一键派单闭环</span>
            </div>
            <div style={{ marginTop: '1.1rem' }}>
              <Link className="btn btn-primary" to="/patrol">
                进入文明巡查台 <ArrowRight size={16} />
              </Link>
            </div>
          </article>

          <article className="card prompt-card">
            <span className="tag">命题二 · 社区服务</span>
            <h3>固定点位在岗与现场行为</h3>
            <p>
              学校门口保安站岗依赖人工识别离岗、玩手机等异常；已有监控可看到状态，但无法自动判定行为。
              Demo 演示姿态 / 围栏识别，把异常发现时延从「回看录像」压缩到秒级。
            </p>
            <div className="chip-row">
              <span className="chip">离岗识别</span>
              <span className="chip">玩手机检测</span>
              <span className="chip">实时告警复核</span>
            </div>
            <div style={{ marginTop: '1.1rem' }}>
              <Link className="btn btn-primary" to="/attendance">
                进入在岗识别台 <ArrowRight size={16} />
              </Link>
            </div>
          </article>
        </div>
      </section>

      <section className="section">
        <div className="section-head">
          <div>
            <h2>演示路径</h2>
            <p>答辩时可按这 4 步讲清落地方式</p>
          </div>
        </div>
        <div className="flow">
          {flows.map((item) => {
            const Icon = item.icon
            return (
              <div className="card flow-step" key={item.title}>
                <Icon size={22} color="#1f6b4a" />
                <strong>{item.title}</strong>
                <span>{item.desc}</span>
              </div>
            )
          })}
        </div>
      </section>

      <section className="section">
        <div className="grid-3">
          <div className="card stat">
            <div className="label">小区 AI 日均检出（演示）</div>
            <div className="value">49</div>
            <div className="delta up">较纯人工巡查多发现约 1.7 倍</div>
          </div>
          <div className="card stat">
            <div className="label">保安异常平均发现时延</div>
            <div className="value">30 秒</div>
            <div className="delta up">对比人工回看约 45 分钟</div>
          </div>
          <div className="card stat">
            <div className="label">夜间可持续巡查</div>
            <div className="value">24h</div>
            <div className="delta up">不增加保安班次成本</div>
          </div>
        </div>
      </section>

      <p className="footer-note">
        永联智管家 Demo · 仅用于张家港市永联村黑客松命题演示，识别结果为模拟样例
      </p>
    </>
  )
}
