import { useMemo, useState, type ReactNode } from 'react'
import { Bar, BarChart, CartesianGrid, Cell, Legend, Line, LineChart, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { monthFor, monthGrade, monthScope, monthTypeLabel, roleLabel, type MonthRecord, type ViewRole } from './month'

const monthStatuses = ['待通知', '已通知', '处理中', '已解决'] as const
const monthTypes = ['纵火', '人员踩踏', '不在岗', '玩手机'] as const
const handlers = ['张三', '李四', '王五', '学校安全负责人', '120'] as const

const typeColor: Record<(typeof monthTypes)[number], string> = {
  纵火: '#c4472d',
  人员踩踏: '#c47a12',
  不在岗: '#1f6b45',
  玩手机: '#1d6f9a',
}
const statusColor: Record<(typeof monthStatuses)[number], string> = {
  待通知: '#a15c12',
  已通知: '#1d6f9a',
  处理中: '#1f6b45',
  已解决: '#5d6d64',
}
const handlerColor: Record<(typeof handlers)[number], string> = {
  张三: '#1f6b45',
  李四: '#1d6f9a',
  王五: '#c47a12',
  学校安全负责人: '#0f7a72',
  120: '#c4472d',
}

export function MonthPage({ role, onBack }: { role: ViewRole; onBack: () => void }) {
  const rows = monthFor(role)
  const types = monthTypes
    .map((label) => ({ label, count: rows.filter((item) => monthTypeLabel(item) === label).length }))
    .filter((item) => item.count > 0)
  const statuses = monthStatuses
    .map((label) => ({ label, count: rows.filter((item) => item.status === label).length }))
    .filter((item) => item.count > 0)
  const people =
    role === '学校安全负责人'
      ? handlers
          .map((label) => ({ label, count: rows.filter((item) => item.handler === label).length }))
          .filter((item) => item.count > 0)
      : []
  const curves = hourlyCurves(rows)
  const peak = curvePeak(curves)

  return (
    <section className="month-page">
      <header className="month-head">
        <button type="button" onClick={onBack}>
          返回实况
        </button>
        <div>
          <h2>2026年12月汇总 · {roleLabel(role)}</h2>
          <p>{monthScope(role)}</p>
        </div>
      </header>

      <div className="month-counts">
        <article>
          <b>{rows.length}</b>
          <span>起</span>
        </article>
        {types.map((item) => (
          <article key={item.label} className={countTone(item.label)}>
            <b>{item.count}</b>
            <span>{item.label}</span>
          </article>
        ))}
        {statuses.map((item) => (
          <article key={item.label} className={monthStatusClass(item.label)}>
            <b>{item.count}</b>
            <span>{item.label}</span>
          </article>
        ))}
      </div>

      <div className="month-trend">
        <ChartCard title="每小时事件" tall>
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={curves} margin={{ top: 12, right: 20, left: -8, bottom: 0 }}>
              <CartesianGrid stroke="#e7eeea" vertical={false} />
              <XAxis
                dataKey="label"
                tick={(props) => <HourTick {...props} points={curves} />}
                height={40}
                axisLine={{ stroke: '#e7eeea' }}
                tickLine={false}
                interval={0}
              />
              <YAxis
                allowDecimals={false}
                domain={[0, peak]}
                ticks={Array.from({ length: peak + 1 }, (_, index) => index)}
                tick={{ fill: '#6d7d74', fontSize: 11 }}
                axisLine={false}
                tickLine={false}
                width={32}
              />
              <Tooltip cursor={{ stroke: '#9aaba0', strokeDasharray: '3 3' }} />
              <Legend verticalAlign="bottom" iconType="plainline" wrapperStyle={{ fontSize: 12, paddingTop: 4 }} />
              {seriesTypes(rows).map((label) => (
                <Line
                  key={label}
                  type="monotone"
                  dataKey={label}
                  name={label}
                  stroke={typeColor[label]}
                  strokeWidth={2}
                  dot={eventDot}
                  activeDot={{ r: 5, strokeWidth: 0 }}
                  isAnimationActive={false}
                />
              ))}
            </LineChart>
          </ResponsiveContainer>
        </ChartCard>
      </div>

      <div className="month-charts">
        <ChartCard title="事件类型">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={types} margin={{ top: 8, right: 8, left: -18, bottom: 0 }}>
              <CartesianGrid stroke="#e7eeea" vertical={false} />
              <XAxis dataKey="label" tick={{ fill: '#3d4f45', fontSize: 12 }} axisLine={{ stroke: '#e7eeea' }} tickLine={false} />
              <YAxis allowDecimals={false} tick={{ fill: '#6d7d74', fontSize: 11 }} axisLine={false} tickLine={false} width={32} />
              <Tooltip cursor={{ fill: '#f4f7f4' }} />
              <Bar dataKey="count" name="起数" maxBarSize={42} isAnimationActive={false}>
                {types.map((item) => (
                  <Cell key={item.label} fill={typeColor[item.label]} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>
        <ChartCard title="处理进程">
          <div className="month-pie">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie data={statuses} dataKey="count" nameKey="label" innerRadius={52} outerRadius={78} paddingAngle={1.5} stroke="#fff" strokeWidth={2} isAnimationActive={false}>
                  {statuses.map((item) => (
                    <Cell key={item.label} fill={statusColor[item.label]} />
                  ))}
                </Pie>
                <Tooltip />
              </PieChart>
            </ResponsiveContainer>
          </div>
          <ul className="month-legend">
            {statuses.map((item) => (
              <li key={item.label}>
                <i style={{ background: statusColor[item.label] }} />
                {item.label} {item.count}
              </li>
            ))}
          </ul>
        </ChartCard>
        {people.length ? (
          <ChartCard title="处理人">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={people} margin={{ top: 8, right: 8, left: -18, bottom: 0 }}>
                <CartesianGrid stroke="#e7eeea" vertical={false} />
                <XAxis dataKey="label" tick={{ fill: '#3d4f45', fontSize: 12 }} axisLine={{ stroke: '#e7eeea' }} tickLine={false} interval={0} />
                <YAxis allowDecimals={false} tick={{ fill: '#6d7d74', fontSize: 11 }} axisLine={false} tickLine={false} width={32} />
                <Tooltip cursor={{ fill: '#f4f7f4' }} />
                <Bar dataKey="count" name="起数" maxBarSize={42} isAnimationActive={false}>
                  {people.map((item) => (
                    <Cell key={item.label} fill={handlerColor[item.label]} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </ChartCard>
        ) : null}
      </div>

      <EventList rows={rows} />
    </section>
  )
}

function ChartCard({ title, tall, children }: { title: string; tall?: boolean; children: ReactNode }) {
  return (
    <article className={tall ? 'month-chart tall' : 'month-chart'}>
      <h3>{title}</h3>
      <div className="month-plot">{children}</div>
    </article>
  )
}

const HOUR_MS = 60 * 60 * 1000

interface HourPoint {
  t: number
  label: string
  纵火: number
  人员踩踏: number
  不在岗: number
  玩手机: number
}

/** 每个有事件的小时一个点。同一小时里的多起事件加在这个点上，分钟留在列表里。 */
function hourlyCurves(rows: MonthRecord[]) {
  const buckets = new Map<number, HourPoint>()
  for (const item of rows) {
    const at = monthInstant(item.when)
    if (!at) continue
    const t = Math.floor(at / HOUR_MS) * HOUR_MS
    let point = buckets.get(t)
    if (!point) {
      point = { t, label: hourLabel(t), 纵火: 0, 人员踩踏: 0, 不在岗: 0, 玩手机: 0 }
      buckets.set(t, point)
    }
    const label = monthTypeLabel(item)
    if (isMonthType(label)) point[label] += 1
  }
  return [...buckets.values()].sort((a, b) => a.t - b.t)
}

function curvePeak(points: HourPoint[]) {
  return points.reduce((max, point) => Math.max(max, point.纵火, point.人员踩踏, point.不在岗, point.玩手机), 1)
}

function monthInstant(when: string) {
  const match = when.match(/12月(\d+)日\s+(\d+):(\d+)/)
  if (!match) return 0
  return Date.UTC(2026, 11, Number(match[1]), Number(match[2]), Number(match[3]))
}

function hourLabel(t: number) {
  const date = new Date(t)
  return `${date.getUTCDate()}日 ${date.getUTCHours()}时`
}

function HourTick({
  x = 0,
  y = 0,
  payload,
  index = 0,
  points,
}: {
  x?: number | string
  y?: number | string
  payload?: { value?: unknown }
  index?: number
  points: HourPoint[]
}) {
  const label = String(payload?.value ?? '')
  const [day, hour] = label.split(' ')
  if (!hour) return <g />
  const showDay = points[index - 1]?.label.split(' ')[0] !== day
  return (
    <g>
      {showDay ? (
        <text x={Number(x)} y={Number(y) + 12} textAnchor="middle" fill="#3d4f45" fontSize={11}>
          {day}
        </text>
      ) : null}
      <text x={Number(x)} y={Number(y) + 26} textAnchor="middle" fill="#6d7d74" fontSize={10}>
        {hour}
      </text>
    </g>
  )
}

function eventDot(props: { cx?: number; cy?: number; value?: number; stroke?: string }) {
  if (!props.value || props.cx == null || props.cy == null) return <g />
  return <circle cx={props.cx} cy={props.cy} r={3} fill={props.stroke} />
}

function seriesTypes(rows: MonthRecord[]) {
  return monthTypes.filter((label) => rows.some((item) => monthTypeLabel(item) === label))
}

function isMonthType(label: string): label is (typeof monthTypes)[number] {
  return (monthTypes as readonly string[]).includes(label)
}

const listColumns = [
  { key: 'when', label: '时间' },
  { key: 'place', label: '地点' },
  { key: 'type', label: '事件类型' },
  { key: 'grade', label: '事件等级' },
  { key: 'status', label: '处理进程' },
  { key: 'handler', label: '处理人' },
] as const

type SortKey = (typeof listColumns)[number]['key']

const grades = ['轻', '中', '重'] as const
const gradeRank = { 轻: 0, 中: 1, 重: 2 }
const statusRank = { 待通知: 0, 已通知: 1, 处理中: 2, 已解决: 3 }

function EventList({ rows }: { rows: MonthRecord[] }) {
  const [sortKey, setSortKey] = useState<SortKey>('when')
  const [sortDir, setSortDir] = useState<'asc' | 'desc'>('desc')
  const [type, setType] = useState('全部')
  const [grade, setGrade] = useState('全部')
  const [status, setStatus] = useState('全部')
  const [handler, setHandler] = useState('全部')
  const [place, setPlace] = useState('')

  const typeOptions = monthTypes.filter((label) => rows.some((item) => monthTypeLabel(item) === label))
  const statusOptions = monthStatuses.filter((label) => rows.some((item) => item.status === label))
  const handlerOptions = handlers.filter((label) => rows.some((item) => item.handler === label))

  const shown = useMemo(() => {
    const placeText = place.trim()
    const filtered = rows.filter((item) => {
      if (type !== '全部' && monthTypeLabel(item) !== type) return false
      if (grade !== '全部' && monthGrade(item.confidence) !== grade) return false
      if (status !== '全部' && item.status !== status) return false
      if (handler !== '全部' && item.handler !== handler) return false
      if (placeText && !item.place.includes(placeText)) return false
      return true
    })
    const direction = sortDir === 'asc' ? 1 : -1
    return filtered.sort((a, b) => direction * compareRows(a, b, sortKey))
  }, [rows, type, grade, status, handler, place, sortKey, sortDir])

  function toggleSort(key: SortKey) {
    if (sortKey === key) {
      setSortDir((current) => (current === 'asc' ? 'desc' : 'asc'))
      return
    }
    setSortKey(key)
    setSortDir(key === 'when' ? 'desc' : 'asc')
  }

  return (
    <div className="month-list">
      <h3>事件列表</h3>
      <div className="month-filters">
        <label>
          事件类型
          <select value={type} onChange={(event) => setType(event.target.value)}>
            <option>全部</option>
            {typeOptions.map((item) => (
              <option key={item}>{item}</option>
            ))}
          </select>
        </label>
        <label>
          事件等级
          <select value={grade} onChange={(event) => setGrade(event.target.value)}>
            <option>全部</option>
            {grades.map((item) => (
              <option key={item}>{item}</option>
            ))}
          </select>
        </label>
        <label>
          处理进程
          <select value={status} onChange={(event) => setStatus(event.target.value)}>
            <option>全部</option>
            {statusOptions.map((item) => (
              <option key={item}>{item}</option>
            ))}
          </select>
        </label>
        <label>
          处理人
          <select value={handler} onChange={(event) => setHandler(event.target.value)}>
            <option>全部</option>
            {handlerOptions.map((item) => (
              <option key={item}>{item}</option>
            ))}
          </select>
        </label>
        <label>
          地点
          <input value={place} placeholder="输入地点" onChange={(event) => setPlace(event.target.value)} />
        </label>
      </div>
      <table className="month-table">
        <thead>
          <tr>
            {listColumns.map((column) => (
              <th key={column.key} aria-sort={sortKey === column.key ? (sortDir === 'asc' ? 'ascending' : 'descending') : 'none'}>
                <button type="button" className={sortKey === column.key ? 'on' : ''} onClick={() => toggleSort(column.key)}>
                  {column.label}
                  <i>{sortKey === column.key ? (sortDir === 'asc' ? '↑' : '↓') : '↕'}</i>
                </button>
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {shown.length ? (
            shown.map((item) => <MonthRow key={item.id} item={item} />)
          ) : (
            <tr>
              <td className="month-empty" colSpan={listColumns.length}>
                没有符合条件的事件。
              </td>
            </tr>
          )}
        </tbody>
      </table>
      <p className="campus-note">演示用的本月台账，不是从地图上正在演的事件累计出来的。</p>
    </div>
  )
}

function compareRows(a: MonthRecord, b: MonthRecord, key: SortKey) {
  const byTime = a.order - b.order
  if (key === 'when') return byTime
  const primary =
    key === 'place'
      ? a.place.localeCompare(b.place, 'zh-CN')
      : key === 'type'
        ? monthTypes.indexOf(monthTypeLabel(a) as (typeof monthTypes)[number]) - monthTypes.indexOf(monthTypeLabel(b) as (typeof monthTypes)[number])
        : key === 'grade'
          ? gradeRank[monthGrade(a.confidence)] - gradeRank[monthGrade(b.confidence)]
          : key === 'status'
            ? statusRank[a.status] - statusRank[b.status]
            : a.handler.localeCompare(b.handler, 'zh-CN')
  return primary || byTime
}

function MonthRow({ item }: { item: MonthRecord }) {
  const grade = monthGrade(item.confidence)
  const tone = grade === '重' ? 'heavy' : grade === '中' ? 'mid' : 'light'
  return (
    <tr>
      <td>{item.when}</td>
      <td>{item.place}</td>
      <td>{monthTypeLabel(item)}</td>
      <td className={tone}>{grade}</td>
      <td className={monthStatusClass(item.status)}>{item.status}</td>
      <td>{item.handler}</td>
    </tr>
  )
}

function countTone(label: string) {
  if (label === '纵火') return 'fire'
  if (label === '人员踩踏') return 'crush'
  if (label === '不在岗') return 'absent'
  if (label === '玩手机') return 'phone'
  return ''
}

function monthStatusClass(status: MonthRecord['status']) {
  if (status === '待通知') return 'wait'
  if (status === '已通知') return 'told'
  if (status === '处理中') return 'work'
  return 'done'
}
