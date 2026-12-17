import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from 'react'
import {
  alertSeed,
  cameraSeed,
  civilityPool,
  postSeed,
  settingsSeed,
  staffSeed,
  ticketSeed,
  type AlertStatus,
  type AppSettings,
  type CivilityTicket,
  type GuardAlert,
  type GuardPost,
  type Staff,
  type TicketStatus,
} from '../data/seed'

const STORAGE_KEY = 'yonglian-ops-v1'

interface ToastItem {
  id: string
  message: string
}

interface PersistedState {
  tickets: CivilityTicket[]
  alerts: GuardAlert[]
  posts: GuardPost[]
  settings: AppSettings
  staff: Staff[]
}

interface AppStoreValue {
  tickets: CivilityTicket[]
  alerts: GuardAlert[]
  posts: GuardPost[]
  cameras: typeof cameraSeed
  staff: Staff[]
  settings: AppSettings
  toasts: ToastItem[]
  selectedTicketId: string | null
  selectedAlertId: string | null
  setSelectedTicketId: (id: string | null) => void
  setSelectedAlertId: (id: string | null) => void
  dismissToast: (id: string) => void
  pushToast: (message: string) => void
  updateSettings: (patch: Partial<AppSettings>) => void
  assignTicket: (id: string, assigneeId: string, note?: string) => void
  updateTicketNote: (id: string, note: string) => void
  closeTicket: (id: string, result: string) => void
  reopenTicket: (id: string) => void
  handleAlert: (id: string, status: AlertStatus, handlerId: string, note: string) => void
  resolveAlert: (id: string, note: string) => void
  resetData: () => void
}

const AppStoreContext = createContext<AppStoreValue | null>(null)

function loadState(): PersistedState {
  try {
    const raw = localStorage.getItem(STORAGE_KEY)
    if (!raw) {
      return {
        tickets: ticketSeed,
        alerts: alertSeed,
        posts: postSeed,
        settings: settingsSeed,
        staff: staffSeed,
      }
    }
    const parsed = JSON.parse(raw) as PersistedState
    return {
      tickets: parsed.tickets ?? ticketSeed,
      alerts: parsed.alerts ?? alertSeed,
      posts: parsed.posts ?? postSeed,
      settings: { ...settingsSeed, ...parsed.settings },
      staff: parsed.staff ?? staffSeed,
    }
  } catch {
    return {
      tickets: ticketSeed,
      alerts: alertSeed,
      posts: postSeed,
      settings: settingsSeed,
      staff: staffSeed,
    }
  }
}

function nowIso() {
  return new Date().toISOString()
}

function ticketNo() {
  const d = new Date()
  const stamp = `${d.getFullYear()}${String(d.getMonth() + 1).padStart(2, '0')}${String(d.getDate()).padStart(2, '0')}`
  const rand = String(Math.floor(Math.random() * 900) + 100)
  return `T-${stamp}-${rand}`
}

function alertNo() {
  const d = new Date()
  const stamp = `${d.getFullYear()}${String(d.getMonth() + 1).padStart(2, '0')}${String(d.getDate()).padStart(2, '0')}`
  const rand = String(Math.floor(Math.random() * 900) + 100)
  return `A-${stamp}-${rand}`
}

export function AppStoreProvider({ children }: { children: ReactNode }) {
  const initial = useMemo(() => loadState(), [])
  const [tickets, setTickets] = useState(initial.tickets)
  const [alerts, setAlerts] = useState(initial.alerts)
  const [posts, setPosts] = useState(initial.posts)
  const [settings, setSettings] = useState(initial.settings)
  const [staff] = useState(initial.staff)
  const [toasts, setToasts] = useState<ToastItem[]>([])
  const [selectedTicketId, setSelectedTicketId] = useState<string | null>(
    initial.tickets.find((t) => t.status !== '已闭环')?.id ?? initial.tickets[0]?.id ?? null,
  )
  const [selectedAlertId, setSelectedAlertId] = useState<string | null>(
    initial.alerts.find((a) => a.status !== '已解除')?.id ?? initial.alerts[0]?.id ?? null,
  )

  useEffect(() => {
    const payload: PersistedState = { tickets, alerts, posts, settings, staff }
    localStorage.setItem(STORAGE_KEY, JSON.stringify(payload))
  }, [tickets, alerts, posts, settings, staff])

  const pushToast = useCallback((message: string) => {
    const id = `${Date.now()}-${Math.random()}`
    setToasts((prev) => [...prev, { id, message }])
    window.setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id))
    }, 4200)
  }, [])

  const dismissToast = useCallback((id: string) => {
    setToasts((prev) => prev.filter((t) => t.id !== id))
  }, [])

  const updateSettings = useCallback((patch: Partial<AppSettings>) => {
    setSettings((prev) => ({ ...prev, ...patch }))
  }, [])

  const assignTicket = useCallback(
    (id: string, assigneeId: string, note = '') => {
      setTickets((prev) =>
        prev.map((t) =>
          t.id === id
            ? {
                ...t,
                assigneeId,
                status: '处理中' as TicketStatus,
                note: note || t.note,
              }
            : t,
        ),
      )
      const person = staff.find((s) => s.id === assigneeId)
      pushToast(`已派单给 ${person?.name ?? '处理人'}，短信/对讲同步中`)
    },
    [pushToast, staff],
  )

  const updateTicketNote = useCallback((id: string, note: string) => {
    setTickets((prev) => prev.map((t) => (t.id === id ? { ...t, note } : t)))
  }, [])

  const closeTicket = useCallback(
    (id: string, result: string) => {
      setTickets((prev) =>
        prev.map((t) =>
          t.id === id
            ? {
                ...t,
                status: '已闭环',
                closeResult: result,
                closedAt: nowIso(),
                note: t.note || result,
              }
            : t,
        ),
      )
      pushToast('工单已闭环，已写入巡查台账')
    },
    [pushToast],
  )

  const reopenTicket = useCallback(
    (id: string) => {
      setTickets((prev) =>
        prev.map((t) =>
          t.id === id
            ? { ...t, status: '待处置', closedAt: null, closeResult: '', assigneeId: null }
            : t,
        ),
      )
      pushToast('工单已重新打开')
    },
    [pushToast],
  )

  const handleAlert = useCallback(
    (id: string, status: AlertStatus, handlerId: string, note: string) => {
      setAlerts((prev) =>
        prev.map((a) => (a.id === id ? { ...a, status, handlerId, note } : a)),
      )
      pushToast(status === '已确认' ? '告警已确认' : '告警已转入处理中')
    },
    [pushToast],
  )

  const resolveAlert = useCallback(
    (id: string, note: string) => {
      setAlerts((prev) => {
        const target = prev.find((a) => a.id === id)
        if (target) {
          setPosts((postsPrev) =>
            postsPrev.map((p) =>
              p.id === target.postId
                ? {
                    ...p,
                    status: 'normal',
                    since: nowIso(),
                    note: '已恢复在岗',
                    confidence: 0.96,
                  }
                : p,
            ),
          )
        }
        return prev.map((a) =>
          a.id === id ? { ...a, status: '已解除', note, resolvedAt: nowIso() } : a,
        )
      })
      pushToast('异常已解除，岗亭状态已恢复')
    },
    [pushToast],
  )

  const resetData = useCallback(() => {
    setTickets(ticketSeed)
    setAlerts(alertSeed)
    setPosts(postSeed)
    setSettings(settingsSeed)
    setSelectedTicketId(ticketSeed.find((t) => t.status !== '已闭环')?.id ?? null)
    setSelectedAlertId(alertSeed.find((a) => a.status !== '已解除')?.id ?? null)
    localStorage.removeItem(STORAGE_KEY)
    pushToast('已恢复初始业务数据')
  }, [pushToast])

  useEffect(() => {
    if (!settings.liveFeed) return

    const timer = window.setInterval(() => {
      setTickets((prev) => {
        const pending = prev.filter((t) => t.status !== '已闭环').length
        if (pending >= 8 || Math.random() > 0.55) return prev

        const sample = civilityPool[Math.floor(Math.random() * civilityPool.length)]
        const confidence = Number((0.86 + Math.random() * 0.1).toFixed(2))
        if (confidence < settings.civilityConfidence) return prev

        const onDutyGuards = staff.filter((s) => s.onDuty && s.role === '安保员')
        const autoAssignee =
          settings.autoDispatch && onDutyGuards.length
            ? onDutyGuards[Math.floor(Math.random() * onDutyGuards.length)].id
            : null

        const ticket: CivilityTicket = {
          id: ticketNo(),
          createdAt: nowIso(),
          ...sample,
          confidence,
          status: autoAssignee ? '处理中' : '待处置',
          assigneeId: autoAssignee,
          note: autoAssignee ? '系统按值班表自动派单' : '',
          closedAt: null,
          closeResult: '',
        }

        setSelectedTicketId(ticket.id)
        pushToast(`新识别：${ticket.type} · ${ticket.location}`)
        return [ticket, ...prev]
      })
    }, 28000)

    return () => window.clearInterval(timer)
  }, [pushToast, settings.autoDispatch, settings.civilityConfidence, settings.liveFeed, staff])

  useEffect(() => {
    if (!settings.liveFeed) return

    const timer = window.setInterval(() => {
      setAlerts((prevAlerts) => {
        const openAlerts = prevAlerts.filter((a) => a.status !== '已解除').length
        if (openAlerts >= 6 || Math.random() > 0.62) return prevAlerts

        const box: { alert: GuardAlert | null } = { alert: null }
        setPosts((prevPosts) => {
          const candidates = prevPosts.filter((p) => p.status === 'normal')
          if (!candidates.length) return prevPosts
          const post = candidates[Math.floor(Math.random() * candidates.length)]
          const behaviors: Array<GuardAlert['behavior']> = ['离岗', '玩手机', '未到岗']
          const behavior = behaviors[Math.floor(Math.random() * behaviors.length)]
          const statusMap = {
            离岗: 'away',
            玩手机: 'phone',
            未到岗: 'missing',
          } as const

          const alertDraft: GuardAlert = {
            id: alertNo(),
            createdAt: nowIso(),
            postId: post.id,
            school: post.school,
            gate: post.gate,
            guardName: post.guardName,
            behavior,
            confidence: Number((0.88 + Math.random() * 0.08).toFixed(2)),
            status: '待处理',
            detail: `${post.gate} 监控检出「${behavior}」，请及时复核。`,
            handlerId: null,
            note: '',
            resolvedAt: null,
          }
          box.alert = alertDraft

          return prevPosts.map((p) =>
            p.id === post.id
              ? {
                  ...p,
                  status: statusMap[behavior],
                  since: nowIso(),
                  confidence: alertDraft.confidence,
                  note: `AI 检出：${behavior}`,
                }
              : p,
          )
        })

        if (!box.alert) return prevAlerts
        const alert = box.alert
        setSelectedAlertId(alert.id)
        pushToast(`岗亭告警：${alert.school} · ${alert.behavior}`)
        return [alert, ...prevAlerts]
      })
    }, 36000)

    return () => window.clearInterval(timer)
  }, [pushToast, settings.liveFeed])

  const value: AppStoreValue = {
    tickets,
    alerts,
    posts,
    cameras: cameraSeed,
    staff,
    settings,
    toasts,
    selectedTicketId,
    selectedAlertId,
    setSelectedTicketId,
    setSelectedAlertId,
    dismissToast,
    pushToast,
    updateSettings,
    assignTicket,
    updateTicketNote,
    closeTicket,
    reopenTicket,
    handleAlert,
    resolveAlert,
    resetData,
  }

  return <AppStoreContext.Provider value={value}>{children}</AppStoreContext.Provider>
}

export function useAppStore() {
  const ctx = useContext(AppStoreContext)
  if (!ctx) throw new Error('useAppStore must be used within AppStoreProvider')
  return ctx
}
