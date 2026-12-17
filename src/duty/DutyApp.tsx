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
  demoFireCamera,
  type GuardBehavior,
  type IncidentKind,
} from './model'
import {
  alertNotice,
  defaultThresholds,
  incidentHandling,
  ingestFrames,
  notifyOptions,
  type AlertGrade,
  type AlertThresholds,
  type ArmedWatch,
  type CameraFrame,
  type Handling,
  type LiveIncident,
  type NotifyTargets,
} from './live'
import {
  CROWD_CAMERA_IDS,
  GUARD_CAMERA_IDS,
  LIVE_CAMERA_IDS,
  fetchCrowdStatus,
  isLiveCamera,
  liveFrameUrl,
  liveStreamUrl,
  pushThresholds,
  setScenario,
  statusHit,
  statusIncident,
  thresholdsFromStatus,
  type CrowdScenario,
  type CrowdStatus,
  type FireScenario,
  type GuardScenario,
  type LiveCameraId,
} from './api'
import { monitorFootage, placeFeeds } from './footage'
import { monthTypeLabel, roleLabel, type ViewRole } from './month'
import { MonthPage } from './MonthPage'
import { Login } from './Login'
import { EventGlyph, RealMap } from './RealMap'

type StatKind = 'all' | Handling | '已解决'

interface ResolvedIncident {
  id: string
  cameraId: string
  name: string
  kind: IncidentKind
  guard?: GuardBehavior
  grade: AlertGrade
  confidence: number
  startedAt: number
  resolvedAt: number
}

export function DutyApp() {
  const [armed, setArmed] = useState<ArmedWatch[]>([])
  const [seq, setSeq] = useState(1)
  const [selectedCam, setSelectedCam] = useState('teach-south')
  const [panel, setPanel] = useState<null | 'campus' | 'threshold' | { stat: StatKind }>(null)
  const [view, setView] = useState<'map' | 'month'>('map')
  const [role, setRole] = useState<ViewRole | null>(null)
  const [thresholds, setThresholds] = useState<AlertThresholds>(defaultThresholds)
  const [monitor, setMonitor] = useState<LiveIncident | null>(null)
  const [feedId, setFeedId] = useState<string | null>(null)
  const [draft, setDraft] = useState<{ kind: IncidentKind; guard?: GuardBehavior; placeId: string | null } | null>(null)
  const [filmOpen, setFilmOpen] = useState(true)
  /** 实时视频点位（field-east / gym-east / teach-east / gate-south / fire-sample）的算法后端最新状态 */
  const [liveStatus, setLiveStatus] = useState<Partial<Record<LiveCameraId, CrowdStatus>>>({})
  const thresholdsSynced = useRef(false)
  const pushTimer = useRef<number | null>(null)
  /** 已同步给后端的演示模式（人员密集 normal/crush，安保 normal/absent/phone，火情 normal/east/south/west/north），未变化不重复 PUT */
  const scenarioRef = useRef<Partial<Record<LiveCameraId, CrowdScenario | GuardScenario | FireScenario>>>({})
  const [resolvedList, setResolvedList] = useState<ResolvedIncident[]>([])
  const armedRef = useRef(armed)
  armedRef.current = armed

  useEffect(() => {
    const timer = window.setInterval(() => setSeq((current) => current + 1), 800)
    return () => window.clearInterval(timer)
  }, [])

  // 轮询后端：/status 会驱动后台逐帧分析（首次访问自动启动），返回等级/置信度/人数/通知对象
  useEffect(() => {
    let cancelled = false
    const controller = new AbortController()
    // 教学楼中庭点位仅在有人员密集模拟事件时启用，平时不占推理资源
    const teachActive = armed.some((watch) => watch.kind === 'crush' && watch.cameraId.startsWith('teach-'))
    const pollIds = LIVE_CAMERA_IDS.filter((id) => id !== 'teach-east' || teachActive)
    const poll = async () => {
      const pairs = await Promise.all(
        pollIds.map(async (id) => [id, await fetchCrowdStatus(id, controller.signal)] as const),
      )
      if (cancelled) return
      const updates = pairs.filter((pair): pair is readonly [LiveCameraId, CrowdStatus] => pair[1] !== null)
      if (!updates.length) return
      setLiveStatus((prev) => {
        const next = { ...prev }
        for (const [id, status] of updates) next[id] = status
        return next
      })
    }
    void poll()
    const timer = window.setInterval(() => void poll(), 800)
    return () => {
      cancelled = true
      window.clearInterval(timer)
      controller.abort()
    }
  }, [armed])

  // 模拟识别事件选了人员踩踏：让对应地点的实时点位随机切到该地点的密集视频（crush）；
  // 操场西看台(field-east) -> playground 视频，体育馆(gym-east) -> gym 视频，教学楼中庭(teach-east) -> crowd_1 / crowd_2
  // 其它地点没有独立演示视频时，退回操场西看台这一路播放 playground 视频
  useEffect(() => {
    const crushWatch = [...armed].reverse().find((watch) => watch.kind === 'crush')
    for (const id of CROWD_CAMERA_IDS) {
      const place = id.split('-')[0]
      const mode: CrowdScenario = crushWatch && (place === crushWatch.cameraId.split('-')[0]
        || (place === 'field' && !['gym', 'teach', 'field'].includes(crushWatch.cameraId.split('-')[0])))
        ? 'crush'
        : 'normal'
      if (scenarioRef.current[id] === mode) continue
      scenarioRef.current[id] = mode
      void setScenario(id, mode)
    }
  }, [armed])

  // 模拟识别事件选了纵火：按所选方位（东/南/西/北）让火情演示点位切到对应视频并带模型标注
  useEffect(() => {
    const fireWatch = [...armed].reverse().find((item) => item.kind === 'fire')
    const camera = fireWatch ? campusCameras.find((item) => item.id === fireWatch.cameraId) : undefined
    const mode: FireScenario = camera ? camera.facing : 'normal'
    if (scenarioRef.current['fire-sample'] === mode) return
    scenarioRef.current['fire-sample'] = mode
    void setScenario('fire-sample', mode)
  }, [armed])

  // 模拟识别事件选了安保异常：切换后端的安保演示视频（absent 不在岗 / phone 玩手机）；未选时保持 normal 在岗
  useEffect(() => {
    for (const id of GUARD_CAMERA_IDS) {
      const watch = [...armed].reverse().find((item) => item.kind === 'guard' && item.cameraId === id)
        ?? [...armed].reverse().find((item) => item.kind === 'guard')
      const mode: GuardScenario = watch?.guard === 'phone' ? 'phone' : watch?.guard === 'absent' ? 'absent' : 'normal'
      if (scenarioRef.current[id] === mode) continue
      scenarioRef.current[id] = mode
      void setScenario(id, mode)
    }
  }, [armed])

  // 首次拿到后端状态时，用后端的阈值/通知对象初始化前端滑块（两边显示一致）
  useEffect(() => {
    if (thresholdsSynced.current) return
    const first = ([liveStatus['fire-sample'], ...LIVE_CAMERA_IDS.map((id) => liveStatus[id])]
      .find((item): item is CrowdStatus => Boolean(item)))
    if (!first) return
    thresholdsSynced.current = true
    setThresholds((current) => thresholdsFromStatus(first, current))
  }, [liveStatus])

  useEffect(
    () => () => {
      if (pushTimer.current) window.clearTimeout(pushTimer.current)
    },
    [],
  )
  // 前端改阈值/通知对象：立即更新界面，稍后写回后端缓存（下一帧生效）
  const changeThresholds = (next: AlertThresholds) => {
    setThresholds(next)
    if (pushTimer.current) window.clearTimeout(pushTimer.current)
    pushTimer.current = window.setTimeout(() => {
      for (const id of LIVE_CAMERA_IDS) void pushThresholds(id, next)
    }, 300)
  }

  const { frames, incidents } = useMemo(() => {
    const allCameras = [...campusCameras, demoFireCamera]
    const simulated = ingestFrames(armed, seq, allCameras, Date.now(), thresholds)
    const backendKindFor = (cameraId: string): IncidentKind | null => {
      if (cameraId === 'fire-sample') return 'fire'
      if ((GUARD_CAMERA_IDS as readonly string[]).includes(cameraId)) return 'guard'
      if ((CROWD_CAMERA_IDS as readonly string[]).includes(cameraId)) return 'crush'
      return null
    }
    const fireWatch = [...armed].reverse().find((item) => item.kind === 'fire')
    const guardWatch = [...armed].reverse().find((item) => item.kind === 'guard')
    const crushWatch = [...armed].reverse().find((item) => item.kind === 'crush')
    // 某个后端点位的实时预警是否对应当前前端选中的模拟事件
    const liveKindOf = (cameraId: string): IncidentKind | null => {
      const backendKind = backendKindFor(cameraId)
      if (!backendKind) return null
      const status = liveStatus[cameraId as LiveCameraId]
      const hit = statusHit(status)
      if (!status || !hit || hit.kind !== backendKind) return null
      if (backendKind === 'fire') return fireWatch ? 'fire' : null
      if (backendKind === 'guard') return guardWatch?.cameraId === cameraId ? 'guard' : null
      return crushWatch?.cameraId === cameraId ? 'crush' : null
    }
    // 被后端实时预警接管的模拟事件（对应摄像头 id + kind），避免同一事件出现两条
    const delegated = new Set<string>()
    if (liveKindOf('fire-sample') && fireWatch) delegated.add(`${fireWatch.cameraId}-fire`)
    if (liveKindOf('gate-south') && guardWatch) delegated.add(`${guardWatch.cameraId}-guard`)
    for (const id of CROWD_CAMERA_IDS) {
      if (liveKindOf(id) && crushWatch) delegated.add(`${crushWatch.cameraId}-crush`)
    }
    const outFrames: CameraFrame[] = []
    const outIncidents: LiveIncident[] = []
    for (const camera of allCameras) {
      const cameraId = camera.id
      const simFrame = simulated.frames.find((frame) => frame.cameraId === cameraId)
      const simIncident = simulated.incidents.find((item) => item.cameraId === cameraId)
      const live = isLiveCamera(cameraId)
      const status = live ? liveStatus[cameraId] : undefined
      const liveKind = liveKindOf(cameraId)
      // 后端负责的同点位同类事件用实时识别结果；其它类型仍用前端模拟事件
      if (simIncident && !delegated.has(`${simIncident.cameraId}-${simIncident.kind}`)) outIncidents.push(simIncident)
      if (live && liveKind && status) {
        const hit = statusHit(status)
        if (hit) {
          const incident = statusIncident(camera, status, hit)
          if (cameraId === 'fire-sample' && fireWatch) {
            const targetCam = campusCameras.find((item) => item.id === fireWatch.cameraId)
            if (targetCam) {
              incident.name = targetCam.name
              incident.lng = targetCam.lng
              incident.lat = targetCam.lat
            }
          }
          outIncidents.push(incident)
        }
      }
      if (!live) {
        if (simFrame) outFrames.push(simFrame)
        continue
      }
      const liveActive = Boolean(liveKind)
      outFrames.push({
        cameraId,
        seq,
        at: status && status.updated_at > 0 ? Math.round(status.updated_at * 1000) : Date.now(),
        recognition: liveActive ? statusHit(status) : (!status && simFrame?.recognition) ? simFrame.recognition : null,
      })
    }
    // 被后端接管、但不在实时点位清单里的模拟点位（如 teach-south 火情）仍需要一帧，避免底部缩略图丢失
    for (const key of delegated) {
      const cameraId = key.slice(0, key.lastIndexOf('-'))
      if (outFrames.some((frame) => frame.cameraId === cameraId)) continue
      const simFrame = simulated.frames.find((frame) => frame.cameraId === cameraId)
      if (simFrame) outFrames.push(simFrame)
    }
    return { frames: outFrames, incidents: outIncidents }
  }, [armed, seq, thresholds, liveStatus])
  const incidentsRef = useRef(incidents)
  incidentsRef.current = incidents

  useEffect(() => {
    setMonitor((current) => (current && incidents.some((item) => item.id === current.id) ? current : null))
  }, [incidents])
  const frameOf = (id: string) => frames.find((frame) => frame.cameraId === id)
  const latest = frames[0]

  const openLive = (cameraId: string) => {
    setMonitor(null)
    setFeedId(cameraId)
  }

  const openFeed = (cameraId: string) => {
    setSelectedCam(cameraId)
    const incident = incidents.find((item) => item.cameraId === cameraId)
    if (incident) {
      setFeedId(null)
      setMonitor(incident)
      return
    }
    if (isLiveCamera(cameraId)) {
      openLive(cameraId)
      return
    }
    setMonitor(null)
    setFeedId(cameraId)
  }

  const openIncident = (incident: LiveIncident) => {
    setSelectedCam(incident.cameraId)
    // 所有事件画面都由 Monitor 统一取对应后端点位的带标注 MJPEG（人员密集/安保/火情）
    setFeedId(null)
    setMonitor(incident)
  }

  /** 点地图上的摄像头圆点：实时视频点位直接打开带识别框的动态画面，其余仅选中 */
  const pickCamera = (cameraId: string) => {
    setSelectedCam(cameraId)
    if (isLiveCamera(cameraId)) openLive(cameraId)
  }

  const toggle = (cameraId: string, kind: IncidentKind, guard?: GuardBehavior) => {
    setSelectedCam(cameraId)
    const watch = armedRef.current.find((item) => item.cameraId === cameraId && item.kind === kind && item.guard === guard)
    if (watch) {
      const live = incidentsRef.current.find((item) => item.cameraId === cameraId && item.kind === kind && item.guard === guard)
      const camera = campusCameras.find((item) => item.id === cameraId)
      const resolvedAt = Date.now()
      setResolvedList((prev) => [
        {
          id: `${cameraId}-${watch.startedAt}-${resolvedAt}`,
          cameraId,
          name: live?.name ?? camera?.name ?? cameraId,
          kind,
          guard,
          grade: live?.grade ?? '轻',
          confidence: live?.confidence ?? 0,
          startedAt: watch.startedAt,
          resolvedAt,
        },
        ...prev,
      ])
    }
    setArmed((prev) => {
      const active = prev.some((item) => item.cameraId === cameraId && item.kind === kind && item.guard === guard)
      if (active) return prev.filter((item) => item.cameraId !== cameraId)
      return [
        ...prev.filter((item) => item.cameraId !== cameraId),
        { cameraId, kind, guard, sinceSeq: seq, startedAt: Date.now() },
      ]
    })
  }

  if (!role) return <Login onLogin={setRole} />

  return (
    <div className={`duty ${filmOpen ? '' : 'film-shut'} ${view === 'month' ? 'show-month' : ''}`}>
      <header className="duty-top">
        <div className="duty-lead">
          <a className="planning-back" href="/camera-planning/index.html">
            <span aria-hidden="true">←</span> 返回选址
          </a>
          <div className="duty-title">
            <strong>校园安防实况</strong>
            <span>南丰小学永联校区 · 监控演示</span>
          </div>
        </div>
        <div className="duty-rest">
        <div className="kind-picks" role="group" aria-label="模拟识别事件">
          <span>模拟识别事件</span>
          {eventKinds.map((item) => {
            const open = draft?.kind === item.kind && draft.guard === item.guard
            const live = armed.some((watch) => watch.kind === item.kind && watch.guard === item.guard)
            return (
              <button
                key={item.label}
                type="button"
                className={open ? 'on' : live ? 'live' : ''}
                aria-label={item.label}
                aria-expanded={open}
                title={item.label}
                onClick={() =>
                  setDraft((current) =>
                    current && current.kind === item.kind && current.guard === item.guard
                      ? null
                      : { kind: item.kind, guard: item.guard, placeId: null },
                  )
                }
              >
                <EventGlyph kind={item.kind} guard={item.guard} />
              </button>
            )
          })}
        </div>
        <div className="duty-stats">
          <span className="stat cams"><b>{campusCameras.length + 1}</b> 路在传（含火情演示）</span>
          {([
            { key: 'all', count: incidents.length, label: '起事件', cls: incidents.length ? 'hot' : '' },
            { key: '待通知', count: incidents.filter((item) => incidentHandling(item.startedAt, item.updatedAt) === '待通知').length, label: '待通知', cls: 'wait' },
            { key: '已通知', count: incidents.filter((item) => incidentHandling(item.startedAt, item.updatedAt) === '已通知').length, label: '已通知', cls: 'told' },
            { key: '处理中', count: incidents.filter((item) => incidentHandling(item.startedAt, item.updatedAt) === '处理中').length, label: '处理中', cls: 'work' },
            { key: '已解决', count: resolvedList.length, label: '已解决', cls: 'done' },
          ] as const).map((item) => {
            const active = typeof panel === 'object' && panel !== null && panel.stat === item.key
            return (
              <button
                key={item.key}
                type="button"
                className={`stat${item.cls ? ` ${item.cls}` : ''}${active ? ' on' : ''}`}
                aria-pressed={active}
                onClick={() => setPanel((current) => (typeof current === 'object' && current !== null && current.stat === item.key ? null : { stat: item.key }))}
              >
                <b className={item.cls || undefined}>{item.count}</b> {item.label}
              </button>
            )
          })}
          <span className="stat frames">已接收 {seq * (campusCameras.length + 1)} 帧</span>
        </div>
        <div className="duty-actions">
          <button type="button" className={view === 'month' ? 'on' : ''} onClick={() => setView((current) => (current === 'month' ? 'map' : 'month'))}>
            月度汇总
          </button>
          <button type="button" onClick={() => setPanel('threshold')}>
            通知门槛
          </button>
          <button type="button" onClick={() => setPanel('campus')}>
            校园概况
          </button>
        </div>
        </div>
        <div className="whoami">
          <span>{roleLabel(role)}</span>
          <button
            type="button"
            onClick={() => {
              setRole(null)
              setPanel(null)
              setDraft(null)
              setView('map')
            }}
          >
            退出
          </button>
        </div>
        {draft ? (
          <div className="sim-picker">
            <p>先选地点，再选东、南、西、北。这一路已经是这件事时，再点一次就结束。</p>
            <div className="place-picks">
              {campusPlaces.map((place) => {
                const cameras = campusCameras.filter((camera) => camera.placeId === place.id)
                const live = cameras.some((camera) => {
                  const watch = armed.find((item) => item.cameraId === camera.id)
                  return watch?.kind === draft.kind && watch.guard === draft.guard
                })
                return (
                  <button
                    key={place.id}
                    type="button"
                    className={`${draft.placeId === place.id ? 'picked' : ''} ${live ? 'live' : ''}`}
                    onClick={() => setDraft({ ...draft, placeId: place.id })}
                  >
                    {place.name}
                  </button>
                )
              })}
            </div>
            {draft.placeId ? (
              <div className="facing-picks">
                {campusCameras
                  .filter((camera) => camera.placeId === draft.placeId)
                  .map((camera) => {
                    const watch = armed.find((item) => item.cameraId === camera.id)
                    const on = watch?.kind === draft.kind && watch.guard === draft.guard
                    const label = eventKinds.find((item) => item.kind === draft.kind && item.guard === draft.guard)?.label
                    return (
                      <button
                        key={camera.id}
                        type="button"
                        className={on ? 'on' : ''}
                        aria-label={on ? `结束 · ${camera.name}${label}` : `${camera.name}${label}`}
                        onClick={() => toggle(camera.id, draft.kind, draft.guard)}
                      >
                        {facingLabel(camera.facing)}
                      </button>
                    )
                  })}
              </div>
            ) : null}
          </div>
        ) : null}
      </header>

      {view === 'month' ? (
        <MonthPage role={role} onBack={() => setView('map')} />
      ) : (
      <>
      <div className="duty-body">
        <section className="stage">
          <RealMap
            cameras={[...campusCameras, demoFireCamera]}
            activeId={selectedCam}
            alertIds={incidents.map((item) => item.cameraId)}
            view={campusView}
            incidents={incidents}
            notify={thresholds.notify}
            tick={seq}
            onPick={pickCamera}
            onOpen={openIncident}
          />
          {monitor || feedId ? null : (
            <div className="ticker">
              最新帧 {latest ? new Date(latest.at).toLocaleTimeString('zh-CN', { hour12: false }) : ''} · 第 {seq} 帧
              {incidents.length
                ? ` · ${incidents.map((item) => `${item.name} ${item.kind === 'guard' ? guardLabel(item.guard) : kindLabel(item.kind)}`).join('、')}`
                : ' · 暂无事件'}
            </div>
          )}
          {monitor ? <Monitor incident={monitor} onClose={() => setMonitor(null)} /> : null}
          {!monitor && feedId && isLiveCamera(feedId) ? (
            <LiveFeed
              cameraId={feedId}
              status={liveStatus[feedId]}
              onClose={() => setFeedId(null)}
            />
          ) : null}
          {!monitor && feedId && !isLiveCamera(feedId) ? (
            <CameraFeed cameraId={feedId} onClose={() => setFeedId(null)} />
          ) : null}
        </section>
      </div>

      <div className={`film-dock ${filmOpen ? '' : 'shut'}`}>
        <button
          type="button"
          className="film-fold"
          aria-expanded={filmOpen}
          aria-label={filmOpen ? '收起监控画面' : '展开监控画面'}
          onClick={() => setFilmOpen((open) => !open)}
        >
          {filmOpen ? '收起' : '展开画面'}
          <i className={filmOpen ? 'down' : 'up'} />
        </button>
        {filmOpen ? (
          <footer className="film">
            {[...campusCameras, demoFireCamera].map((camera) => {
              const hit = frameOf(camera.id)?.recognition
              const live = isLiveCamera(camera.id)
              return (
                <button
                  key={camera.id}
                  type="button"
                  className={`thumb ${selectedCam === camera.id ? 'on' : ''} ${hit ? 'alert' : ''}`}
                  aria-label={`打开${camera.name}监控画面`}
                  onClick={() => openFeed(camera.id)}
                >
                  <div className={`feed-view ${hit?.kind ?? 'calm'}`}>
                    <img
                      src={live ? liveFrameUrl(camera.id, seq) : placeFeeds[camera.placeId].src}
                      alt=""
                      onError={(event) => {
                        // 后端未启动时退回对照画面，避免缩略图裂开
                        const img = event.currentTarget
                        const fallback = placeFeeds[camera.placeId].src
                        if (live && img.getAttribute('src') !== fallback) img.src = fallback
                      }}
                    />
                    <i className="scan" />
                    <b>#{seq}</b>
                  </div>
                  <em>
                    {camera.name}
                    {hit ? <EventGlyph kind={hit.kind} guard={hit.guard} /> : ' · 在传'}
                  </em>
                </button>
              )
            })}
          </footer>
        ) : null}
      </div>
      </>
      )}

      {panel && typeof panel === 'object' ? (
        <StatEventsDialog
          kind={panel.stat}
          incidents={incidents}
          resolved={resolvedList}
          notify={thresholds.notify}
          onInspect={(cameraId) => {
            setPanel(null)
            setView('map')
            openFeed(cameraId)
          }}
          onClose={() => setPanel(null)}
        />
      ) : null}

      {panel === 'threshold' ? (
        <ThresholdDialog thresholds={thresholds} onChange={changeThresholds} onClose={() => setPanel(null)} />
      ) : null}

      {panel === 'campus' ? (
        <div className="mask" onClick={() => setPanel(null)}>
          <div className="dialog wide" onClick={(event) => event.stopPropagation()}>
            <h3>南丰小学永联校区</h3>
            <p>张家港市南丰镇永联路 288 号。2014 年秋新校舍启用，由南丰镇和永联村共同建设。</p>
            <figure className="campus-plan">
              <img src="/campus/yonglian-plan.jpg" alt="南丰小学永联校区总平面" />
              <figcaption>校园总平面</figcaption>
            </figure>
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

function formatTimeOnly(at: number) {
  return new Date(at).toLocaleTimeString('zh-CN', { hour12: false })
}

function gradeTone(grade: AlertGrade) {
  return grade === '重' ? 'heavy' : grade === '中' ? 'mid' : 'light'
}

function StatEventsDialog({
  kind,
  incidents,
  resolved,
  notify,
  onInspect,
  onClose,
}: {
  kind: StatKind
  incidents: LiveIncident[]
  resolved: ResolvedIncident[]
  notify: NotifyTargets
  onInspect: (cameraId: string) => void
  onClose: () => void
}) {
  const isResolved = kind === '已解决'
  const activeRows = isResolved
    ? []
    : [...incidents]
        .filter((item) => kind === 'all' || incidentHandling(item.startedAt, item.updatedAt) === kind)
        .sort((a, b) => b.startedAt - a.startedAt)
  const title = kind === 'all' ? '当前事件' : `${kind}事件`
  const count = isResolved ? resolved.length : activeRows.length

  return (
    <div className="mask" onClick={onClose}>
      <div className="dialog wide stat-dialog" onClick={(event) => event.stopPropagation()}>
        <h3>
          {title}（{count}）
        </h3>
        {isResolved ? (
          <table className="month-table stat-table">
            <thead>
              <tr>
                <th>地点</th>
                <th>事件类型</th>
                <th>事件等级</th>
                <th>置信度</th>
                <th>处理进程</th>
                <th>发生时间</th>
                <th>解决时间</th>
              </tr>
            </thead>
            <tbody>
              {resolved.length ? (
                resolved.map((item) => (
                  <tr key={item.id}>
                    <td>{item.name}</td>
                    <td className="stat-kind">
                      <span>
                        <EventGlyph kind={item.kind} guard={item.guard} />
                        {monthTypeLabel(item)}
                      </span>
                    </td>
                    <td className={gradeTone(item.grade)}>{item.grade}</td>
                    <td>{Math.round(item.confidence * 100)}%</td>
                    <td className="done">已解决</td>
                    <td>{formatTimeOnly(item.startedAt)}</td>
                    <td>{formatTimeOnly(item.resolvedAt)}</td>
                  </tr>
                ))
              ) : (
                <tr>
                  <td className="month-empty" colSpan={7}>
                    当前没有已解决事件。
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        ) : (
          <table className="month-table stat-table">
            <thead>
              <tr>
                <th>地点</th>
                <th>事件类型</th>
                <th>事件等级</th>
                <th>置信度</th>
                <th>处理进程</th>
                <th>发生时间</th>
                <th>操作</th>
              </tr>
            </thead>
            <tbody>
              {activeRows.length ? (
                activeRows.map((item) => {
                  const status = incidentHandling(item.startedAt, item.updatedAt)
                  const tone = status === '待通知' ? 'wait' : status === '已通知' ? 'told' : 'work'
                  const who = alertNotice(item.grade, notify).who
                  const statusText = status === '处理中' ? `${who}处理中` : `${status}${who}`
                  return (
                    <tr key={item.id}>
                      <td>{item.name}</td>
                      <td className="stat-kind">
                        <span>
                          <EventGlyph kind={item.kind} guard={item.guard} />
                          {monthTypeLabel(item)}
                        </span>
                      </td>
                      <td className={gradeTone(item.grade)}>{item.grade}</td>
                      <td>{Math.round(item.confidence * 100)}%</td>
                      <td className={tone}>{statusText}</td>
                      <td>{formatTimeOnly(item.startedAt)}</td>
                      <td>
                        <button type="button" className="row-btn" onClick={() => onInspect(item.cameraId)}>
                          查看画面
                        </button>
                      </td>
                    </tr>
                  )
                })
              ) : (
                <tr>
                  <td className="month-empty" colSpan={7}>
                    {kind === 'all' ? '当前没有事件。' : `当前没有${kind}事件。`}
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        )}
        <button type="button" className="close-dialog" onClick={onClose}>
          关闭
        </button>
      </div>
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

function CameraFeed({ cameraId, onClose }: { cameraId: string; onClose: () => void }) {
  const camera = campusCameras.find((item) => item.id === cameraId)
  const feed = camera ? placeFeeds[camera.placeId] : undefined
  if (!camera || !feed) return null
  return (
    <div className="monitor">
      <header>
        <strong>{camera.name}</strong>
        <button type="button" onClick={onClose}>
          关
        </button>
      </header>
      <img src={feed.src} alt={feed.title} />
      <p>对照用的画面，不是永联校区此刻的信号。{feed.title}。</p>
    </div>
  )
}

function LiveFeed({
  cameraId,
  status,
  onClose,
}: {
  cameraId: LiveCameraId
  status?: CrowdStatus
  onClose: () => void
}) {
  const camera = [...campusCameras, demoFireCamera].find((item) => item.id === cameraId)
  const grade = status?.has_alert ? status.grade : null
  let summary = '实时识别画面加载中…'
  if (status) {
    if (status.type === 'fire') {
      summary = `实时识别画面：火源置信度 ${Math.round((status.confidence ?? 0) * 100)}%，${
        grade ? `${grade}级火情预警` : '当前正常'
      }${status.targets?.length ? ` · 通知${status.targets.join('、')}` : ''}`
    } else if (status.type === 'guard') {
      const behavior = status.behavior && status.behavior !== 'normal' ? (status.guard_label ?? status.behavior) : '在岗'
      summary = `实时识别画面：${behavior}，置信度 ${Math.round((status.confidence ?? 0) * 100)}%，${
        grade ? `${grade}级预警` : '当前正常'
      }${status.targets?.length ? ` · 通知${status.targets.join('、')}` : ''}`
    } else {
      summary = `实时识别画面：${status.count ?? 0} 人，置信度 ${Math.round((status.confidence ?? 0) * 100)}%，${
        grade ? `${grade}级预警` : '当前正常'
      }${status.targets?.length ? ` · 通知${status.targets.join('、')}` : ''}`
    }
  }
  return (
    <div className="monitor">
      <header>
        <strong>{camera?.name ?? cameraId}</strong>
        <button type="button" onClick={onClose}>
          关
        </button>
      </header>
      <img src={liveStreamUrl(cameraId)} alt={`${camera?.name ?? cameraId}实时识别画面`} />
      <p>{summary}</p>
    </div>
  )
}

function Monitor({ incident, onClose }: { incident: LiveIncident; onClose: () => void }) {
  // 所有演示视频都由后端逐帧叠加模型标注（检测框 / 骨架 / 关键点 / 火源框）后以 MJPEG 输出
  let streamId: LiveCameraId = 'field-east'
  let title = ''
  if (incident.kind === 'guard') {
    title = `${incident.name} · ${guardLabel(incident.guard)}`
    streamId = 'gate-south'
  } else if (incident.kind === 'fire') {
    title = `${incident.name} · ${monitorFootage.fire.title}`
    streamId = 'fire-sample'
  } else {
    const place = incident.cameraId.split('-')[0]
    streamId = place === 'gym' ? 'gym-east' : place === 'teach' ? 'teach-east' : 'field-east'
    title = `${incident.name} · ${monitorFootage.crush.title}`
  }
  const clip = monitorFootage[incident.kind]
  return (
    <div className="monitor">
      <header>
        <strong>{title}</strong>
        <button type="button" onClick={onClose}>
          关
        </button>
      </header>
      <img src={liveStreamUrl(streamId)} alt={clip.title} />
      <p>{clip.detail}</p>
    </div>
  )
}
