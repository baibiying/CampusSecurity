import { useEffect, useMemo, useRef, useState } from 'react'
import {
  campusCameras,
  campusFacts,
  campusPlaces,
  campusView,
  eventKinds,
  facingLabel,
  guardLabel,
  kindLabel,
  type GuardBehavior,
  type IncidentKind,
} from './model'
import {
  alertNotice,
  crowdLayers,
  defaultThresholds,
  formatClock,
  formatDuration,
  ingestFrames,
  notifyLabel,
  notifyOptions,
  type AlertThresholds,
  type ArmedWatch,
  type LiveIncident,
} from './live'
import { monitorFootage } from './footage'
import { EventGlyph, GuardIcon, RealMap } from './RealMap'

export function DutyApp() {
  const [armed, setArmed] = useState<ArmedWatch[]>(() => {
    const startedAt = Date.now()
    return [
      { cameraId: 'teach-south', kind: 'fire', sinceSeq: 0, startedAt },
      { cameraId: 'field-west', kind: 'crush', sinceSeq: 0, startedAt },
      { cameraId: 'gate-south', kind: 'guard', guard: 'absent', sinceSeq: 0, startedAt },
    ]
  })
  const [seq, setSeq] = useState(1)
  const [selectedCam, setSelectedCam] = useState('teach-south')
  const [panel, setPanel] = useState<null | 'campus' | 'threshold'>(null)
  const [thresholds, setThresholds] = useState<AlertThresholds>(defaultThresholds)
  const [monitor, setMonitor] = useState<LiveIncident | null>(null)

  useEffect(() => {
    for (const clip of Object.values(monitorFootage)) {
      if (!clip.gif) continue
      const img = new Image()
      img.src = clip.gif
    }
  }, [])

  useEffect(() => {
    const timer = window.setInterval(() => setSeq((current) => current + 1), 800)
    return () => window.clearInterval(timer)
  }, [])

  const { frames, incidents } = useMemo(
    () => ingestFrames(armed, seq, campusCameras, Date.now(), thresholds),
    [armed, seq, thresholds],
  )

  useEffect(() => {
    setMonitor((current) => (current && incidents.some((item) => item.id === current.id) ? current : null))
  }, [incidents])
  const frameOf = (id: string) => frames.find((frame) => frame.cameraId === id)
  const latest = frames[0]

  const toggle = (cameraId: string, kind: IncidentKind, guard?: GuardBehavior) => {
    setSelectedCam(cameraId)
    setArmed((prev) => {
      const on = prev.some((item) => item.cameraId === cameraId && item.kind === kind && item.guard === guard)
      if (on) return prev.filter((item) => item.cameraId !== cameraId)
      return [
        ...prev.filter((item) => item.cameraId !== cameraId),
        { cameraId, kind, guard, sinceSeq: seq, startedAt: Date.now() },
      ]
    })
  }

  return (
    <div className="duty">
      <header className="duty-top">
        <div className="duty-title">
          <strong>校园安防实况</strong>
          <span>南丰小学永联校区 · 监控画面实时接入</span>
        </div>
        <div className="duty-stats">
          <b>{campusCameras.length}</b> 路在传
          <b className={incidents.length ? 'hot' : ''}>{incidents.length}</b> 起事件
          <span>已接收 {seq * campusCameras.length} 帧</span>
        </div>
        <div className="duty-actions">
          <button type="button" onClick={() => setPanel('threshold')}>
            通知门槛
          </button>
          <button type="button" onClick={() => setPanel('campus')}>
            校园概况
          </button>
        </div>
      </header>

      <div className="duty-body">
        <aside className="sim">
          <h3>监控接入</h3>
          <p>
            每个地点有东、南、西、北四路摄像头，画面一直在进。识别算法还没接。先点朝向，再点事件图标，地图上这一路的位置就会出现这件事。再点一次同一个图标就结束。
          </p>
          {campusPlaces.map((place, index) => {
            const cameras = campusCameras.filter((camera) => camera.placeId === place.id)
            const camera =
              cameras.find((item) => item.id === selectedCam) ??
              cameras.find((item) => armed.some((watch) => watch.cameraId === item.id)) ??
              cameras[0]
            const watch = armed.find((item) => item.cameraId === camera.id)
            const live = cameras.some((item) => armed.some((itemWatch) => itemWatch.cameraId === item.id))
            return (
              <div key={place.id} className={`cam-row ${live ? 'live' : ''} ${camera.id === selectedCam ? 'picked' : ''}`}>
                <button type="button" className="place" onClick={() => setSelectedCam(camera.id)}>
                  <i>{index + 1}</i>
                  {place.name}
                </button>
                <div className="facing-picks">
                  {cameras.map((item) => {
                    const itemWatch = armed.find((itemWatch) => itemWatch.cameraId === item.id)
                    return (
                      <button
                        key={item.id}
                        type="button"
                        className={`${item.id === camera.id ? 'picked' : ''} ${itemWatch ? 'live' : ''}`}
                        aria-label={`${place.name}${facingLabel(item.facing)}`}
                        onClick={() => setSelectedCam(item.id)}
                      >
                        {facingLabel(item.facing)}
                      </button>
                    )
                  })}
                </div>
                <div className="kind-picks">
                  {eventKinds.map((item) => {
                    const on = watch?.kind === item.kind && watch.guard === item.guard
                    return (
                      <button
                        key={item.label}
                        type="button"
                        className={on ? 'on' : ''}
                        aria-label={on ? `结束 · ${camera.name}${item.label}` : `${camera.name}${item.label}`}
                        title={on ? `结束${item.label}` : item.label}
                        onClick={() => toggle(camera.id, item.kind, item.guard)}
                      >
                        <EventGlyph kind={item.kind} guard={item.guard} />
                      </button>
                    )
                  })}
                </div>
              </div>
            )
          })}
        </aside>

        <section className="stage">
          <RealMap
            cameras={campusCameras}
            activeId={selectedCam}
            alertIds={incidents.map((item) => item.cameraId)}
            view={campusView}
            incidents={incidents}
            notify={thresholds.notify}
            tick={seq}
            onPick={setSelectedCam}
            onOpen={setMonitor}
          />
          {monitor ? null : (
            <div className="ticker">
              最新帧 {latest ? new Date(latest.at).toLocaleTimeString('zh-CN', { hour12: false }) : ''} · 第 {seq} 帧
              {incidents.length
                ? ` · ${incidents.map((item) => `${item.name} ${item.kind === 'guard' ? guardLabel(item.guard) : kindLabel(item.kind)}`).join('、')}`
                : ' · 暂无事件'}
            </div>
          )}
          {monitor ? <Monitor incident={monitor} onClose={() => setMonitor(null)} /> : null}
        </section>

        <aside className={`inbox ${incidents.length ? 'busy' : ''}`}>
          <h3>地图上的实况</h3>
          <p className="notice-rule">
            轻通知{notifyLabel(thresholds.notify.轻)}，中通知{notifyLabel(thresholds.notify.中)}，重通知
            {notifyLabel(thresholds.notify.重)}。
          </p>
          {incidents.length === 0 ? (
            <div className="inbox-empty">
              <strong>画面在传，还没有事件</strong>
              <p>某一路认出纵火、踩踏或安保异常后，出事地点会按后续帧变。</p>
            </div>
          ) : (
            incidents.map((item) => {
              const notice = alertNotice(item.grade, thresholds.notify)
              return (
              <article key={item.id} className="task">
                <div className="task-top">
                  <strong aria-label={item.kind === 'guard' ? guardLabel(item.guard) : kindLabel(item.kind)}>
                    <EventGlyph kind={item.kind} guard={item.guard} />
                  </strong>
                  <span>第 {item.frames} 帧</span>
                </div>
                <p className={`notice ${notice.tone}`}>
                  {notice.grade} · 通知{notice.who}
                </p>
                <p>
                  {item.name}
                  {` · 置信度 ${Math.round(item.confidence * 100)}%`}
                  {item.kind === 'fire'
                    ? ` · 蔓延 ${item.spreadMeters.toFixed(0)} 米`
                    : item.kind === 'crush'
                      ? ` · 约 ${item.people} 人 · 堆叠 ${crowdLayers(item.people)} 层`
                      : null}
                </p>
                <p className="warn-line">
                  {formatClock(item.startedAt)} 开始 · 已持续 {formatDuration(item.updatedAt - item.startedAt)}
                </p>
                <div className="task-ops">
                  <button type="button" onClick={() => setMonitor(item)}>
                    看监控画面
                  </button>
                  <button type="button" onClick={() => toggle(item.cameraId, item.kind, item.guard)}>
                    这路不再报
                  </button>
                </div>
              </article>
              )
            })
          )}
        </aside>
      </div>

      <footer className="film">
        {campusCameras.map((camera) => {
          const hit = frameOf(camera.id)?.recognition
          return (
            <button
              key={camera.id}
              type="button"
              className={`thumb ${selectedCam === camera.id ? 'on' : ''} ${hit ? 'alert' : ''}`}
              onClick={() => setSelectedCam(camera.id)}
            >
              <div className={`feed-view ${hit?.kind ?? 'calm'}`}>
                <i className="scan" />
                <b>#{seq}</b>
                {hit?.kind === 'fire' ? <span className="feed-mark flame-mark" /> : null}
                {hit?.kind === 'crush' ? (
                  <span className="feed-crowd">
                    <Person />
                    <Person />
                    <Person />
                  </span>
                ) : null}
                {hit?.kind === 'guard' ? (
                  <span className="feed-guard">
                    <GuardIcon className="guard-icon" />
                  </span>
                ) : null}
              </div>
              <em>
                {camera.name}
                {hit ? <EventGlyph kind={hit.kind} guard={hit.guard} /> : ' · 在传'}
              </em>
            </button>
          )
        })}
      </footer>

      {panel === 'threshold' ? (
        <ThresholdDialog thresholds={thresholds} onChange={setThresholds} onClose={() => setPanel(null)} />
      ) : null}

      {panel === 'campus' ? (
        <div className="mask" onClick={() => setPanel(null)}>
          <div className="dialog wide" onClick={(event) => event.stopPropagation()}>
            <h3>南丰小学永联校区</h3>
            <p>张家港市南丰镇永联路 288 号。2014 年秋新校舍启用，由南丰镇和永联村共同建设。</p>
            <div className="campus-grid">
              {campusFacts.map((item) => (
                <div key={item.label}>
                  <b>{item.value}</b>
                  <span>{item.label}</span>
                </div>
              ))}
            </div>
            <p>
              学生都来自农村，约四分之三是来自全国 21 个省区市的新市民子女。校园有 300
              米跑道运动场，以及体育馆、图书馆、科技馆、交通安全教育馆和永联教育形象馆。
            </p>
            <p className="campus-note">
              学生人数为 2015 年公开报道；建筑面积、班级和教室是新校落成时的公开数字。
            </p>
            <button type="button" className="close-dialog" onClick={() => setPanel(null)}>
              关闭
            </button>
          </div>
        </div>
      ) : null}
    </div>
  )
}

function ThresholdDialog({
  thresholds,
  onChange,
  onClose,
}: {
  thresholds: AlertThresholds
  onChange: (next: AlertThresholds) => void
  onClose: () => void
}) {
  return (
    <div className="mask" onClick={onClose}>
      <div className="dialog" onClick={(event) => event.stopPropagation()}>
        <h3>通知门槛</h3>
        <section className="threshold-group">
          <h4>通知谁</h4>
          {(['轻', '中', '重'] as const).map((grade) => (
            <div key={grade} className="notify-row">
              <span>{grade}</span>
              <div className="notify-picks">
                {notifyOptions.map((who) => (
                  <label key={who}>
                    <input
                      type="checkbox"
                      checked={thresholds.notify[grade].includes(who)}
                      onChange={(event) => {
                        const picked = notifyOptions.filter((option) =>
                          option === who ? event.target.checked : thresholds.notify[grade].includes(option),
                        )
                        onChange({ ...thresholds, notify: { ...thresholds.notify, [grade]: [...picked] } })
                      }}
                    />
                    {who}
                  </label>
                ))}
              </div>
            </div>
          ))}
        </section>
        <section className="threshold-group">
          <h4>严重程度 · 模型置信度</h4>
          <p className="threshold">
            <span>
              轻
              <b>不到 {thresholds.confidenceMid}%</b>
            </span>
          </p>
          <label className="threshold mid">
            <span>
              中
              <b>{thresholds.confidenceMid}%</b>
            </span>
            <input
              type="range"
              min={0}
              max={100}
              step={1}
              value={thresholds.confidenceMid}
              onChange={(event) => {
                const confidenceMid = Math.min(99, Number(event.target.value))
                const confidenceHeavy = Math.max(thresholds.confidenceHeavy, confidenceMid + 1)
                onChange({ ...thresholds, confidenceMid, confidenceHeavy })
              }}
            />
          </label>
          <label className="threshold heavy">
            <span>
              重
              <b>{thresholds.confidenceHeavy}%</b>
            </span>
            <input
              type="range"
              min={0}
              max={100}
              step={1}
              value={thresholds.confidenceHeavy}
              onChange={(event) => {
                const confidenceHeavy = Math.max(1, Number(event.target.value))
                const confidenceMid = Math.min(thresholds.confidenceMid, confidenceHeavy - 1)
                onChange({ ...thresholds, confidenceMid, confidenceHeavy })
              }}
            />
          </label>
        </section>
        <button type="button" className="close-dialog" onClick={onClose}>
          关闭
        </button>
      </div>
    </div>
  )
}

function Monitor({ incident, onClose }: { incident: LiveIncident; onClose: () => void }) {
  if (incident.kind === 'guard') {
    const behavior = guardLabel(incident.guard)
    return (
      <div className="monitor">
        <header>
          <strong>
            {incident.name} · {behavior}
          </strong>
          <button type="button" onClick={onClose}>
            关
          </button>
        </header>
        <img src={monitorFootage.guard.gif} alt={monitorFootage.guard.title} />
        <p>对照用的画面，不是永联校区此刻的信号。{monitorFootage.guard.detail}</p>
      </div>
    )
  }
  const clip = monitorFootage[incident.kind]
  const videoRef = useRef<HTMLVideoElement>(null)

  useEffect(() => {
    const video = videoRef.current
    if (!video || !clip.mp4) return
    const begin = () => {
      if (clip.startAt) video.currentTime = clip.startAt
      video.play().catch(() => undefined)
    }
    video.src = clip.mp4
    video.addEventListener('loadedmetadata', begin, { once: true })
    return () => video.removeEventListener('loadedmetadata', begin)
  }, [clip])

  return (
    <div className="monitor">
      <header>
        <strong>
          {incident.name} · {clip.title}
        </strong>
        <button type="button" onClick={onClose}>
          关
        </button>
      </header>
      {clip.gif ? (
        <img src={clip.gif} alt={clip.title} decoding="sync" fetchPriority="high" />
      ) : clip.mp4 ? (
        <video ref={videoRef} controls autoPlay muted loop playsInline />
      ) : (
        <p className="monitor-miss">
          这段画面不能嵌进来播。
          <a href={clip.href} target="_blank" rel="noreferrer">
            在央视打开
          </a>
        </p>
      )}
      <p>
        公开画面，用来对照这一类事件，不是永联校区此刻的信号。{clip.detail}{' '}
        <a href={clip.href} target="_blank" rel="noreferrer">
          出处
        </a>
      </p>
    </div>
  )
}

function Person() {
  return (
    <svg className="person-icon" viewBox="0 0 20 32" aria-hidden>
      <circle cx="10" cy="5.5" r="3.4" />
      <path d="M5 13c1.6-2.4 8.4-2.4 10 0l1.6 8h-3.2l-.8 8H7.4l-.8-8H3.4z" />
    </svg>
  )
}
