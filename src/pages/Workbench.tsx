import { Link } from 'react-router-dom'
import { ArrowRight, Camera, ScanEye } from 'lucide-react'
import { useAppStore } from '../store/AppStore'
import { formatTime } from '../utils/format'

export function Workbench() {
  const { tickets, alerts, posts, cameras, staff, setSelectedTicketId, setSelectedAlertId } =
    useAppStore()

  const pendingTickets = tickets.filter((t) => t.status === '待处置')
  const processingTickets = tickets.filter((t) => t.status === '处理中')
  const openAlerts = alerts.filter((a) => a.status !== '已解除')
  const abnormalPosts = posts.filter((p) => p.status !== 'normal')
  const onlineCameras = cameras.filter((c) => c.online).length
  const onDutyStaff = staff.filter((s) => s.onDuty).length

  return (
    <div className="stack">
      <section className="metric-row">
        <div className="metric">
          <span>待处置工单</span>
          <strong>{pendingTickets.length}</strong>
        </div>
        <div className="metric">
          <span>处理中工单</span>
          <strong>{processingTickets.length}</strong>
        </div>
        <div className="metric">
          <span>未解除岗亭告警</span>
          <strong className="danger">{openAlerts.length}</strong>
        </div>
        <div className="metric">
          <span>异常岗点</span>
          <strong className="warn">{abnormalPosts.length}</strong>
        </div>
        <div className="metric">
          <span>在线摄像头</span>
          <strong>
            {onlineCameras}/{cameras.length}
          </strong>
        </div>
        <div className="metric">
          <span>在勤人员</span>
          <strong>{onDutyStaff}</strong>
        </div>
      </section>

      <section className="split-2">
        <div className="panel">
          <div className="panel-head">
            <div>
              <h2>待我处理 · 文明巡查</h2>
              <p>AI 识别后进入工单池，派给在勤安保并闭环</p>
            </div>
            <Link to="/patrol" className="text-link">
              进入工单台 <ArrowRight size={14} />
            </Link>
          </div>
          <div className="queue">
            {pendingTickets.length === 0 && processingTickets.length === 0 ? (
              <div className="empty">暂无待办，系统持续巡检中</div>
            ) : (
              [...pendingTickets, ...processingTickets].slice(0, 6).map((ticket) => (
                <button
                  key={ticket.id}
                  type="button"
                  className="queue-item"
                  onClick={() => {
                    setSelectedTicketId(ticket.id)
                    window.location.hash = ''
                  }}
                >
                  <Link
                    to="/patrol"
                    className="queue-link"
                    onClick={() => setSelectedTicketId(ticket.id)}
                  >
                    <div className="queue-top">
                      <span className={`tag ${ticket.status === '待处置' ? 'danger' : 'warn'}`}>
                        {ticket.status}
                      </span>
                      <span className="muted">{formatTime(ticket.createdAt)}</span>
                    </div>
                    <strong>
                      {ticket.type} · {ticket.location}
                    </strong>
                    <p>
                      <Camera size={13} /> {ticket.cameraName} · 置信度{' '}
                      {Math.round(ticket.confidence * 100)}%
                    </p>
                  </Link>
                </button>
              ))
            )}
          </div>
        </div>

        <div className="panel">
          <div className="panel-head">
            <div>
              <h2>待我处理 · 岗亭告警</h2>
              <p>离岗 / 玩手机 / 未到岗，确认后督促返岗并解除</p>
            </div>
            <Link to="/attendance" className="text-link">
              进入告警台 <ArrowRight size={14} />
            </Link>
          </div>
          <div className="queue">
            {openAlerts.length === 0 ? (
              <div className="empty">当前岗亭均正常</div>
            ) : (
              openAlerts.slice(0, 6).map((alert) => (
                <Link
                  key={alert.id}
                  to="/attendance"
                  className="queue-item queue-link"
                  onClick={() => setSelectedAlertId(alert.id)}
                >
                  <div className="queue-top">
                    <span className={`tag ${alert.status === '待处理' ? 'danger' : 'warn'}`}>
                      {alert.behavior} · {alert.status}
                    </span>
                    <span className="muted">{formatTime(alert.createdAt)}</span>
                  </div>
                  <strong>
                    {alert.school} · {alert.gate}
                  </strong>
                  <p>
                    <ScanEye size={13} /> {alert.guardName} · 置信度{' '}
                    {Math.round(alert.confidence * 100)}%
                  </p>
                </Link>
              ))
            )}
          </div>
        </div>
      </section>

      <section className="panel">
        <div className="panel-head">
          <div>
            <h2>操作指引</h2>
            <p>按真实值班流程使用，状态会保存在本机浏览器</p>
          </div>
        </div>
        <ol className="howto">
          <li>
            打开「文明巡查工单」→ 选中待处置事件 → 选择在勤安保 → 派单 → 填写结果后闭环。
          </li>
          <li>
            打开「岗亭在岗告警」→ 确认异常 → 通知驻点/主管 → 人员返岗后解除告警。
          </li>
          <li>
            在「规则与值班」调整识别阈值、自动派单与实时接入开关。
          </li>
        </ol>
      </section>
    </div>
  )
}
