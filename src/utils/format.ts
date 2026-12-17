export function formatTime(iso: string) {
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return iso
  return d.toLocaleString('zh-CN', {
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hour12: false,
  })
}

export function formatDuration(sinceIso: string) {
  const start = new Date(sinceIso).getTime()
  if (Number.isNaN(start)) return '—'
  const mins = Math.max(0, Math.floor((Date.now() - start) / 60000))
  if (mins < 60) return `${mins} 分钟`
  const h = Math.floor(mins / 60)
  const m = mins % 60
  return `${h} 小时 ${m} 分`
}

export function statusClass(status: string) {
  if (['待处置', '待处理', '未到岗', 'missing', '离岗', 'away'].includes(status)) return 'danger'
  if (['处理中', '已确认', '玩手机', 'phone', '乱停车'].includes(status)) return 'warn'
  if (['已闭环', '已解除', 'normal', '在岗正常'].includes(status)) return 'ok'
  return 'muted'
}
