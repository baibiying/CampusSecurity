import { useEffect, useRef, useState, type PointerEvent } from 'react'
import { facingLabel, guardLabel, kindLabel, type CameraDef, type GuardBehavior, type IncidentKind } from './model'
import { alertNotice, crowdLayers, formatClock, formatDuration, incidentHandling, placeFromGate, type LiveIncident, type NotifyTargets } from './live'

interface View {
  lng: number
  lat: number
  zoom: number
}

const MIN_ZOOM = 15
const MAX_ZOOM = 20
/** 打开时的大小：整座校园在中间，四周的路也在画面里。 */
const OPEN_ZOOM = 18
/** 高德卫星瓦片到 18 级为止，再放大就把这一级拉大。 */
const MAX_TILE_ZOOM = 18

function worldPoint(lng: number, lat: number, zoom: number) {
  const scale = 256 * 2 ** zoom
  const x = ((lng + 180) / 360) * scale
  const s = Math.sin((lat * Math.PI) / 180)
  const y = (0.5 - Math.log((1 + s) / (1 - s)) / (4 * Math.PI)) * scale
  return { x, y }
}

function worldToLngLat(x: number, y: number, zoom: number) {
  const scale = 256 * 2 ** zoom
  const lng = (x / scale) * 360 - 180
  const n = Math.PI - (2 * Math.PI * y) / scale
  const lat = (180 / Math.PI) * Math.atan(0.5 * (Math.exp(n) - Math.exp(-n)))
  return { lng, lat }
}

function metersToPx(meters: number, lat: number, zoom: number) {
  const metersPerPx = (156543.03392 * Math.cos((lat * Math.PI) / 180)) / 2 ** zoom
  return meters / metersPerPx
}

export function RealMap({
  cameras,
  activeId,
  alertIds,
  view,
  incidents,
  notify,
  tick,
  onPick,
  onOpen,
}: {
  cameras: CameraDef[]
  activeId: string
  alertIds: string[]
  view: View
  incidents: LiveIncident[]
  notify: NotifyTargets
  tick: number
  onPick: (id: string) => void
  onOpen: (incident: LiveIncident) => void
}) {
  const box = useRef<HTMLDivElement>(null)
  const hideTimer = useRef<number | null>(null)
  const [size, setSize] = useState({ w: 900, h: 640 })
  const [origin, setOrigin] = useState(view)
  const [hoverId, setHoverId] = useState<string | null>(null)
  const drag = useRef<{ x: number; y: number; lng: number; lat: number } | null>(null)
  const fitted = useRef(false)

  const showIncident = (id: string) => {
    if (hideTimer.current) window.clearTimeout(hideTimer.current)
    setHoverId(id)
  }
  const hideIncident = () => {
    hideTimer.current = window.setTimeout(() => setHoverId(null), 140)
  }

  useEffect(() => {
    const el = box.current
    if (!el || fitted.current || cameras.length === 0) return
    if (el.clientWidth < 200 || el.clientHeight < 200) return
    if (Math.abs(el.clientWidth - size.w) > 1 || Math.abs(el.clientHeight - size.h) > 1) return
    const lngs = cameras.map((camera) => camera.lng)
    const lats = cameras.map((camera) => camera.lat)
    const minLng = Math.min(...lngs)
    const maxLng = Math.max(...lngs)
    const minLat = Math.min(...lats)
    const maxLat = Math.max(...lats)
    let zoom = OPEN_ZOOM
    const northWest = worldPoint(minLng, maxLat, zoom)
    const southEast = worldPoint(maxLng, minLat, zoom)
    const pad = 48
    if (southEast.x - northWest.x > size.w - pad || southEast.y - northWest.y > size.h - pad) {
      for (let level = OPEN_ZOOM - 1; level >= MIN_ZOOM; level -= 1) {
        const nw = worldPoint(minLng, maxLat, level)
        const se = worldPoint(maxLng, minLat, level)
        zoom = level
        if (se.x - nw.x <= size.w - pad && se.y - nw.y <= size.h - pad) break
      }
    }
    fitted.current = true
    setOrigin({ lng: (minLng + maxLng) / 2, lat: (minLat + maxLat) / 2, zoom })
  }, [cameras, size.h, size.w])

  useEffect(() => {
    const el = box.current
    if (!el) return
    const update = () => setSize({ w: el.clientWidth, h: el.clientHeight })
    update()
    const observer = new ResizeObserver(update)
    observer.observe(el)
    return () => observer.disconnect()
  }, [])

  const zoom = origin.zoom
  const tileZoom = Math.min(zoom, MAX_TILE_ZOOM)
  const tileSize = 256 * 2 ** (zoom - tileZoom)
  const center = worldPoint(origin.lng, origin.lat, zoom)
  const left = center.x - size.w / 2
  const top = center.y - size.h / 2
  const x0 = Math.floor(left / tileSize)
  const y0 = Math.floor(top / tileSize)
  const x1 = Math.floor((left + size.w) / tileSize)
  const y1 = Math.floor((top + size.h) / tileSize)
  const tiles: { x: number; y: number; left: number; top: number }[] = []
  for (let x = x0; x <= x1; x += 1) {
    for (let y = y0; y <= y1; y += 1) {
      tiles.push({ x, y, left: x * tileSize - left, top: y * tileSize - top })
    }
  }

  const place = (lng: number, lat: number) => {
    const point = worldPoint(lng, lat, zoom)
    return { left: point.x - left, top: point.y - top }
  }

  const hovered = incidents.find((item) => item.id === hoverId) ?? null
  const hoveredPoint = hovered ? place(hovered.lng, hovered.lat) : null
  const mapRect = box.current?.getBoundingClientRect()
  const anchorX = hoveredPoint && mapRect ? mapRect.left + hoveredPoint.left : 0
  const anchorY = hoveredPoint && mapRect ? mapRect.top + hoveredPoint.top : 0
  const popStyle =
    hoveredPoint && mapRect
      ? popupPosition(
          anchorX,
          anchorY,
          hovered?.kind === 'guard' ? guardIconBounds(anchorX, anchorY, hovered.guard === 'phone') : undefined,
        )
      : null

  const onPointerDown = (event: PointerEvent) => {
    const target = event.target as HTMLElement | null
    if (target?.closest('button')) return
    ;(event.currentTarget as HTMLElement).setPointerCapture(event.pointerId)
    drag.current = { x: event.clientX, y: event.clientY, lng: origin.lng, lat: origin.lat }
  }

  const onPointerMove = (event: PointerEvent) => {
    if (!drag.current) return
    const dx = event.clientX - drag.current.x
    const dy = event.clientY - drag.current.y
    const start = worldPoint(drag.current.lng, drag.current.lat, zoom)
    setOrigin((prev) => ({ ...prev, ...worldToLngLat(start.x - dx, start.y - dy, zoom) }))
  }

  const zoomBy = (delta: number, anchorX: number, anchorY: number) => {
    const next = Math.min(MAX_ZOOM, Math.max(MIN_ZOOM, zoom + delta))
    if (next === zoom) return
    const world = {
      x: center.x - size.w / 2 + anchorX,
      y: center.y - size.h / 2 + anchorY,
    }
    const anchor = worldToLngLat(world.x, world.y, zoom)
    const moved = worldPoint(anchor.lng, anchor.lat, next)
    const nextCenter = worldToLngLat(moved.x - anchorX + size.w / 2, moved.y - anchorY + size.h / 2, next)
    setOrigin({ ...nextCenter, zoom: next })
  }

  useEffect(() => {
    const el = box.current
    if (!el) return
    let pending = 0
    const onWheel = (event: WheelEvent) => {
      event.preventDefault()
      pending += event.deltaY
      if (Math.abs(pending) < 40) return
      const delta = pending > 0 ? -1 : 1
      pending = 0
      const rect = el.getBoundingClientRect()
      zoomBy(delta, event.clientX - rect.left, event.clientY - rect.top)
    }
    el.addEventListener('wheel', onWheel, { passive: false })
    return () => el.removeEventListener('wheel', onWheel)
  })

  return (
    <>
    <div
      className="realmap"
      ref={box}
      onPointerDown={onPointerDown}
      onPointerMove={onPointerMove}
      onPointerUp={() => {
        drag.current = null
      }}
    >
      {tiles.map((tile) => {
        const host = (Math.abs(tile.x) % 4) + 1
        const frame = { left: tile.left, top: tile.top, width: tileSize, height: tileSize }
        return (
          <span key={`${tile.x}-${tile.y}`}>
            <img
              className="tile"
              alt=""
              draggable={false}
              style={frame}
              src={`https://webst0${host}.is.autonavi.com/appmaptile?style=6&x=${tile.x}&y=${tile.y}&z=${tileZoom}`}
            />
            <img
              className="tile label"
              alt=""
              draggable={false}
              style={frame}
              src={`https://webst0${host}.is.autonavi.com/appmaptile?style=8&x=${tile.x}&y=${tile.y}&z=${tileZoom}`}
            />
          </span>
        )
      })}
      {incidents.map((incident) => {
        const pos = place(incident.lng, incident.lat)
        const radius = metersToPx(incident.spreadMeters, incident.lat, zoom)
        const open = () => {
          setHoverId(null)
          onOpen(incident)
        }
        if (incident.kind === 'fire') {
          return (
            <FireMark
              key={incident.id}
              left={pos.left}
              top={pos.top}
              radius={radius}
              incident={incident}
              tick={tick}
              notify={notify}
              onShow={showIncident}
              onHide={hideIncident}
              onOpen={open}
            />
          )
        }
        if (incident.kind === 'crush') {
          return (
            <CrushMark
              key={incident.id}
              left={pos.left}
              top={pos.top}
              radius={radius}
              incident={incident}
              tick={tick}
              notify={notify}
              onShow={showIncident}
              onHide={hideIncident}
              onOpen={open}
            />
          )
        }
        return (
          <GuardMark
            key={incident.id}
            left={pos.left}
            top={pos.top}
            incident={incident}
            notify={notify}
            onShow={showIncident}
            onHide={hideIncident}
            onOpen={open}
          />
        )
      })}
      {cameras.map((cam) => {
        const pos = place(cam.lng, cam.lat)
        return (
          <button
            key={cam.id}
            type="button"
            aria-label={`${cam.place}${facingLabel(cam.facing)}`}
            className={`pin ${cam.id === activeId ? 'on' : ''} ${alertIds.includes(cam.id) ? 'hot' : ''}`}
            style={pos}
            onMouseEnter={() => {
              const hit = incidents.find((item) => item.cameraId === cam.id)
              if (hit) showIncident(hit.id)
            }}
            onMouseLeave={hideIncident}
            onPointerDown={(event) => event.stopPropagation()}
            onClick={(event) => {
              event.stopPropagation()
              const hit = incidents.find((item) => item.cameraId === cam.id)
              if (hit) {
                setHoverId(null)
                onOpen(hit)
                return
              }
              onPick(cam.id)
            }}
          >
            {facingLabel(cam.facing)}
          </button>
        )
      })}
      <div className="map-zoom" onPointerDown={(event) => event.stopPropagation()}>
        <button type="button" aria-label="放大" disabled={zoom >= MAX_ZOOM} onClick={() => zoomBy(1, size.w / 2, size.h / 2)}>
          +
        </button>
        <button type="button" aria-label="缩小" disabled={zoom <= MIN_ZOOM} onClick={() => zoomBy(-1, size.w / 2, size.h / 2)}>
          −
        </button>
      </div>
      <div className="map-credit">南丰小学永联校区卫星图 · 底图：高德地图 · 事件随监控帧更新</div>
    </div>
    {hovered && popStyle ? (
      <EventCard incident={hovered} notify={notify} style={popStyle} onShow={showIncident} onHide={hideIncident} />
    ) : null}
    </>
  )
}

function FireMark({
  left,
  top,
  radius,
  incident,
  tick,
  notify,
  onShow,
  onHide,
  onOpen,
}: {
  left: number
  top: number
  radius: number
  incident: LiveIncident
  tick: number
  notify: NotifyTargets
  onShow: (id: string) => void
  onHide: () => void
  onOpen: () => void
}) {
  const glow = 40 + radius * 1.5
  const count = Math.max(5, 4 + Math.round(incident.severity * 6))
  const flames = Array.from({ length: count }, (_, index) => {
    const angle = (index / count) * Math.PI * 2 + tick * 0.2
    const ring = index === 0 ? 0 : 12 + (index % 3) * 9
    return {
      x: Math.cos(angle) * ring,
      y: Math.sin(angle) * ring * 0.42 - 16,
      h: (index === 0 ? 46 : 30) + incident.severity * 14 * (0.55 + (index % 3) * 0.2),
      delay: (index % 7) * 0.07,
    }
  })
  return (
    <div className="incident" style={{ left, top }}>
      <span
        className="fire-zone"
        style={{ width: glow * 2, height: glow * 2, opacity: 0.55 + incident.severity * 0.35 }}
      />
      <span className="fire-core" style={{ width: glow * 0.72, height: glow * 0.72 }} />
      {flames.map((flame, index) => (
        <span
          key={index}
          className="flame-wrap"
          style={{ left: `calc(50% + ${flame.x}px)`, top: `calc(50% + ${flame.y}px)` }}
        >
        <svg
          className="flame"
          viewBox="0 0 24 36"
          style={{
            width: flame.h * 0.62,
            height: flame.h,
            animationDelay: `${flame.delay}s`,
          }}
          aria-hidden
        >
          <path
            fill={index % 3 === 0 ? '#ffd56a' : index % 3 === 1 ? '#ff8a1e' : '#e23b12'}
            d="M12 34c7.2 0 10-6.2 8.2-12.4-1.2 3.2-3.4 4.2-4.4 2.6 1.8-5.6-.6-11.2-3.8-15.6-1 4.2-2.2 6.2-4.2 7.2 1.2-5.2-.8-9.6-3.8-13.4.2 6.4-2.6 10.6-4 14.4C-1 22.2.4 29.6 5.2 33.2 7.2 34.6 9.4 34 12 34z"
          />
        </svg>
        </span>
      ))}
      <em className="incident-label" style={{ top: -(glow + 18) }}>
        <EventGlyph kind="fire" />
        置信度 {Math.round(incident.confidence * 100)}%
        <GradeChip grade={incident.grade} />
        <StatusChip incident={incident} notify={notify} />
      </em>
      <HitZone radius={glow} label="纵火详情" onShow={() => onShow(incident.id)} onHide={onHide} onOpen={onOpen} />
    </div>
  )
}

function CrushMark({
  left,
  top,
  radius,
  incident,
  tick,
  notify,
  onShow,
  onHide,
  onOpen,
}: {
  left: number
  top: number
  radius: number
  incident: LiveIncident
  tick: number
  notify: NotifyTargets
  onShow: (id: string) => void
  onHide: () => void
  onOpen: () => void
}) {
  const layers = crowdLayers(incident.people)
  const shown = Math.min(14, Math.max(6, incident.people))
  const crowd = 30 + radius
  const people = Array.from({ length: layers }, (_, layer) => {
    const count = Math.max(5, Math.round(shown / layers) - layer)
    return Array.from({ length: count }, (_, index) => {
      const angle = (index / count) * Math.PI * 2 + layer * 0.4 + Math.sin(tick / 2 + index) * 0.1
      const ring = crowd * (0.85 - layer * 0.16)
      return {
        x: Math.cos(angle) * ring,
        y: Math.sin(angle) * ring * 0.58 - layer * 18,
        layer,
        delay: ((index + layer) % 6) * 0.1,
      }
    })
  }).flat()
  return (
    <div className="incident" style={{ left, top }}>
      <span className="crush-zone" style={{ width: crowd * 2.3, height: crowd * 1.7 }} />
      {people.map((person, index) => (
        <span
          key={index}
          className={`crowd-wrap layer-${person.layer}`}
          style={{ left: `calc(50% + ${person.x}px)`, top: `calc(50% + ${person.y}px)`, zIndex: person.layer + 1 }}
        >
          <svg className="crowd-person" viewBox="0 0 20 32" style={{ animationDelay: `${person.delay}s` }} aria-hidden>
            <circle cx="10" cy="5.5" r="3.4" />
            <path d="M5 13c1.6-2.4 8.4-2.4 10 0l1.6 8h-3.2l-.8 8H7.4l-.8-8H3.4z" />
          </svg>
        </span>
      ))}
      <em className="incident-label" style={{ top: crowd + 16 }}>
        <EventGlyph kind="crush" />
        置信度 {Math.round(incident.confidence * 100)}%
        <GradeChip grade={incident.grade} />
        <StatusChip incident={incident} notify={notify} />
      </em>
      <HitZone radius={crowd} label="踩踏详情" onShow={() => onShow(incident.id)} onHide={onHide} onOpen={onOpen} />
    </div>
  )
}

export function EventGlyph({ kind, guard }: { kind: IncidentKind; guard?: GuardBehavior }) {
  if (kind === 'fire') {
    return (
      <svg className="event-glyph fire" viewBox="0 0 24 36" aria-hidden>
        <path
          fill="#e23b12"
          d="M12 34c7.2 0 10-6.2 8.2-12.4-1.2 3.2-3.4 4.2-4.4 2.6 1.8-5.6-.6-11.2-3.8-15.6-1 4.2-2.2 6.2-4.2 7.2 1.2-5.2-.8-9.6-3.8-13.4.2 6.4-2.6 10.6-4 14.4C-1 22.2.4 29.6 5.2 33.2 7.2 34.6 9.4 34 12 34z"
        />
        <path fill="#ffd56a" d="M12 34c3.2 0 5.2-3.2 4.2-7.2-1.2 1.6-2.6 1.4-3.2-.2.6-2.6-.4-5-1.6-7.2-.2 2.2-1.4 3.4-2.4 4 .4-2.4-.6-4.6-1.8-6.4.2 2.8-1.2 4.8-2 6.8C3.6 27.6 5.4 32 8.2 33.6 9.4 34.2 10.6 34 12 34z" />
      </svg>
    )
  }
  if (kind === 'crush') {
    return (
      <span className="event-glyph crush" aria-hidden>
        <svg viewBox="0 0 20 32"><circle cx="10" cy="5.5" r="3.4" /><path d="M5 13c1.6-2.4 8.4-2.4 10 0l1.6 8h-3.2l-.8 8H7.4l-.8-8H3.4z" /></svg>
        <svg viewBox="0 0 20 32"><circle cx="10" cy="5.5" r="3.4" /><path d="M5 13c1.6-2.4 8.4-2.4 10 0l1.6 8h-3.2l-.8 8H7.4l-.8-8H3.4z" /></svg>
        <svg viewBox="0 0 20 32"><circle cx="10" cy="5.5" r="3.4" /><path d="M5 13c1.6-2.4 8.4-2.4 10 0l1.6 8h-3.2l-.8 8H7.4l-.8-8H3.4z" /></svg>
      </span>
    )
  }
  return (
    <span className={`event-glyph guard ${guard === 'phone' ? 'phone' : 'absent'}`} aria-hidden>
      <img src="/footage/guard-icon.png" alt="" draggable={false} />
      {guard === 'phone' ? <i /> : null}
    </span>
  )
}

export function GuardIcon({
  className,
  onOpen,
  onShow,
  onHide,
}: {
  className?: string
  onOpen?: () => void
  onShow?: () => void
  onHide?: () => void
}) {
  return (
    <img
      className={className}
      src="/footage/guard-icon.png"
      alt={onOpen ? '打开监控画面' : ''}
      role={onOpen ? 'button' : undefined}
      draggable={false}
      onPointerDown={onOpen ? (event) => event.stopPropagation() : undefined}
      onMouseEnter={onShow}
      onMouseLeave={onHide}
      onClick={
        onOpen
          ? (event) => {
              event.stopPropagation()
              onOpen()
            }
          : undefined
      }
    />
  )
}

function GuardMark({
  left,
  top,
  incident,
  notify,
  onShow,
  onHide,
  onOpen,
}: {
  left: number
  top: number
  incident: LiveIncident
  notify: NotifyTargets
  onShow: (id: string) => void
  onHide: () => void
  onOpen: () => void
}) {
  const phone = incident.guard === 'phone'
  return (
    <div className="incident" style={{ left, top }}>
      <span className={`guard-zone ${phone ? 'phone' : 'absent'}`} />
      {phone ? (
        <span className="guard-person phone">
          <GuardIcon
            onOpen={onOpen}
            onShow={() => onShow(incident.id)}
            onHide={onHide}
          />
          <i />
        </span>
      ) : (
        <GuardIcon
          className="guard-person away"
          onOpen={onOpen}
          onShow={() => onShow(incident.id)}
          onHide={onHide}
        />
      )}
      <em className="incident-label">
        <EventGlyph kind="guard" guard={incident.guard} />
        置信度 {Math.round(incident.confidence * 100)}%
        <GradeChip grade={incident.grade} />
        <StatusChip incident={incident} notify={notify} />
      </em>
      <HitZone radius={52} label="安保异常详情" onShow={() => onShow(incident.id)} onHide={onHide} onOpen={onOpen} />
    </div>
  )
}

function GradeChip({ grade }: { grade: LiveIncident['grade'] }) {
  const tone = grade === '重' ? 'heavy' : grade === '中' ? 'mid' : 'light'
  return <i className={`deal ${tone}`}> · {grade}</i>
}

function StatusChip({ incident, notify }: { incident: LiveIncident; notify: NotifyTargets }) {
  const status = incidentHandling(incident.startedAt, incident.updatedAt)
  const tone = status === '待通知' ? 'wait' : status === '已通知' ? 'told' : 'work'
  const who = alertNotice(incident.grade, notify).who
  const text = status === '处理中' ? `${who}处理中` : `${status}${who}`
  return <i className={`deal ${tone}`}> · {text}</i>
}

function HitZone({
  radius,
  label,
  onShow,
  onHide,
  onOpen,
}: {
  radius: number
  label: string
  onShow: () => void
  onHide: () => void
  onOpen: () => void
}) {
  const size = Math.max(radius * 2, 64)
  return (
    <button
      type="button"
      className="incident-hit"
      aria-label={label}
      style={{ width: size, height: size }}
      onMouseEnter={onShow}
      onMouseLeave={onHide}
      onPointerDown={(event) => event.stopPropagation()}
      onClick={(event) => {
        event.stopPropagation()
        onOpen()
      }}
    />
  )
}

function guardIconBounds(centerX: number, centerY: number, phone: boolean) {
  if (phone) return { left: centerX - 32, top: centerY - 62, right: centerX + 32, bottom: centerY + 18 }
  return { left: centerX + 2, top: centerY - 60, right: centerX + 78, bottom: centerY + 20 }
}

function popupPosition(x: number, y: number, avoid?: { left: number; top: number; right: number; bottom: number }) {
  const width = 260
  const height = 280
  const margin = 8
  if (!avoid) {
    const left = x + 24 + width > window.innerWidth ? x - width - 20 : x + 24
    const top = Math.min(Math.max(12, y - 36), window.innerHeight - height - 12)
    return { left, top }
  }
  const gap = 16
  const candidates = [
    { left: avoid.left - width - gap, top: avoid.top },
    { left: avoid.right + gap, top: avoid.top },
    { left: avoid.left, top: avoid.bottom + gap },
    { left: avoid.left, top: avoid.top - height - gap },
  ]
  const overlaps = (box: { left: number; top: number }) =>
    box.left < avoid.right && box.left + width > avoid.left && box.top < avoid.bottom && box.top + height > avoid.top
  const onScreen = (box: { left: number; top: number }) =>
    box.left >= margin &&
    box.top >= margin &&
    box.left + width <= window.innerWidth - margin &&
    box.top + height <= window.innerHeight - margin
  const chosen = candidates.find((box) => onScreen(box) && !overlaps(box)) ?? candidates.find((box) => !overlaps(box)) ?? candidates[2]
  return {
    left: Math.min(Math.max(margin, chosen.left), Math.max(margin, window.innerWidth - width - margin)),
    top: Math.min(Math.max(margin, chosen.top), Math.max(margin, window.innerHeight - height - margin)),
  }
}

function EventCard({
  incident,
  notify,
  style,
  onShow,
  onHide,
}: {
  incident: LiveIncident
  notify: NotifyTargets
  style: { left: number; top: number }
  onShow: (id: string) => void
  onHide: () => void
}) {
  const where = placeFromGate(incident.lng, incident.lat)
  const layers = crowdLayers(incident.people)
  const notice = alertNotice(incident.grade, notify)
  const status = incidentHandling(incident.startedAt, incident.updatedAt)
  const area = Math.round(Math.PI * incident.spreadMeters * incident.spreadMeters)
  const shift = [
    where.east === 0 ? '' : `${where.east > 0 ? '偏东' : '偏西'} ${Math.abs(where.east)} 米`,
    where.north === 0 ? '' : `${where.north > 0 ? '偏北' : '偏南'} ${Math.abs(where.north)} 米`,
  ]
    .filter(Boolean)
    .join('，')
  return (
    <aside
      className="event-pop"
      style={style}
      onMouseEnter={() => onShow(incident.id)}
      onMouseLeave={onHide}
    >
      <h3>{kindLabel(incident.kind)}</h3>
      <p className="where">
        {where.dir}
        {where.dist > 0 ? ` · 距正门约 ${where.dist} 米` : ''}
      </p>
      <dl>
        <dt>地点</dt>
        <dd>
          {incident.name}
        </dd>
        <dt>方位</dt>
        <dd>{shift || '就在正门'}</dd>
        <dt>起始</dt>
        <dd>{formatClock(incident.startedAt)}</dd>
        <dt>持续</dt>
        <dd>{formatDuration(incident.updatedAt - incident.startedAt)}</dd>
        {incident.kind === 'fire' ? (
          <>
            <dt>置信度</dt>
            <dd>{Math.round(incident.confidence * 100)}%</dd>
            <dt>蔓延</dt>
            <dd>
              半径 {incident.spreadMeters.toFixed(0)} 米，约 {area} ㎡
            </dd>
          </>
        ) : incident.kind === 'crush' ? (
          <>
            <dt>置信度</dt>
            <dd>{Math.round(incident.confidence * 100)}%</dd>
            <dt>人群</dt>
            <dd>
              约 {incident.people} 人，{layers} 层堆叠
            </dd>
            <dt>范围</dt>
            <dd>半径 {incident.spreadMeters.toFixed(0)} 米</dd>
          </>
        ) : (
          <>
            <dt>置信度</dt>
            <dd>{Math.round(incident.confidence * 100)}%</dd>
            <dt>行为</dt>
            <dd>{guardLabel(incident.guard)}</dd>
          </>
        )}
        <dt>状态</dt>
        <dd className={`tone ${status === '待通知' ? 'wait' : status === '已通知' ? 'told' : 'work'}`}>
          {status === '待通知' ? `尚未通知${notice.who}` : status === '已通知' ? `已通知${notice.who}` : `${notice.who}正在处理`}
        </dd>
        <dt>等级</dt>
        <dd className={`tone ${notice.tone}`}>
          {notice.grade}
        </dd>
        <dt>来源</dt>
        <dd>
          {incident.name}摄像头 · 第 {incident.frames} 帧
        </dd>
      </dl>
    </aside>
  )
}
