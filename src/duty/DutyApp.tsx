import { useEffect, useMemo, useRef, useState } from 'react'
import {
  campusFacts,
  defaultRules,
  ruleLabel,
  schoolCameras,
  schoolScenes,
  schoolView,
  staff,
  type CameraDef,
  type Rules,
  type SceneDef,
} from './model'
import { RealMap } from './RealMap'

type TaskStatus = '待处理' | '已派单' | '已处理'

interface Task {
  id: string
  sceneId: string
  cameraId: string
  title: string
  detail: string
  status: TaskStatus
  assignee: string
  at: number
  note: string
}

interface Watch {
  token: string
  sceneId: string
  elapsed: number
  phase: 'watching' | 'alerted' | 'ignored'
}

const RULE_STORE = 'yonglian-duty-rules'

function loadRules(): Rules {
  try {
    const raw = localStorage.getItem(RULE_STORE)
    if (!raw) return defaultRules
    const saved = JSON.parse(raw) as Partial<Rules>
    return {
      away: saved.away ?? defaultRules.away,
      phone: saved.phone ?? defaultRules.phone,
      missing: saved.missing ?? defaultRules.missing,
    }
  } catch {
    return defaultRules
  }
}

export function DutyApp() {
  const [rules, setRules] = useState<Rules>(loadRules)
  const [shiftMin, setShiftMin] = useState(13)
  const [ignored, setIgnored] = useState(1)
  const [tasks, setTasks] = useState<Task[]>([])
  const [watch, setWatch] = useState<Watch | null>(null)
  const [selectedCam, setSelectedCam] = useState('g1')
  const [panel, setPanel] = useState<null | 'campus' | 'rules' | 'handover' | 'need'>(null)
  const [assignee, setAssignee] = useState(staff.find((person) => person.id === 's5')?.name ?? staff[0].name)
  const [stall, setStall] = useState(false)
  const [needText, setNeedText] = useState('')
  const [needs, setNeeds] = useState<string[]>([])
  const finished = useRef(new Set<string>())

  const cameras = schoolCameras
  const scenes = schoolScenes
  const scene = scenes.find((s) => s.id === watch?.sceneId) ?? null
  const openTasks = tasks.filter((t) => t.status !== '已处理')
  const activeCamera =
    cameras.find((c) => c.id === (scene?.cameraId ?? selectedCam)) ?? cameras[0]

  useEffect(() => {
    localStorage.setItem(RULE_STORE, JSON.stringify(rules))
  }, [rules])

  useEffect(() => {
    const timer = window.setInterval(() => {
      setShiftMin((n) => n + 1)
      setWatch((current) =>
        current && current.phase === 'watching'
          ? { ...current, elapsed: current.elapsed + 1 }
          : current,
      )
    }, 1000)
    return () => window.clearInterval(timer)
  }, [])

  useEffect(() => {
    if (!watch || watch.phase !== 'watching') return
    const currentScene = schoolScenes.find((s) => s.id === watch.sceneId)
    if (!currentScene) return
    const limit = currentScene.shouldAlert ? rules[currentScene.ruleKey] : currentScene.wait
    if (watch.elapsed < limit || finished.current.has(watch.token)) return
    finished.current.add(watch.token)
    if (currentScene.shouldAlert) {
      setTasks((prev) => [
        {
          id: `T${watch.token}`,
          sceneId: currentScene.id,
          cameraId: currentScene.cameraId,
          title: currentScene.taskTitle,
          detail: currentScene.taskDetail,
          status: '待处理',
          assignee: '',
          at: 0,
          note: '',
        },
        ...prev,
      ])
      setWatch((current) =>
        current?.token === watch.token ? { ...current, phase: 'alerted' } : current,
      )
      return
    }
    setIgnored((count) => count + 1)
    setWatch((current) =>
      current?.token === watch.token ? { ...current, phase: 'ignored' } : current,
    )
  }, [watch, rules])

  useEffect(() => {
    if (!stall) return
    const timer = window.setInterval(() => {
      setTasks((prev) =>
        prev.map((t) =>
          t.status === '已派单' && !t.note.includes('还没人到')
            ? { ...t, note: `已派给${t.assignee}，超时还没人到，已提醒主管蒋涛` }
            : t,
        ),
      )
    }, 4000)
    return () => window.clearInterval(timer)
  }, [stall])

  const groups = useMemo(() => {
    const map = new Map<string, SceneDef[]>()
    scenes.forEach((item) => {
      map.set(item.group, [...(map.get(item.group) ?? []), item])
    })
    return [...map.entries()]
  }, [scenes])

  const start = (item: SceneDef) => {
    setSelectedCam(item.cameraId)
    setWatch({ token: `${item.id}-${Date.now()}`, sceneId: item.id, elapsed: 0, phase: 'watching' })
    setPanel(null)
  }

  const dispatch = (id: string) => {
    setTasks((prev) =>
      prev.map((t) => (t.id === id ? { ...t, status: '已派单', assignee, at: shiftMin } : t)),
    )
  }

  const finish = (id: string) => {
    setTasks((prev) =>
      prev.map((t) => (t.id === id ? { ...t, status: '已处理', note: t.note || '现场已处理' } : t)),
    )
  }

  const handover = () => {
    setTasks((prev) => prev.filter((t) => t.status !== '已处理'))
    setShiftMin(0)
    setPanel(null)
  }

  const limit = scene ? (scene.shouldAlert ? rules[scene.ruleKey] : scene.wait) : 0
  const remain = scene && watch ? Math.max(limit - watch.elapsed, 0) : 0

  return (
    <div className="duty">
      <header className="duty-top">
        <div className="duty-title">
          <strong>校门保安值班台</strong>
          <span>南丰小学永联校区 · 接现有摄像头</span>
        </div>
        <div className="duty-stats">
          <b>{cameras.length}</b> 路在看
          <b className={openTasks.length ? 'hot' : ''}>{openTasks.length}</b> 件要你处理
          <b>{ignored}</b> 次路过，没打扰你
          <span>已值班 {shiftMin} 分钟</span>
        </div>
        <div className="duty-actions">
          <button type="button" onClick={() => setPanel('campus')}>
            校园概况
          </button>
          <button type="button" onClick={() => setPanel('handover')}>
            交接班
          </button>
          <button type="button" onClick={() => setPanel('rules')}>
            怎么判断的
          </button>
          <button type="button" className="solid" onClick={() => setPanel('need')}>
            聊需求
          </button>
        </div>
      </header>

      <div className="duty-body">
        <aside className="sim">
          <h3>现场模拟</h3>
          <p>点一下，相当于这件事真的发生在监控里。</p>
          {groups.map(([name, items]) => (
            <div key={name}>
              <div className="sim-group">{name}</div>
              {items.map((item) => (
                <button
                  key={item.id}
                  type="button"
                  className={watch?.sceneId === item.id ? 'on' : ''}
                  onClick={() => start(item)}
                >
                  {item.label}
                </button>
              ))}
            </div>
          ))}
          <label className="stall">
            <input
              type="checkbox"
              checked={stall}
              onChange={(e) => setStall(e.target.checked)}
            />
            派了单，没人去处理
          </label>
        </aside>

        <section className="stage">
          <RealMap
            cameras={cameras}
            landmarks={[]}
            activeId={activeCamera.id}
            alertIds={openTasks.map((t) => t.cameraId)}
            view={schoolView}
            onPick={(id) => {
              setSelectedCam(id)
              setWatch(null)
            }}
          />

          {scene && watch ? (
            <div className="viewer">
              <div className="viewer-bar">
                <span>
                  {activeCamera.name} · {scene.seeing}
                </span>
                <div>
                  <button type="button" onClick={() => setPanel('rules')}>
                    看它在比什么
                  </button>
                  <button type="button" onClick={() => setWatch(null)}>
                    关
                  </button>
                </div>
              </div>
              <ScenePicture camera={activeCamera} scene={scene} phase={watch.phase} />
              <div className="viewer-cap">
                {watch.phase === 'watching' && scene.shouldAlert
                  ? `${scene.seeing}。已观察 ${watch.elapsed} 分钟，满 ${limit} 分钟才报给你。`
                  : null}
                {watch.phase === 'watching' && !scene.shouldAlert
                  ? `${scene.seeing}。再看 ${remain} 分钟确认要不要打扰你。`
                  : null}
                {watch.phase === 'alerted' ? '时间到了，这件事已经放到右边，等你处理。' : null}
                {watch.phase === 'ignored' ? `不报。${scene.quietReason}。` : null}
              </div>
            </div>
          ) : null}

          {watch?.phase === 'watching' ? (
            <div className="ticker">
              已在 {activeCamera.name}。{scene?.seeing}。再等 {remain} 分钟看它报不报。
            </div>
          ) : null}
        </section>

        <aside className={`inbox ${openTasks.length ? 'busy' : ''}`}>
          <h3>要你处理</h3>
          {openTasks.length === 0 ? (
            <div className="inbox-empty">
              <strong>现在没有要你看的</strong>
              <p>画面都在旁边盯着，有事才会出现在这里。</p>
            </div>
          ) : (
            openTasks.map((task) => (
              <article key={task.id} className="task">
                <div className="task-top">
                  <strong>{task.title}</strong>
                  <span>{task.status}</span>
                </div>
                <p>{task.detail}</p>
                {task.note ? <p className="warn-line">{task.note}</p> : null}
                {task.status === '待处理' ? (
                  <div className="task-ops">
                    <select value={assignee} onChange={(e) => setAssignee(e.target.value)}>
                      {staff.map((s) => (
                        <option key={s.id}>
                          {s.name}
                        </option>
                      ))}
                    </select>
                    <button type="button" onClick={() => dispatch(task.id)}>
                      派给{assignee}
                    </button>
                    <button type="button" className="done" onClick={() => finish(task.id)}>
                      我已经处理了
                    </button>
                  </div>
                ) : (
                  <div className="task-ops">
                    <span>已派给 {task.assignee}</span>
                    <button type="button" className="done" onClick={() => finish(task.id)}>
                      现场处理完了
                    </button>
                  </div>
                )}
              </article>
            ))
          )}
        </aside>
      </div>

      <footer className="film">
        {cameras.map((cam, index) => {
          const watchingThis = scene?.cameraId === cam.id && watch?.phase === 'watching'
          const needLook = openTasks.some((t) => t.cameraId === cam.id)
          return (
            <button
              key={cam.id}
              type="button"
              className={`thumb ${activeCamera.id === cam.id ? 'on' : ''} ${needLook ? 'alert' : ''}`}
              onClick={() => {
                setSelectedCam(cam.id)
              }}
            >
              <ScenePicture camera={cam} scene={watchingThis ? scene : null} phase={watchingThis ? watch?.phase ?? 'watching' : 'idle'} mini />
              <em>
                {index + 1} {cam.name}
                {watchingThis ? ` · 观察 ${watch?.elapsed}/${limit} 分钟` : ''}
                {needLook ? ' · 要你看' : ''}
              </em>
            </button>
          )
        })}
      </footer>

      {panel ? (
        <div className="mask" onClick={() => setPanel(null)}>
          <div className={`dialog ${panel === 'campus' ? 'wide' : ''}`} onClick={(e) => e.stopPropagation()}>
            {panel === 'campus' ? (
              <>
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
              </>
            ) : null}
            {panel === 'rules' ? (
              <>
                <h3>怎么判断该不该叫你</h3>
                <p>时间按演示走：1 秒当作 1 分钟。没到时间、或明显是路过，就不进右侧。</p>
                {(Object.keys(rules) as (keyof Rules)[]).map((key) => (
                  <label key={key} className="rule">
                    <span>
                      {ruleLabel(key)}：{rules[key]} 分钟
                    </span>
                    <input
                      type="range"
                      min={1}
                      max={key === 'missing' ? 15 : 8}
                      value={rules[key]}
                      onChange={(e) =>
                        setRules((prev) => ({ ...prev, [key]: Number(e.target.value) }))
                      }
                    />
                  </label>
                ))}
              </>
            ) : null}
            {panel === 'handover' ? (
              <>
                <h3>交接班</h3>
                <p>本班已值班 {shiftMin} 分钟，放过 {ignored} 件不该报的，还剩 {openTasks.length} 件没处理完。</p>
                <p>交接后，已处理的单清掉，没处理完的留给下一班。</p>
                <button type="button" className="solid" onClick={handover}>
                  交给下一班
                </button>
              </>
            ) : null}
            {panel === 'need' ? (
              <>
                <h3>现场还缺什么</h3>
                <p>值班时想到的规则或点位，记在这里，方便回去改系统。</p>
                <textarea
                  rows={4}
                  value={needText}
                  placeholder="例如：放学时段离岗超过 1 分钟就报"
                  onChange={(e) => setNeedText(e.target.value)}
                />
                <button
                  type="button"
                  className="solid"
                  onClick={() => {
                    if (!needText.trim()) return
                    setNeeds((prev) => [needText.trim(), ...prev])
                    setNeedText('')
                  }}
                >
                  记下来
                </button>
                <ul>
                  {needs.map((item) => (
                    <li key={item}>{item}</li>
                  ))}
                </ul>
              </>
            ) : null}
            <button type="button" className="close-dialog" onClick={() => setPanel(null)}>
              关闭
            </button>
          </div>
        </div>
      ) : null}
    </div>
  )
}

function ScenePicture({
  camera,
  scene,
  phase,
  mini = false,
}: {
  camera: CameraDef
  scene: SceneDef | null
  phase: Watch['phase'] | 'idle'
  mini?: boolean
}) {
  const show = scene && scene.cameraId === camera.id
  return (
    <div className={`picture ${camera.scene} ${mini ? 'mini' : ''}`}>
      <i className="cam-tag">
        {camera.name}
        {mini ? '' : ' · 模拟画面'}
      </i>
      <span className="floor" />
      {show ? (
        <span className={`person ${scene.shouldAlert && phase !== 'idle' ? scene.ruleKey : 'ok'}`} />
      ) : null}
      {show && scene.shouldAlert && phase === 'alerted' ? <b className="flag">要处理</b> : null}
    </div>
  )
}
