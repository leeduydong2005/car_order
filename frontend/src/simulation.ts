import type { Catalog, Event, Result, Route, Scenario } from './types'

export function eventIndexAt(events: Event[], seconds: number): number {
  let index = 0
  events.forEach((event, i) => { if (event.at_s <= seconds) index = i })
  return index
}

export function visibleState(result: Result | null, cursor: number) {
  const events = result?.events.slice(0, cursor + 1) ?? []
  let offer: Event | null = null
  let accepted: Event | null = null
  for (const event of events) {
    if (event.event === 'offer_sent') offer = event
    if (['offer_expired', 'offer_rejected', 'offer_accepted', 'terminal'].includes(event.event)) offer = null
    if (event.event === 'offer_accepted') accepted = event
  }
  return { events, offer, accepted, terminal: events.some(e => e.event === 'terminal') }
}

function segmentLength(a: [number, number], b: [number, number]) {
  const rad = Math.PI / 180
  const p = Math.sin((b[1] - a[1]) * rad / 2) ** 2 + Math.cos(a[1] * rad) * Math.cos(b[1] * rad) * Math.sin((b[0] - a[0]) * rad / 2) ** 2
  return 6371000 * 2 * Math.atan2(Math.sqrt(p), Math.sqrt(Math.max(0, 1 - p)))
}

export function alongRoute(route: Route, fraction: number): [number, number] {
  const points = route.geometry.coordinates
  if (points.length < 2) throw new Error('Tuyến đường cần ít nhất hai tọa độ.')
  const lengths = points.slice(1).map((point, i) => segmentLength(points[i], point))
  let remaining = lengths.reduce((a, b) => a + b, 0) * Math.max(0, Math.min(1, fraction))
  for (let i = 0; i < lengths.length; i++) {
    if (remaining <= lengths[i] && lengths[i] > 0) {
      const t = remaining / lengths[i]
      return [points[i][1] + (points[i + 1][1] - points[i][1]) * t, points[i][0] + (points[i + 1][0] - points[i][0]) * t]
    }
    remaining -= lengths[i]
  }
  return [points.at(-1)![1], points.at(-1)![0]]
}

export function driverPosition(catalog: Catalog, scenario: Scenario, driverId: string, result: Result | null, cursor: number, seconds: number): [number, number] {
  const driver = scenario.candidates.find(d => d.driver_id === driverId)!
  const location = catalog.locations.find(p => p.id === driver.origin_id)!
  const state = visibleState(result, cursor)
  if (state.accepted?.driver_id !== driverId) return [location.lat, location.lon]
  const route = catalog.routes.find(r => r.from_id === driver.origin_id && r.to_id === scenario.pickup_id)!
  const at = state.terminal && result ? Math.min(seconds, result.terminal_at_s) : seconds
  const fraction = driver.travel_s === 0 ? 1 : (at - state.accepted.at_s) / driver.travel_s
  return alongRoute(route, fraction)
}

export function downloadBase64(name: string, data: string) {
  const bytes = Uint8Array.from(atob(data), char => char.charCodeAt(0))
  const url = URL.createObjectURL(new Blob([bytes], { type: name.endsWith('.zip') ? 'application/zip' : 'text/csv;charset=utf-8' }))
  const link = document.createElement('a')
  link.href = url; link.download = name; link.click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}

export async function api<T>(path: string, body?: unknown): Promise<T> {
  const response = await fetch(`/api/${path}`, body === undefined ? undefined : { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
  if (!response.ok) {
    const payload = await response.json().catch(() => ({}))
    const detail = typeof payload.detail === 'string' ? payload.detail : Array.isArray(payload.detail) ? payload.detail.map((d: { loc: string[]; msg: string }) => `${d.loc.join('.')}: ${d.msg}`).join('; ') : 'Không thể xử lý yêu cầu.'
    throw new Error(detail)
  }
  return response.json()
}

export function scenarioError(s: Scenario, catalog: Catalog): string | null {
  if (s.version !== 1 || !s.id?.trim() || !s.title?.trim()) return 'Kịch bản cần phiên bản 1, mã và tên.'
  const pickups = catalog.locations.filter(l => l.kind === 'pickup').map(l => l.id)
  if (!pickups.includes(s.pickup_id) || !pickups.includes(s.destination_id) || s.pickup_id === s.destination_id) return 'Chọn hai địa điểm mẫu khác nhau.'
  if (!Array.isArray(s.candidates) || s.candidates.length > 100) return 'Kịch bản cho phép tối đa 100 tài xế.'
  const ids = s.candidates.map(d => d.driver_id)
  if (ids.some(id => !id || /\s/.test(id)) || new Set(ids).size !== ids.length) return 'Mã tài xế phải khác rỗng, không có khoảng trắng và không trùng nhau.'
  if (![s.search_limit_s, s.offer_limit_s].every(n => Number.isInteger(n) && n > 0)) return 'Hạn tìm và hạn lời mời phải là số nguyên dương.'
  if (s.cancel_at_s !== null && (!Number.isInteger(s.cancel_at_s) || s.cancel_at_s < 0)) return 'Giờ hủy phải là số nguyên không âm hoặc để trống.'
  for (const d of s.candidates) {
    if (![d.reply_s, d.travel_s].every(n => Number.isInteger(n) && n >= 0)) return `Xe ${d.driver_id}: thời gian trả lời/đi thực tế phải là số nguyên không âm.`
    if (!catalog.routes.some(r => r.from_id === d.origin_id && r.to_id === s.pickup_id)) return `Thiếu tuyến đến điểm đón cho xe ${d.driver_id}.`
  }
  return null
}
