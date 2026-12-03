import { useEffect, useRef, useState } from 'react'
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'
import { LocateFixed, MapPin, WifiOff } from 'lucide-react'
import type { Catalog, Result, Scenario } from './types'
import { driverPosition, visibleState } from './simulation'

const carSvg = '<svg width="21" height="21" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="m5 8 2-4h10l2 4M4 8h16v10H4zM7 18v3m10-3v3M7 12h2m6 0h2M5 8h14"/></svg>'

export function MapView({ catalog, scenario, result, cursor, seconds, onPickup, pickingBusy = false, hideDestination = false }: { catalog: Catalog; scenario: Scenario; result: Result | null; cursor: number; seconds: number; onPickup?: (lat: number, lon: number) => void; pickingBusy?: boolean; hideDestination?: boolean }) {
  const container = useRef<HTMLDivElement>(null)
  const map = useRef<L.Map | null>(null)
  const layers = useRef<L.LayerGroup | null>(null)
  const tile = useRef<L.TileLayer | null>(null)
  const markers = useRef(new Map<string, L.Marker>())
  const [offline, setOffline] = useState(false)
  const pickupHandler = useRef(onPickup)
  const busyRef = useRef(pickingBusy)
  pickupHandler.current = onPickup
  busyRef.current = pickingBusy
  useEffect(() => {
    if (!container.current) return
    const instance = L.map(container.current, { zoomControl: false, scrollWheelZoom: false }).setView(catalog.region.center, catalog.region.zoom)
    L.control.zoom({ position: 'bottomright' }).addTo(instance)
    tile.current = L.tileLayer(catalog.tile_url, { attribution: catalog.attribution, maxZoom: 19 }).addTo(instance)
    tile.current.on('tileerror', () => setOffline(true))
    layers.current = L.layerGroup().addTo(instance)
    map.current = instance
    instance.on('click', (event: L.LeafletMouseEvent) => {
      if (busyRef.current || !pickupHandler.current) return
      const target = event.originalEvent.target as HTMLElement | null
      if (target?.closest('.leaflet-marker-icon, .leaflet-control')) return
      pickupHandler.current(event.latlng.lat, event.latlng.lng)
    })
    const observer = new ResizeObserver(() => instance.invalidateSize())
    observer.observe(container.current)
    return () => { observer.disconnect(); instance.remove(); map.current = null }
  }, [catalog.region.center[0], catalog.region.center[1], catalog.region.zoom, catalog.tile_url, catalog.attribution])

  useEffect(() => {
    if (!onPickup || !map.current) return
    const point = catalog.locations.find(p => p.id === scenario.pickup_id)
    if (!point) return
    const points: L.LatLngTuple[] = [[point.lat, point.lon], ...scenario.candidates.map(d => {
      const origin = catalog.locations.find(p => p.id === d.origin_id)!
      return [origin.lat, origin.lon] as L.LatLngTuple
    })]
    map.current.fitBounds(L.latLngBounds(points), { padding: [75, 100], maxZoom: 16, animate: false })
  }, [scenario.pickup_id, !!onPickup])

  // Rebuild static geometry only on a scenario/event change. Movement updates markers separately.
  useEffect(() => {
    if (!layers.current) return
    layers.current.clearLayers()
    markers.current.clear()
    const state = visibleState(result, cursor)
    const lastDecision = state.events.filter(e => e.event === 'decision').at(-1)
    const chosen = result?.decisions.find(d => d.sequence === lastDecision?.sequence && d.selected)
    const selected = state.accepted?.driver_id ?? state.offer?.driver_id ?? chosen?.driver_id
    const pickup = catalog.locations.find(p => p.id === scenario.pickup_id)!
    const destination = catalog.locations.find(p => p.id === scenario.destination_id)!
    for (const [location, label, kind] of [[pickup, 'Điểm đón', 'pickup'], ...(!hideDestination ? [[destination, 'Điểm đến tham khảo', 'destination']] : [])] as [typeof pickup, string, string][]) {
      const dom = document.createElement('div'); dom.className = `location-marker ${kind}`
      dom.innerHTML = kind === 'pickup' ? '<span></span>' : '<span>Đ</span>'
      const popup = document.createElement('div'); popup.textContent = `${label}: ${location.label}`
      const marker = L.marker([location.lat, location.lon], { title: `${label}: ${location.label}`, draggable: kind === 'pickup' && !!onPickup && !pickingBusy, icon: L.divIcon({ html: dom, className: '', iconSize: [28, 35], iconAnchor: [14, 28] }) }).bindPopup(popup).addTo(layers.current)
      marker.getElement()?.setAttribute('aria-label', `${label}: ${location.label}`)
      if (kind === 'pickup' && onPickup) marker.on('dragend', () => {
        const point = marker.getLatLng()
        marker.setLatLng([location.lat, location.lon])
        if (!busyRef.current) pickupHandler.current?.(point.lat, point.lng)
      })
    }
    for (const driver of scenario.candidates) {
      const route = catalog.routes.find(r => r.from_id === driver.origin_id && r.to_id === scenario.pickup_id)
      if (route) {
        L.polyline(route.geometry.coordinates.map(([lon, lat]) => [lat, lon]), {
          color: driver.driver_id === selected ? '#087f68' : '#506d7b', weight: driver.driver_id === selected ? 5 : 2,
          opacity: driver.driver_id === selected ? .95 : .22, dashArray: driver.driver_id === selected ? undefined : '5 7',
        }).addTo(layers.current)
      }
      const element = document.createElement('div')
      element.className = `driver-marker ${selected === driver.driver_id ? 'selected' : ''} ${!driver.online || !driver.idle ? 'unavailable' : ''}`
      const car = document.createElement('span'); car.innerHTML = carSvg
      const id = document.createElement('b'); id.textContent = driver.driver_id
      element.append(car, id)
      element.setAttribute('aria-label', `Xe ${driver.driver_id}`)
      const popup = document.createElement('div'); popup.textContent = `Xe ${driver.driver_id} · ETA ${driver.eta_s ?? 'thiếu'} s · tải ${driver.load ?? 'thiếu'}`
      const marker = L.marker(driverPosition(catalog, scenario, driver.driver_id, result, cursor, seconds), {
        icon: L.divIcon({ html: element, className: '', iconSize: [54, 38], iconAnchor: [27, 19] }), zIndexOffset: selected === driver.driver_id ? 500 : 0,
      }).bindPopup(popup).addTo(layers.current)
      markers.current.set(driver.driver_id, marker)
    }
  }, [catalog, scenario, result, cursor, hideDestination, !!onPickup, pickingBusy])

  useEffect(() => {
    markers.current.forEach((marker, id) => marker.setLatLng(driverPosition(catalog, scenario, id, result, cursor, seconds)))
  }, [catalog, scenario, result, cursor, seconds])

  return <section className={`map-shell ${onPickup ? 'pickable-map' : ''}`} aria-label="Bản đồ mô phỏng">
    <div ref={container} className="map-canvas" />
    <div className="map-location"><MapPin size={16}/><span>{catalog.region.name}</span><span className="live-tag">Bản đồ thật</span></div>
    {onPickup && <div className="pickup-map-hint"><MapPin size={16}/>{pickingBusy ? 'Đang lấy tuyến đường cho 3 xe…' : 'Bấm bản đồ hoặc kéo ghim để chọn điểm đón'}</div>}
    {pickingBusy && <div className="routing-overlay" role="status"><span className="routing-spinner"/><strong>Đang tính đường đến điểm đón</strong><span>Giữ nguyên A/B/C, cập nhật km và ETA một lần cho cả ba chính sách.</span></div>}
    {offline && <div className="map-offline" role="status"><WifiOff size={16}/><span>Chưa tải được nền bản đồ. Điểm, tuyến và mô phỏng vẫn hoạt động.</span><button onClick={() => { setOffline(false); tile.current?.redraw() }}>Thử lại</button></div>}
    <button className="map-recenter icon-button" aria-label="Đưa bản đồ về trung tâm" onClick={() => map.current?.setView(catalog.region.center, catalog.region.zoom)}><LocateFixed size={20}/></button>
    <div className="map-legend"><span><i className="legend-pin"/> Điểm đón</span><span><i className="legend-line"/> Tuyến đến đón</span><span><i className="legend-car"/> Xe giả lập</span></div>
  </section>
}
