import { useEffect, useRef, useState, type PointerEvent } from 'react'
import type { CameraDef, Landmark } from './model'

interface View {
  lng: number
  lat: number
  zoom: number
}

function worldPoint(lng: number, lat: number, zoom: number) {
  const scale = 256 * 2 ** zoom
  const x = ((lng + 180) / 360) * scale
  const s = Math.sin((lat * Math.PI) / 180)
  const y = (0.5 - Math.log((1 + s) / (1 - s)) / (4 * Math.PI)) * scale
  return { x, y }
}

export function RealMap({
  cameras,
  landmarks,
  activeId,
  alertIds,
  view,
  onPick,
}: {
  cameras: CameraDef[]
  landmarks: Landmark[]
  activeId: string
  alertIds: string[]
  view: View
  onPick: (id: string) => void
}) {
  const box = useRef<HTMLDivElement>(null)
  const [size, setSize] = useState({ w: 900, h: 640 })
  const [origin, setOrigin] = useState(view)
  const drag = useRef<{ x: number; y: number; lng: number; lat: number } | null>(null)

  useEffect(() => {
    setOrigin(view)
  }, [view.lng, view.lat, view.zoom])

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
  const center = worldPoint(origin.lng, origin.lat, zoom)
  const left = center.x - size.w / 2
  const top = center.y - size.h / 2
  const x0 = Math.floor(left / 256)
  const y0 = Math.floor(top / 256)
  const x1 = Math.floor((left + size.w) / 256)
  const y1 = Math.floor((top + size.h) / 256)
  const tiles: { x: number; y: number; left: number; top: number }[] = []
  for (let x = x0; x <= x1; x += 1) {
    for (let y = y0; y <= y1; y += 1) {
      tiles.push({ x, y, left: x * 256 - left, top: y * 256 - top })
    }
  }

  const place = (lng: number, lat: number) => {
    const point = worldPoint(lng, lat, zoom)
    return { left: point.x - left, top: point.y - top }
  }

  const onPointerDown = (event: PointerEvent) => {
    ;(event.currentTarget as HTMLElement).setPointerCapture(event.pointerId)
    drag.current = { x: event.clientX, y: event.clientY, lng: origin.lng, lat: origin.lat }
  }

  const onPointerMove = (event: PointerEvent) => {
    if (!drag.current) return
    const dx = event.clientX - drag.current.x
    const dy = event.clientY - drag.current.y
    const start = worldPoint(drag.current.lng, drag.current.lat, zoom)
    const scale = 256 * 2 ** zoom
    const lng = ((start.x - dx) / scale) * 360 - 180
    const n = Math.PI - (2 * Math.PI * (start.y - dy)) / scale
    const lat = (180 / Math.PI) * Math.atan(0.5 * (Math.exp(n) - Math.exp(-n)))
    setOrigin((prev) => ({ ...prev, lng, lat }))
  }

  return (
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
        return (
          <span key={`${tile.x}-${tile.y}`}>
            <img
              className="tile"
              alt=""
              draggable={false}
              style={{ left: tile.left, top: tile.top }}
              src={`https://webst0${host}.is.autonavi.com/appmaptile?style=6&x=${tile.x}&y=${tile.y}&z=${zoom}`}
            />
            <img
              className="tile label"
              alt=""
              draggable={false}
              style={{ left: tile.left, top: tile.top }}
              src={`https://webst0${host}.is.autonavi.com/appmaptile?style=8&x=${tile.x}&y=${tile.y}&z=${zoom}`}
            />
          </span>
        )
      })}
      {landmarks.map((item) => {
        const pos = place(item.lng, item.lat)
        return (
          <span key={item.name} className="landmark" style={pos}>
            {item.name}
          </span>
        )
      })}
      {cameras.map((cam, index) => {
        const pos = place(cam.lng, cam.lat)
        return (
          <button
            key={cam.id}
            type="button"
            className={`pin ${cam.id === activeId ? 'on' : ''} ${alertIds.includes(cam.id) ? 'hot' : ''}`}
            style={pos}
            onClick={(event) => {
              event.stopPropagation()
              onPick(cam.id)
            }}
          >
            {index + 1}
          </button>
        )
      })}
      <div className="map-zoom" onPointerDown={(event) => event.stopPropagation()}>
        <button type="button" onClick={() => setOrigin((prev) => ({ ...prev, zoom: Math.min(prev.zoom + 1, 18) }))}>
          +
        </button>
        <button type="button" onClick={() => setOrigin((prev) => ({ ...prev, zoom: Math.max(prev.zoom - 1, 15) }))}>
          −
        </button>
      </div>
      <div className="map-credit">园区卫星图 · 可看到社区建筑 · 底图：高德地图</div>
    </div>
  )
}
