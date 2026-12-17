import { useMemo, useState } from 'react'
import { useAppStore } from '../store/AppStore'
import { formatDuration, formatTime } from '../utils/format'
import type { GuardStatus } from '../data/seed'

const statusLabel: Record<GuardStatus, string> = {
  normal: '在岗正常',
  away: '离岗',
  phone: '玩手机',
  missing: '未到岗',
}

export function Attendance() {
  const {
    posts,
    alerts,
    staff,
    selectedAlertId,
    setSelectedAlertId,
    handleAlert,
    resolveAlert,
  } = useAppStore()

  const [school, setSchool] = useState('全部')
  const [handlerId, setHandlerId] = useState('s5')
  const [note, setNote] = useState('已电话提醒并要求立即返岗')

  const schools = useMemo(
    () => ['全部', ...Array.from(new Set(posts.map((p) => p.school)))],
    [posts],
  )

  const filteredPosts = useMemo(
    () => (school === '全部' ? posts : posts.filter((p) => p.school === school)),
    [posts, school],
  )

  const openAlerts = alerts.filter((a) => a.status !== '已解除')
  const selected =
    alerts.find((a) => a.id === selectedAlertId) ?? openAlerts[0] ?? alerts[0] ?? null

  const handlers = staff.filter((s) => s.onDuty)

  return (
    <div className="stack">
      <section className="panel">
        <div className="panel-head">
          <div>
            <h2>岗亭实时状态</h2>
            <p>基于校门监控的目标检测与行为规则，异常自动生成告警</p>
          </div>
          <select value={school} onChange={(e) => setSchool(e.target.value)}>
            {schools.map((s) => (
              <option key={s}>{s}</option>
            ))}
          </select>
        </div>
        <div className="post-grid">
          {filteredPosts.map((post) => (
            <article key={post.id} className={`post-card ${post.status}`}>
              <div className="post-screen">
                <div className="scan-line" />
                <div className="detect-box">
                  <span>{statusLabel[post.status]}</span>
                  <small>{Math.round(post.confidence * 100)}%</small>
                </div>
                <div className="post-meta">
                  <strong>{post.gate}</strong>
                  <span>{post.cameraName}</span>
                </div>
              </div>
              <div className="post-body">
                <div className="post-body-top">
                  <strong>{post.school}</strong>
                  <span className={`tag ${post.status === 'normal' ? 'ok' : 'danger'}`}>
                    {statusLabel[post.status]}
                  </span>
                </div>
                <p>
                  {post.guardName} · 已持续 {formatDuration(post.since)}
                </p>
                <p className="muted">{post.note}</p>
              </div>
            </article>
          ))}
        </div>
      </section>

      <section className="workspace compact">
        <aside className="list-pane">
          <div className="panel-head tight">
            <div>
              <h2>告警队列</h2>
              <p>先确认，再督促返岗，最后解除</p>
            </div>
          </div>
          <div className="ticket-list">
            {alerts.map((alert) => (
              <button
                key={alert.id}
                type="button"
                className={`ticket-row ${selected?.id === alert.id ? 'active' : ''}`}
                onClick={() => {
                  setSelectedAlertId(alert.id)
                  setNote(alert.note || '已电话提醒并要求立即返岗')
                  setHandlerId(alert.handlerId || 's5')
                }}
              >
                <div className="ticket-row-top">
                  <span
                    className={`tag ${
                      alert.status === '已解除'
                        ? 'ok'
                        : alert.status === '待处理'
                          ? 'danger'
                          : 'warn'
                    }`}
                  >
                    {alert.status}
                  </span>
                  <span className="muted">{formatTime(alert.createdAt)}</span>
                </div>
                <strong>
                  {alert.behavior} · {alert.school}
                </strong>
                <span className="muted">
                  {alert.gate} · {alert.guardName}
                </span>
              </button>
            ))}
          </div>
        </aside>

        <section className="detail-pane">
          {!selected ? (
            <div className="empty large">暂无告警</div>
          ) : (
            <>
              <div className="detail-head">
                <div>
                  <div className="detail-id">{selected.id}</div>
                  <h2>
                    {selected.behavior} · {selected.school} {selected.gate}
                  </h2>
                  <p>
                    {formatTime(selected.createdAt)} · {selected.guardName} · 置信度{' '}
                    {Math.round(selected.confidence * 100)}%
                  </p>
                </div>
                <span
                  className={`tag lg ${
                    selected.status === '已解除'
                      ? 'ok'
                      : selected.status === '待处理'
                        ? 'danger'
                        : 'warn'
                  }`}
                >
                  {selected.status}
                </span>
              </div>

              <div className="detail-grid">
                <div className="panel soft">
                  <h3>告警详情</h3>
                  <dl className="kv">
                    <div>
                      <dt>说明</dt>
                      <dd>{selected.detail}</dd>
                    </div>
                    <div>
                      <dt>关联岗点</dt>
                      <dd>
                        {selected.school} / {selected.gate}
                      </dd>
                    </div>
                    <div>
                      <dt>处理人</dt>
                      <dd>
                        {staff.find((s) => s.id === selected.handlerId)?.name ?? '未指定'}
                      </dd>
                    </div>
                    <div>
                      <dt>备注</dt>
                      <dd>{selected.note || '—'}</dd>
                    </div>
                  </dl>
                </div>

                <div className="panel soft">
                  <h3>处置操作</h3>
                  {selected.status !== '已解除' ? (
                    <>
                      <label className="field">
                        <span>指定处理人</span>
                        <select value={handlerId} onChange={(e) => setHandlerId(e.target.value)}>
                          {handlers.map((s) => (
                            <option key={s.id} value={s.id}>
                              {s.name} · {s.role} · {s.phone}
                            </option>
                          ))}
                        </select>
                      </label>
                      <label className="field">
                        <span>处置备注</span>
                        <textarea
                          rows={3}
                          value={note}
                          onChange={(e) => setNote(e.target.value)}
                          placeholder="记录电话提醒、补位安排等"
                        />
                      </label>
                      <div className="action-row">
                        <button
                          type="button"
                          className="btn ghost"
                          onClick={() => handleAlert(selected.id, '已确认', handlerId, note)}
                        >
                          确认告警
                        </button>
                        <button
                          type="button"
                          className="btn primary"
                          onClick={() => handleAlert(selected.id, '处理中', handlerId, note)}
                        >
                          通知补位/返岗
                        </button>
                        <button
                          type="button"
                          className="btn success"
                          onClick={() => resolveAlert(selected.id, note)}
                        >
                          人员已返岗，解除
                        </button>
                      </div>
                    </>
                  ) : (
                    <dl className="kv">
                      <div>
                        <dt>解除时间</dt>
                        <dd>{selected.resolvedAt ? formatTime(selected.resolvedAt) : '—'}</dd>
                      </div>
                      <div>
                        <dt>处理结果</dt>
                        <dd>{selected.note || '—'}</dd>
                      </div>
                    </dl>
                  )}
                </div>
              </div>
            </>
          )}
        </section>
      </section>
    </div>
  )
}
