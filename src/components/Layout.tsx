import { NavLink, Outlet } from 'react-router-dom'
import {
  Camera,
  LayoutDashboard,
  ScanEye,
  Settings2,
  Shield,
  X,
} from 'lucide-react'
import { useAppStore } from '../store/AppStore'

export function Layout() {
  const { tickets, alerts, toasts, dismissToast, settings } = useAppStore()
  const openTickets = tickets.filter((t) => t.status !== '已闭环').length
  const openAlerts = alerts.filter((a) => a.status !== '已解除').length

  return (
    <div className="ops-shell">
      <aside className="ops-sider">
        <div className="ops-brand">
          <div className="ops-brand-mark">
            <Shield size={18} />
          </div>
          <div>
            <strong>永联智巡</strong>
            <span>社区安防运营台</span>
          </div>
        </div>

        <nav className="ops-nav">
          <NavLink to="/" end>
            <LayoutDashboard size={16} />
            工作台
          </NavLink>
          <NavLink to="/patrol">
            <Camera size={16} />
            文明巡查工单
            {openTickets > 0 ? <em>{openTickets}</em> : null}
          </NavLink>
          <NavLink to="/attendance">
            <ScanEye size={16} />
            岗亭在岗告警
            {openAlerts > 0 ? <em>{openAlerts}</em> : null}
          </NavLink>
          <NavLink to="/settings">
            <Settings2 size={16} />
            规则与值班
          </NavLink>
        </nav>

        <div className="ops-sider-foot">
          <div className={`feed-pill ${settings.liveFeed ? 'on' : ''}`}>
            <span className="live-dot" />
            {settings.liveFeed ? 'AI 实时接入中' : '实时接入已关闭'}
          </div>
          <p>值班账号：物业中控 · 蒋涛</p>
        </div>
      </aside>

      <div className="ops-main">
        <header className="ops-top">
          <div>
            <h1>永联村社区服务 AI 巡检系统</h1>
            <p>接入现有监控 · 事件派单 · 岗亭异常处置</p>
          </div>
          <div className="ops-top-meta">
            <span>待办工单 {openTickets}</span>
            <span>未解除告警 {openAlerts}</span>
          </div>
        </header>
        <div className="ops-content">
          <Outlet />
        </div>
      </div>

      <div className="toast-stack">
        {toasts.map((toast) => (
          <div className="toast" key={toast.id}>
            <span>{toast.message}</span>
            <button type="button" onClick={() => dismissToast(toast.id)} aria-label="关闭">
              <X size={14} />
            </button>
          </div>
        ))}
      </div>
    </div>
  )
}
