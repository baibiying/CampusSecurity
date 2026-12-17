import { useMemo, useState } from 'react'
import { useAppStore } from '../store/AppStore'
import { formatTime } from '../utils/format'

const types = ['全部', '陌生车辆', '张贴广告', '乱停车', '楼道堆物'] as const
const statuses = ['全部', '待处置', '处理中', '已闭环'] as const

export function Patrol() {
  const {
    tickets,
    staff,
    cameras,
    selectedTicketId,
    setSelectedTicketId,
    assignTicket,
    updateTicketNote,
    closeTicket,
    reopenTicket,
  } = useAppStore()

  const [typeFilter, setTypeFilter] = useState<(typeof types)[number]>('全部')
  const [statusFilter, setStatusFilter] = useState<(typeof statuses)[number]>('全部')
  const [keyword, setKeyword] = useState('')
  const [assigneeId, setAssigneeId] = useState('')
  const [closeResult, setCloseResult] = useState('现场已处理并拍照回传')

  const filtered = useMemo(() => {
    return tickets.filter((t) => {
      if (typeFilter !== '全部' && t.type !== typeFilter) return false
      if (statusFilter !== '全部' && t.status !== statusFilter) return false
      if (keyword) {
        const q = keyword.trim()
        return (
          t.id.includes(q) ||
          t.location.includes(q) ||
          t.type.includes(q) ||
          t.cameraName.includes(q)
        )
      }
      return true
    })
  }, [tickets, typeFilter, statusFilter, keyword])

  const selected = tickets.find((t) => t.id === selectedTicketId) ?? filtered[0] ?? null
  const assignee = staff.find((s) => s.id === selected?.assigneeId)
  const dutyStaff = staff.filter((s) => s.onDuty)

  return (
    <div className="workspace">
      <aside className="list-pane">
        <div className="filters">
          <input
            value={keyword}
            onChange={(e) => setKeyword(e.target.value)}
            placeholder="搜索单号 / 地点 / 类型"
          />
          <select
            value={typeFilter}
            onChange={(e) => setTypeFilter(e.target.value as (typeof types)[number])}
          >
            {types.map((t) => (
              <option key={t}>{t}</option>
            ))}
          </select>
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value as (typeof statuses)[number])}
          >
            {statuses.map((s) => (
              <option key={s}>{s}</option>
            ))}
          </select>
        </div>

        <div className="ticket-list">
          {filtered.map((ticket) => (
            <button
              key={ticket.id}
              type="button"
              className={`ticket-row ${selected?.id === ticket.id ? 'active' : ''}`}
              onClick={() => setSelectedTicketId(ticket.id)}
            >
              <div className="ticket-row-top">
                <span
                  className={`tag ${
                    ticket.status === '待处置'
                      ? 'danger'
                      : ticket.status === '处理中'
                        ? 'warn'
                        : 'ok'
                  }`}
                >
                  {ticket.status}
                </span>
                <span className="muted">{formatTime(ticket.createdAt)}</span>
              </div>
              <strong>
                {ticket.type} · {ticket.location}
              </strong>
              <span className="muted">
                {ticket.id} · {Math.round(ticket.confidence * 100)}%
              </span>
            </button>
          ))}
          {filtered.length === 0 ? <div className="empty">没有匹配工单</div> : null}
        </div>
      </aside>

      <section className="detail-pane">
        {!selected ? (
          <div className="empty large">选择左侧工单开始处置</div>
        ) : (
          <>
            <div className="detail-head">
              <div>
                <div className="detail-id">{selected.id}</div>
                <h2>
                  {selected.type} · {selected.location}
                </h2>
                <p>
                  {formatTime(selected.createdAt)} · 摄像头 {selected.cameraName} · 置信度{' '}
                  {Math.round(selected.confidence * 100)}%
                </p>
              </div>
              <span
                className={`tag lg ${
                  selected.status === '待处置'
                    ? 'danger'
                    : selected.status === '处理中'
                      ? 'warn'
                      : 'ok'
                }`}
              >
                {selected.status}
              </span>
            </div>

            <div className="detail-grid">
              <div className="panel soft">
                <h3>AI 证据</h3>
                <div className={`evidence-shot type-${selected.type}`}>
                  <span>{selected.type}</span>
                  <small>{selected.evidence}</small>
                </div>
                <dl className="kv">
                  <div>
                    <dt>事件说明</dt>
                    <dd>{selected.detail}</dd>
                  </div>
                  <div>
                    <dt>监控点</dt>
                    <dd>
                      {selected.cameraName}
                      {cameras.find((c) => c.id === selected.cameraId)?.online === false
                        ? '（当前离线，以历史帧为准）'
                        : '（在线）'}
                    </dd>
                  </div>
                  <div>
                    <dt>责任人</dt>
                    <dd>{assignee ? `${assignee.name} · ${assignee.phone}` : '未派单'}</dd>
                  </div>
                </dl>
              </div>

              <div className="panel soft">
                <h3>处置操作</h3>
                {selected.status !== '已闭环' ? (
                  <>
                    <label className="field">
                      <span>派给在勤人员</span>
                      <select
                        value={assigneeId || selected.assigneeId || ''}
                        onChange={(e) => setAssigneeId(e.target.value)}
                      >
                        <option value="">请选择</option>
                        {dutyStaff.map((s) => (
                          <option key={s.id} value={s.id}>
                            {s.name} · {s.role} · {s.area}
                          </option>
                        ))}
                      </select>
                    </label>
                    <label className="field">
                      <span>过程备注</span>
                      <textarea
                        rows={3}
                        value={selected.note}
                        onChange={(e) => updateTicketNote(selected.id, e.target.value)}
                        placeholder="例如：已联系车主 / 已通知业主清理"
                      />
                    </label>
                    <div className="action-row">
                      <button
                        type="button"
                        className="btn primary"
                        disabled={!(assigneeId || selected.assigneeId)}
                        onClick={() =>
                          assignTicket(selected.id, assigneeId || selected.assigneeId || '')
                        }
                      >
                        确认派单
                      </button>
                    </div>
                    <label className="field">
                      <span>闭环结果</span>
                      <input
                        value={closeResult}
                        onChange={(e) => setCloseResult(e.target.value)}
                        placeholder="填写现场处理结果"
                      />
                    </label>
                    <div className="action-row">
                      <button
                        type="button"
                        className="btn success"
                        onClick={() => closeTicket(selected.id, closeResult)}
                      >
                        完成并闭环
                      </button>
                    </div>
                  </>
                ) : (
                  <>
                    <dl className="kv">
                      <div>
                        <dt>闭环时间</dt>
                        <dd>{selected.closedAt ? formatTime(selected.closedAt) : '—'}</dd>
                      </div>
                      <div>
                        <dt>闭环结果</dt>
                        <dd>{selected.closeResult || selected.note || '—'}</dd>
                      </div>
                    </dl>
                    <div className="action-row">
                      <button
                        type="button"
                        className="btn ghost"
                        onClick={() => reopenTicket(selected.id)}
                      >
                        重新打开工单
                      </button>
                    </div>
                  </>
                )}
              </div>
            </div>
          </>
        )}
      </section>
    </div>
  )
}
