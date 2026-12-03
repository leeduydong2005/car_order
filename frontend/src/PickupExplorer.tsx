import { useEffect, useMemo, useRef, useState } from 'react'
import { BarChart3, CarFront, CheckCircle2, Clock3, Download, Info, MapPin, Pause, Play, RotateCcw, SkipBack, SkipForward, Flag } from 'lucide-react'
import type { Catalog, Run } from './types'
import { api, downloadBase64, eventIndexAt, visibleState } from './simulation'
import { MapView } from './MapView'

export default function PickupExplorer({ baseCatalog, onStandard }: { baseCatalog: Catalog; onStandard: () => void }) {
  const initial = baseCatalog.locations.find(p => p.id === 'p1')!
  const [run, setRun] = useState<Run | null>(null)
  const [preparing, setPreparing] = useState(false)
  const [error, setError] = useState('')
  const [lat, setLat] = useState(initial.lat.toFixed(6))
  const [lon, setLon] = useState(initial.lon.toFixed(6))
  const [selected, setSelected] = useState(0)
  const [playback, setPlayback] = useState({ seconds: 0, cursor: 0, playing: false, speed: 5 })
  const generation = useRef(0)
  const alive = useRef(true)
  const prepareLock = useRef(false)
  const result = run?.results[selected] ?? null
  const scenario = run?.scenarios[0] ?? baseCatalog.scenarios[0]
  const catalog = useMemo(() => run?.map_context ? {
    ...baseCatalog,
    locations: [...baseCatalog.locations, ...run.map_context.locations],
    routes: [...baseCatalog.routes, ...run.map_context.routes],
  } : baseCatalog, [baseCatalog, run])
  const state = visibleState(result, playback.cursor)
  const activePickup = catalog.locations.find(p => p.id === scenario.pickup_id)!
  const latest = result?.decisions.filter(d => d.sequence <= (state.events.at(-1)?.sequence ?? 0)) ?? []
  const round = Math.max(0, ...latest.map(d => d.round_no))
  const rows = latest.filter(d => d.round_no === round)

  async function choosePickup(latitude: number, longitude: number) {
    if (prepareLock.current) return
    if (!Number.isFinite(latitude) || !Number.isFinite(longitude)) { setError('Nhập vĩ độ và kinh độ hợp lệ hoặc bấm một điểm trên bản đồ.'); return }
    const id = ++generation.current
    prepareLock.current = true
    setPreparing(true); setError(''); setPlayback(p => ({ ...p, playing: false }))
    try {
      const data = await api<Run>('pickup/compare', { lat: latitude, lon: longitude })
      if (!alive.current || generation.current !== id) return
      setRun(data); setSelected(0); setPlayback(p => ({ seconds: 0, cursor: Math.max(0, data.results[0].events.findIndex(e => e.event === 'decision')), playing: false, speed: p.speed }))
      const point = data.map_context!.locations[0]
      setLat(point.lat.toFixed(6)); setLon(point.lon.toFixed(6))
    } catch (e) {
      if (alive.current && generation.current === id) setError((e as Error).message)
    } finally {
      prepareLock.current = false
      if (alive.current && generation.current === id) setPreparing(false)
    }
  }

  useEffect(() => {
    alive.current = true
    // The initial exact pickup uses the prepared road snapshot, so startup is offline.
    void choosePickup(initial.lat, initial.lon)
    return () => { alive.current = false }
  }, [])
  useEffect(() => {
    if (!playback.playing || !result || preparing) return
    let frame = 0, previous: number | undefined
    const tick = (now: number) => {
      const delta = previous === undefined ? 0 : Math.min(.25, (now - previous) / 1000)
      previous = now
      setPlayback(p => {
        const seconds = Math.min(result.terminal_at_s, p.seconds + delta * p.speed)
        return { ...p, seconds, cursor: eventIndexAt(result.events, seconds), playing: seconds < result.terminal_at_s }
      })
      frame = requestAnimationFrame(tick)
    }
    frame = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(frame)
  }, [playback.playing, result, preparing])

  function selectPolicy(index: number) {
    setSelected(index)
    const r = run!.results[index]
    const firstDecision = r.events.findIndex(e => e.event === 'decision')
    setPlayback(p => ({ seconds: 0, cursor: Math.max(0, firstDecision), playing: false, speed: p.speed }))
  }
  function step(direction: number) {
    if (!result) return
    const cursor = Math.max(0, Math.min(result.events.length - 1, playback.cursor + direction))
    setPlayback(p => ({ ...p, cursor, seconds: result.events[cursor].at_s, playing: false }))
  }
  const chosen = rows.find(row => row.selected)
  const status = state.terminal ? baseCatalog.outcome_labels[result!.outcome] : state.accepted ? `Xe ${state.accepted.driver_id} đang đến đón` : state.offer ? `Đang mời xe ${state.offer.driver_id}` : chosen ? `${result?.policy}: chọn tài xế ${chosen.driver_id}` : 'Chọn một chính sách để xem quyết định'

  return <main className="pickup-explorer">
    <div className="page-heading"><div><span className="eyebrow">THỬ ĐIỂM ĐÓN · GIỮ NGUYÊN ĐỘI XE</span><h1>Đội xe cố định. Bạn chọn điểm đón.</h1><p className="muted">Bấm bất kỳ điểm gần đường trên bản đồ để xem A, B0 và B60 sẽ chọn ai.</p></div><button className="button secondary" onClick={onStandard}>Mở các ca kiểm thử</button></div>
    {error && <div className="pickup-error" role="alert"><Info size={18}/><span>{error}</span></div>}
    <div className="pickup-workspace">
      <aside className="panel fixed-fleet-panel"><div className="section-heading"><div><span className="eyebrow">ĐỘI XE KHÔNG THAY ĐỔI</span><h2>3 tài xế A / B / C</h2></div><CarFront size={24}/></div><p className="muted">Vị trí ban đầu, tải và phản hồi giữ nguyên khi bạn đổi điểm đón.</p>
        {scenario.candidates.map(d => {
          const origin = catalog.locations.find(l => l.id === d.origin_id)!
          const row = rows.find(r => r.driver_id === d.driver_id)
          const factor = run?.map_context?.fleet.find(f => f.driver_id === d.driver_id)?.eta_factor ?? (d.driver_id === 'A' ? 3 : 1)
          return <article className={`driver-card ${row?.selected ? 'chosen' : ''}`} key={d.driver_id} data-testid={`fixed-driver-${d.driver_id}`}><div className="driver-card-top"><span className="car-avatar"><CarFront size={20}/></span><strong>Tài xế {d.driver_id}</strong><span className="driver-status">Tải {d.load} cuốc</span></div><p>{origin.label}</p><div className="driver-stats"><span><strong>{run ? d.km ?? '—' : '…'}</strong> km</span><span><strong>{run ? d.eta_s ?? '—' : '…'}</strong> s ETA</span></div><p className="fleet-factor">Hệ số ETA {factor}× · nhận sau 10 s</p>{row && <p className="fixed-reason">{row.reason}</p>}</article>
        })}
        <div className="notice"><Info size={17}/><p>A giả định di chuyển chậm hơn (3×); B/C là 1×. ETA = thời gian tuyến × hệ số. Tải A/B/C là 2/4/1 cuốc. Đây là giả định cố định để so sánh chính sách, không phải giao thông trực tiếp.</p></div>
      </aside>
      <div className="pickup-map-column"><div className="panel selected-pickup"><div><span className="mini-label">ĐIỂM ĐÓN ĐÃ CHỐT</span><strong>{run ? activePickup.label : 'Đang chuẩn bị…'}</strong><span>{activePickup.lat.toFixed(6)}, {activePickup.lon.toFixed(6)}{run?.map_context ? ` · đưa về đường gần nhất: ${run.map_context.snap_distance_m} m` : ''}</span></div><MapPin size={23}/></div>
        <MapView catalog={catalog} scenario={scenario} result={result} cursor={playback.cursor} seconds={playback.seconds} onPickup={choosePickup} pickingBusy={preparing} hideDestination/>
        <form className="coordinate-form panel" onSubmit={e => { e.preventDefault(); if (!preparing) void choosePickup(Number(lat), Number(lon)) }}><label>Vĩ độ<input aria-label="Vĩ độ điểm đón" type="number" step="any" required value={lat} onChange={e => setLat(e.target.value)} disabled={preparing}/></label><label>Kinh độ<input aria-label="Kinh độ điểm đón" type="number" step="any" required value={lon} onChange={e => setLon(e.target.value)} disabled={preparing}/></label><button className="button primary" disabled={preparing}><MapPin size={17}/>{preparing ? 'Đang tính tuyến…' : 'Dùng điểm này'}</button><p className="footnote">Chọn trong bán kính 20 km quanh đội xe ở trung tâm TP.HCM. Điểm mới cần mạng để lấy đường bộ; không dùng khoảng cách đường thẳng làm km điều phối.</p></form>
      </div>
    </div>
    <section className="pickup-comparison" aria-label="So sánh lựa chọn tài xế"><div className="section-heading"><div><span className="eyebrow">CÙNG ĐIỂM ĐÓN · CÙNG ĐỘI XE</span><h2>Mỗi cách chọn sẽ mời ai?</h2><p className="muted">Chọn một thẻ để xem lý do và phát lại chuyển động trên bản đồ.</p></div>{run && <button className="button secondary" disabled={preparing} onClick={() => downloadBase64('du_lieu_dieu_phoi.zip', run.exports['du_lieu_dieu_phoi.zip'])}><Download size={17}/>Tải kết quả</button>}</div>
      <div className="pickup-policy-grid">{run?.results.map((r, index) => {
        const chosen = r.decisions.find(d => d.round_no === 1 && d.selected)
        return <button disabled={preparing} className={`panel pickup-policy-card ${selected === index ? 'active' : ''}`} key={r.policy} aria-label={`Xem cách ${r.policy}`} aria-pressed={selected === index} onClick={() => selectPolicy(index)}><span className="policy-tag">{r.policy}</span><h3>{r.policy === 'A' ? 'Gần nhất theo đường bộ' : r.policy === 'B0' ? 'ETA nhỏ nhất' : 'ETA trong ngưỡng, ít cuốc hơn'}</h3><strong className="policy-winner" data-testid={`winner-${r.policy}`}>{chosen ? `Tài xế ${chosen.driver_id}` : 'Không có xe phù hợp'}</strong>{chosen && <div className="driver-stats"><span>{chosen.km} km</span><span>{chosen.eta_s} s ETA</span><span>Tải {chosen.load}</span></div>}<p>{chosen?.reason ?? baseCatalog.outcome_labels[r.outcome]}</p>{selected === index && <span className="viewing-policy"><CheckCircle2 size={15}/>Đang xem trên bản đồ</span>}</button>
      })}</div>
      {!run && <div className="empty compact">Đang chuẩn bị các lựa chọn cho cùng một điểm đón…</div>}
    </section>
    {result && <section className="panel pickup-replay" aria-label="Phát lại đội xe cố định"><div className="section-heading"><div><span className="eyebrow">{result.policy} · NHẬT KÝ CỦA CÙNG SNAPSHOT</span><h2 aria-live="polite">{status}</h2></div><strong className="simulation-time">{playback.seconds.toFixed(1)}<small>giây mô phỏng</small></strong></div><div className="timeline"><div className="playback-buttons"><button className="icon-button" aria-label="Về đầu lựa chọn" disabled={preparing} onClick={() => setPlayback(p => ({ ...p, cursor: 0, seconds: 0, playing: false }))}><RotateCcw size={18}/></button><button className="icon-button" aria-label="Lùi sự kiện lựa chọn" disabled={preparing || playback.cursor === 0} onClick={() => step(-1)}><SkipBack size={18}/></button><button className="play-button" aria-label={playback.playing ? 'Tạm dừng xe' : 'Phát xe đến đón'} disabled={preparing} onClick={() => setPlayback(p => state.terminal ? { ...p, seconds: 0, cursor: 0, playing: true } : { ...p, playing: !p.playing })}>{playback.playing ? <Pause size={20}/> : <Play size={20}/>}</button><button className="icon-button" aria-label="Tiến sự kiện lựa chọn" disabled={preparing || playback.cursor >= result.events.length - 1} onClick={() => step(1)}><SkipForward size={18}/></button><button className="icon-button" aria-label="Kết thúc lựa chọn" disabled={preparing} onClick={() => setPlayback(p => ({ ...p, seconds: result.terminal_at_s, cursor: result.events.length - 1, playing: false }))}><Flag size={18}/></button></div><div className="timeline-slider"><input aria-label="Thời gian xe đến đón" type="range" min={0} max={result.terminal_at_s || 1} step=".1" disabled={preparing || result.terminal_at_s === 0} value={playback.seconds} onChange={e => { const seconds = e.target.valueAsNumber; setPlayback(p => ({ ...p, seconds, cursor: eventIndexAt(result.events, seconds), playing: false })) }}/><div><span>0 s · Gửi yêu cầu</span><span>{result.terminal_at_s} s · Kết thúc</span></div></div><label className="speed-select">Tốc độ<select aria-label="Tốc độ phát đội xe" value={playback.speed} onChange={e => setPlayback(p => ({ ...p, speed: Number(e.target.value) }))}>{[1, 5, 10].map(s => <option key={s} value={s}>{s}×</option>)}</select></label></div><div className="pickup-event-strip">{state.events.map(e => <span key={e.sequence}><time>{e.at_s} s</time>{baseCatalog.event_labels[e.event]}{e.driver_id ? ` · ${e.driver_id}` : ''}</span>)}</div>{state.terminal && <div className="notice"><Clock3 size={17}/><p>Kết quả {result.policy}: {baseCatalog.outcome_labels[result.outcome]} · T1 = {result.T1_s ?? '—'} s · T2 = {result.T2_s ?? '—'} s · T = {result.T_s ?? '—'} s. Đổi chính sách không gọi lại tuyến và không đổi đội xe.</p></div>}</section>}
  </main>
}
