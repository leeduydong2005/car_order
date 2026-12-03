import { useEffect, useRef, useState } from 'react'
import { Activity, BarChart3, BookOpen, CarFront, Check, CheckCircle2, Clock3, Download, FileJson, Flag, Info, MapPin, Pause, Pencil, Play, RotateCcw, Route, Settings2, SkipBack, SkipForward, SlidersHorizontal, X } from 'lucide-react'
import type { Catalog, Policy, Run, Scenario } from './types'
import { api, downloadBase64, eventIndexAt, visibleState } from './simulation'
import { MapView } from './MapView'
import { Editor } from './Editor'
import { Analysis, ScenarioLibrary } from './Analysis'
import PickupExplorer from './PickupExplorer'

type Page = 'pickup' | 'ride' | 'compare' | 'library' | 'process'
type Playback = { seconds: number; cursor: number; playing: boolean; speed: number }
const STORAGE = 'car-order.scenarios.v1'
const initialPlayback: Playback = { seconds: 0, cursor: 0, playing: false, speed: 5 }
const policyOptions = [{ id: 'A', title: 'Gần nhất', detail: 'Ưu tiên km đường bộ' }, { id: 'B0', title: 'Nhanh nhất', detail: 'ETA thấp nhất, rồi tải' }, { id: 'B60', title: 'Cân bằng', detail: 'Ngưỡng ETA + tải' }]

export default function App() {
  const [catalog, setCatalog] = useState<Catalog | null>(null)
  const [selected, setSelected] = useState<Scenario | null>(null)
  const [saved, setSaved] = useState<Scenario[]>([])
  const [page, setPage] = useState<Page>('pickup')
  const [policy, setPolicy] = useState('B60')
  const [delta, setDelta] = useState(60)
  const [run, setRun] = useState<Run | null>(null)
  const [resultIndex, setResultIndex] = useState(0)
  const [playback, setPlayback] = useState<Playback>(initialPlayback)
  const [editor, setEditor] = useState<Scenario | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [toast, setToast] = useState('')
  const [inspector, setInspector] = useState<'decision' | 'events'>('decision')
  const [mobilePanel, setMobilePanel] = useState<'booking' | 'inspector' | 'playback' | null>(null)
  const importInput = useRef<HTMLInputElement>(null)
  const eventList = useRef<HTMLDivElement>(null)
  const result = run?.results[resultIndex] ?? null
  const scenario = result ? run!.scenarios.find(s => s.id === result.case_id)! : selected
  const state = visibleState(result, playback.cursor)

  useEffect(() => {
    api<Catalog>('catalog').then(c => {
      setCatalog(c); setSelected(c.scenarios[0])
      try {
        const data = JSON.parse(localStorage.getItem(STORAGE) ?? '[]')
        if (Array.isArray(data)) {
          Promise.all(data.map(s => api<Scenario>('scenarios/validate', s).catch(() => null))).then(items => setSaved(items.filter((s): s is Scenario => s !== null)))
        }
      } catch { setToast('Không đọc được thư viện đã lưu. Bạn vẫn có thể nhập lại file JSON.') }
    }).catch(e => setError(e.message))
  }, [])

  useEffect(() => {
    if (!playback.playing || !result) return
    let frame = 0
    let previous: number | undefined
    function tick(now: number) {
      const elapsed = previous === undefined ? 0 : Math.min((now - previous) / 1000, .25)
      previous = now
      setPlayback(p => {
        if (!p.playing) return p
        const seconds = Math.min(result!.terminal_at_s, p.seconds + elapsed * p.speed)
        return { ...p, seconds, cursor: eventIndexAt(result!.events, seconds), playing: seconds < result!.terminal_at_s }
      })
      frame = requestAnimationFrame(tick)
    }
    frame = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(frame)
  }, [playback.playing, result])

  useEffect(() => { if (toast) { const timer = setTimeout(() => setToast(''), 4500); return () => clearTimeout(timer) } }, [toast])
  useEffect(() => { if (eventList.current) eventList.current.scrollTop = eventList.current.scrollHeight }, [playback.cursor, inspector])
  useEffect(() => {
    if (!editor && !mobilePanel) return
    const onKey = (event: KeyboardEvent) => { if (event.key === 'Escape') { setEditor(null); setMobilePanel(null) } }
    const before = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    window.addEventListener('keydown', onKey)
    return () => { document.body.style.overflow = before; window.removeEventListener('keydown', onKey) }
  }, [editor, mobilePanel])

  function clearRun() { setRun(null); setResultIndex(0); setPlayback(p => ({ ...initialPlayback, speed: p.speed })); setError('') }
  function choose(s: Scenario) { setSelected(s); clearRun(); setPage('ride') }
  function copy(s: Scenario) { setMobilePanel(null); setPlayback(p => ({ ...p, playing: false })); setEditor({ ...structuredClone(s), id: `custom-${crypto.randomUUID()}`, title: `${s.title} · bản sao` }) }
  function edit(s: Scenario) { setMobilePanel(null); setPlayback(p => ({ ...p, playing: false })); setEditor(structuredClone(s)) }
  function store(items: Scenario[]) {
    setSaved(items)
    try { localStorage.setItem(STORAGE, JSON.stringify(items)); return true } catch { return false }
  }
  function save(s: Scenario) { const persisted = store([...saved.filter(item => item.id !== s.id), s]); choose(s); setEditor(null); setToast(persisted ? 'Đã lưu kịch bản trên trình duyệt này.' : 'Đang giữ kịch bản trong bộ nhớ. Trình duyệt không lưu được; hãy xuất JSON để giữ bản sao.') }
  function exportScenario(s: Scenario) {
    const url = URL.createObjectURL(new Blob([JSON.stringify(s, null, 2)], { type: 'application/json;charset=utf-8' }))
    const link = document.createElement('a'); link.href = url; link.download = `kich-ban-${s.id}.json`; link.click()
    setTimeout(() => URL.revokeObjectURL(url), 1000)
  }
  async function importScenario(file: File) {
    try {
      if (file.size > 1_000_000) throw new Error('File kịch bản vượt quá 1 MB.')
      const raw = JSON.parse(await file.text())
      const document = await api<Scenario>('scenarios/validate', raw)
      document.id = `custom-${crypto.randomUUID()}`
      save(document)
      setToast('Đã nhập kịch bản. Tám ca gốc được giữ nguyên.')
    } catch (e) { setError(`Không thể nhập kịch bản: ${(e as Error).message}`) }
  }
  async function execute(mode: 'single' | 'compare' | 'suite') {
    if (!selected) return
    setBusy(true); setError(''); setPlayback(p => ({ ...p, playing: false }))
    try {
      const config: Policy = { rule: policy === 'A' ? 'A' : 'B', delta_s: policy === 'A' || policy === 'B0' ? 0 : policy === 'B60' ? 60 : delta }
      const payload = mode === 'single' ? { scenario: selected, policy: config } : mode === 'suite' ? { suite: true } : { scenario: selected }
      const data = await api<Run>(mode === 'single' ? 'simulate' : 'compare', payload)
      setRun(data); setResultIndex(0)
      if (mode !== 'single') setPolicy('A')
      setPlayback(p => ({ ...initialPlayback, speed: p.speed, playing: mode === 'single' }))
      setPage(mode === 'single' ? 'ride' : 'compare')
      setMobilePanel(mode === 'single' && matchMedia('(max-width:760px)').matches ? 'playback' : null)
    } catch (e) { setError((e as Error).message) } finally { setBusy(false) }
  }
  function explore(index: number) {
    const r = run!.results[index]
    setPolicy(policyOptions.some(p => p.id === r.policy) ? r.policy : 'custom')
    setDelta(r.delta_s)
    setSelected(run!.scenarios.find(s => s.id === r.case_id)!)
    setResultIndex(index); setPlayback(p => ({ ...initialPlayback, speed: p.speed })); setPage('ride')
  }
  function step(direction: number) {
    if (!result) return
    const cursor = Math.max(0, Math.min(result.events.length - 1, playback.cursor + direction))
    setPlayback(p => ({ ...p, playing: false, cursor, seconds: result.events[cursor].at_s }))
  }
  function changeLocation(key: 'pickup_id' | 'destination_id', value: string) {
    if (!scenario || !catalog) return
    const doc = structuredClone(scenario)
    if (key === 'pickup_id' && value === doc.destination_id) doc.destination_id = catalog.locations.find(l => l.kind === 'pickup' && l.id !== value)!.id
    if (key === 'destination_id' && value === doc.pickup_id) return
    doc[key] = value
    doc.id = `custom-${crypto.randomUUID()}`
    doc.title = scenario.title.includes('tùy chỉnh') ? scenario.title : `${scenario.title} · tùy chỉnh`
    setSelected(doc); clearRun()
    setToast('Điểm đã đổi; km/ETA giả định được giữ nguyên. Có thể lấy thông số tuyến trong trình sửa.')
  }

  if (!catalog || !scenario) return <main className="boot"><div className="brand-icon"><CarFront size={29}/></div><h1>Car Order</h1><p>{error || 'Đang chuẩn bị bản đồ và các tình huống…'}</p>{error && <button className="button primary" onClick={() => location.reload()}>Thử lại</button>}</main>
  const builtin = catalog.scenarios.some(s => s.id === scenario.id)
  const latestDecisions = result?.decisions.filter(d => d.sequence <= (state.events.at(-1)?.sequence ?? 0)) ?? []
  const round = Math.max(0, ...latestDecisions.map(d => d.round_no))
  const decisions = latestDecisions.filter(d => d.round_no === round)
  const picked = decisions.find(d => d.selected)
  const status = state.terminal ? catalog.outcome_labels[result!.outcome] : state.accepted ? 'Tài xế đang đến đón' : state.offer ? `Đang mời xe ${state.offer.driver_id}` : result ? 'Bắt đầu tìm xe' : 'Sẵn sàng đặt xe'
  const pickup = catalog.locations.find(l => l.id === scenario.pickup_id)!
  const destination = catalog.locations.find(l => l.id === scenario.destination_id)!
  const acceptedDriver = scenario.candidates.find(d => d.driver_id === state.accepted?.driver_id)

  return <div className="app-layout">
    <header className="topbar"><a className="brand" href="#" onClick={e => { e.preventDefault(); setPage('pickup') }}><span className="brand-icon"><CarFront size={23}/></span><span>car<span className="brand-light">order</span><small>PHÒNG MÔ PHỎNG</small></span></a><nav aria-label="Điều hướng chính">{([{ id: 'pickup', icon: MapPin, label: 'Chọn điểm đón' }, { id: 'ride', icon: CarFront, label: 'Ca kiểm thử' }, { id: 'compare', icon: BarChart3, label: 'So sánh' }, { id: 'library', icon: BookOpen, label: 'Kịch bản' }, { id: 'process', icon: Route, label: 'Quy trình' }] as const).map(({ id, icon: Icon, label }) => <button key={id} className={page === id ? 'active' : ''} onClick={() => { setPage(id); setPlayback(p => ({ ...p, playing: false })) }}><Icon size={17}/><span>{label}</span></button>)}</nav><span className="environment"><span className="status-dot"/>Môi trường mô phỏng</span></header>
    {error && <div className="app-error" role="alert"><Info size={19}/><span>{error}</span><button className="icon-button" aria-label="Đóng thông báo lỗi" onClick={() => setError('')}><X size={18}/></button></div>}
    {page === 'pickup' && <PickupExplorer baseCatalog={catalog} onStandard={() => { choose(catalog.scenarios[0]); setMobilePanel(null) }}/>}
    {page === 'ride' && <main className="ride-page">
      <div className="page-heading"><div><div className="eyebrow">ĐẶT XE · QUAN SÁT · HIỂU QUYẾT ĐỊNH</div><h1>Một chuyến xe. Nhiều cách điều phối.</h1><p className="muted">Tạo một giả định, xem hệ thống chọn ai và điều gì xảy ra tiếp theo.</p></div><button className="button secondary" onClick={() => execute('compare')} disabled={busy}><BarChart3 size={17}/>So sánh chính sách</button></div>
      <div className="workspace">
        <aside className={`booking-panel panel ${mobilePanel === 'booking' ? 'mobile-open' : ''}`}><div className="mobile-panel-heading"><b>Thiết lập yêu cầu</b><button className="icon-button" aria-label="Đóng bảng đặt xe" onClick={() => setMobilePanel(null)}><X size={19}/></button></div><div className="booking-title"><CarFront size={22}/><div><h2>Chuyến xe của bạn</h2><span>{scenario.required_vehicle === 'car' ? 'Ô tô' : 'Xe máy giả lập'} · Điểm đến để tham khảo</span></div></div>
          <div className="location-inputs"><label><span className="point-icon pickup"/><span className="input-content"><span>ĐIỂM ĐÓN</span><select aria-label="Điểm đón" value={scenario.pickup_id} onChange={e => changeLocation('pickup_id', e.target.value)}>{catalog.locations.filter(l => l.kind === 'pickup').map(l => <option key={l.id} value={l.id}>{l.label}</option>)}</select></span></label><label><Flag size={16}/><span className="input-content"><span>ĐIỂM ĐẾN THAM KHẢO</span><select aria-label="Điểm đến tham khảo" value={scenario.destination_id} onChange={e => changeLocation('destination_id', e.target.value)}>{catalog.locations.filter(l => l.kind === 'pickup' && l.id !== scenario.pickup_id).map(l => <option key={l.id} value={l.id}>{l.label}</option>)}</select></span></label></div>
          <div className="section-heading tight"><h3>Cách điều phối</h3><SlidersHorizontal size={16}/></div><div className="policy-options">{policyOptions.map(p => <button key={p.id} className={`policy-option ${policy === p.id ? 'selected' : ''}`} onClick={() => { setPolicy(p.id); clearRun() }} aria-pressed={policy === p.id}><span className="policy-icon">{p.id}</span><span><strong>{p.title}</strong><small>{p.detail}</small></span><span className="radio-circle">{policy === p.id && <span/>}</span></button>)}</div>
          <div className="custom-threshold"><label htmlFor="delta">Ngưỡng Δ tùy chỉnh <span>(s)</span></label><input id="delta" type="number" aria-label="Ngưỡng Delta" min={0} step={1} value={delta} onChange={e => { setDelta(e.target.valueAsNumber); setPolicy('custom'); clearRun() }}/></div><div className="preset-row">{[0, 29, 30, 60].map(d => <button key={d} className={policy === 'custom' && delta === d ? 'active' : ''} onClick={() => { setDelta(d); setPolicy('custom'); clearRun() }}>Δ {d}</button>)}</div>
          <div className="booking-summary"><span><Clock3 size={15}/>Hạn tìm</span><strong>{scenario.search_limit_s} s</strong><span><CarFront size={15}/>Xe trong kịch bản</span><strong>{scenario.candidates.length}</strong></div>
          <button className="button primary book-button" onClick={() => execute('single')} disabled={busy || (policy === 'custom' && (!Number.isInteger(delta) || delta < 0))}><CarFront size={19}/>{busy ? 'Đang mô phỏng…' : 'Đặt xe mô phỏng'}</button><p className="footnote centered">Kết thúc tại lúc đón khách. Mọi hành vi tài xế được cấu hình trước.</p>
        </aside>
        <div className="map-column"><div className="scenario-strip"><div><span className="mini-label">TÌNH HUỐNG ĐANG XEM</span><select aria-label="Tình huống đang xem" value={scenario.id} onChange={e => { const value = [...catalog.scenarios, ...saved].find(s => s.id === e.target.value); if (value) choose(value) }}>
          {!catalog.scenarios.some(s => s.id === scenario.id) && !saved.some(s => s.id === scenario.id) && <option value={scenario.id}>{scenario.title}</option>}
          <optgroup label="Tám ca chuẩn">{catalog.scenarios.map(s => <option key={s.id} value={s.id}>Ca {s.id} · {s.title}</option>)}</optgroup>{saved.length > 0 && <optgroup label="Của bạn">{saved.map(s => <option key={s.id} value={s.id}>{s.title}</option>)}</optgroup>}
        </select></div><button className="icon-button" aria-label="Sửa tình huống" title={builtin ? 'Tạo bản sao để chỉnh sửa' : 'Sửa kịch bản'} onClick={() => builtin ? copy(scenario) : edit(scenario)}><Settings2 size={20}/></button></div>
          <MapView catalog={catalog} scenario={scenario} result={result} cursor={playback.cursor} seconds={playback.seconds}/>
          <div className="map-caption"><Info size={14}/><span>Địa lý thật · xe giả lập · km/ETA theo kịch bản. Tuyến lưu sẵn minh họa đường đến đón.</span></div>
        </div>
        <aside className={`inspector panel ${mobilePanel === 'inspector' ? 'mobile-open' : ''}`}><div className="mobile-panel-heading"><b>Diễn biến điều phối</b><button className="icon-button" aria-label="Đóng bảng diễn biến" onClick={() => setMobilePanel(null)}><X size={19}/></button></div><div className="inspector-header"><span className="mini-label">ĐIỀU PHỐI TRỰC TIẾP</span><div className="inspector-tabs"><button className={inspector === 'decision' ? 'active' : ''} onClick={() => setInspector('decision')}>Quyết định</button><button className={inspector === 'events' ? 'active' : ''} onClick={() => setInspector('events')}>Nhật ký{result && <span>{state.events.length}</span>}</button></div></div>
          {inspector === 'decision' ? <div className="decision-content"><div className="decision-context"><span>{result?.policy ?? (policy === 'custom' ? `B${delta}` : policy)}</span><p>{round ? `Lượt xét ${round} · t=${decisions[0]?.at_s} s` : 'Snapshot trước khi đặt'}</p></div>
            {scenario.candidates.length === 0 ? <div className="empty compact">Không có ứng viên trong kịch bản này.</div> : scenario.candidates.map(d => { const row = decisions.find(row => row.driver_id === d.driver_id); return <div className={`driver-card ${row?.selected ? 'chosen' : ''}`} key={d.driver_id}><div className="driver-card-top"><span className="car-avatar"><CarFront size={19}/></span><strong>Xe {d.driver_id}</strong><span className={`driver-status ${row ? row.selected ? 'chosen' : !row.eligible || !row.within_threshold ? 'excluded' : '' : ''}`}>{row ? row.selected ? 'Được chọn' : row.eligible && row.within_threshold ? 'Ứng viên' : 'Bị loại' : 'Chưa xét'}</span></div><div className="driver-stats"><span><strong>{d.km ?? '—'}</strong> km</span><span><strong>{d.eta_s ?? '—'}</strong> s ETA</span><span><strong>{d.load ?? '—'}</strong> cuốc</span></div>{row && <p>{row.reason}</p>}</div> })}
            {picked && <div className="selection-reason"><CheckCircle2 size={18}/><div><strong>Vì sao xe {picked.driver_id}?</strong><p>{picked.reason}</p>{picked.threshold_s !== null && <span>Ngưỡng: {picked.eta_min_s} + {result?.delta_s} = {picked.threshold_s} s</span>}</div></div>}
            <p className="footnote">Bộ chọn chỉ biết km, ETA, tải và điều kiện xe. Thời gian đi thực tế chưa được dùng để quyết định.</p>
          </div> : <div ref={eventList} className="event-list">{state.events.length ? state.events.map(e => <div className={`event-row ${e.sequence === state.events.at(-1)?.sequence ? 'current' : ''}`} key={e.sequence}><span className="event-dot"/><div><div><strong>{catalog.event_labels[e.event]}</strong><time>{e.at_s} s</time></div><small>#{e.sequence}{e.driver_id ? ` · Xe ${e.driver_id}` : ''}{e.expires_at_s !== undefined ? ` · hết hạn @${e.expires_at_s}` : ''}</small></div></div>) : <div className="empty compact"><Activity size={28}/><p>Đặt xe để bắt đầu ghi sự kiện.</p></div>}</div>}
        </aside>
      </div>
      <section className={`playback panel ${mobilePanel === 'playback' ? 'mobile-open' : ''}`} aria-label="Điều khiển mô phỏng"><div className="mobile-panel-heading"><b>Phát lại mô phỏng</b><button className="icon-button" aria-label="Đóng bảng phát lại" onClick={() => setMobilePanel(null)}><X size={19}/></button></div><div className={`playback-status ${state.terminal ? 'ended' : ''}`}><span className="status-icon">{state.terminal ? <Check size={23}/> : state.accepted ? <CarFront size={23}/> : <Activity size={23}/>}</span><div><span className="mini-label">{result ? 'TRẠNG THÁI TẠI THỜI ĐIỂM ĐANG XEM' : 'MÔ PHỎNG SẴN SÀNG'}</span><h3 aria-live="polite">{status}</h3>{state.accepted && <p>Xe {state.accepted.driver_id} · nhận @ {state.accepted.at_s} s · ETA dự báo {acceptedDriver?.eta_s ?? '—'} s</p>}</div><strong className="simulation-time" data-testid="simulation-time">{playback.seconds.toFixed(1)}<small>giây mô phỏng</small></strong></div>
        <div className="timeline"><div className="playback-buttons"><button className="icon-button" aria-label="Về đầu" disabled={!result} onClick={() => setPlayback(p => ({ ...p, seconds: 0, cursor: 0, playing: false }))}><RotateCcw size={18}/></button><button className="icon-button" aria-label="Lùi một sự kiện" disabled={!result || playback.cursor === 0} onClick={() => step(-1)}><SkipBack size={18}/></button><button className="play-button" aria-label={playback.playing ? 'Tạm dừng' : 'Phát mô phỏng'} disabled={!result} onClick={() => setPlayback(p => p.playing ? { ...p, playing: false } : state.terminal ? { ...initialPlayback, speed: p.speed, playing: true } : { ...p, playing: true })}>{playback.playing ? <Pause size={21}/> : <Play size={21}/>}</button><button className="icon-button" aria-label="Tiến một sự kiện" disabled={!result || playback.cursor >= result.events.length - 1} onClick={() => step(1)}><SkipForward size={18}/></button><button className="icon-button" aria-label="Đến kết thúc" disabled={!result} onClick={() => result && setPlayback(p => ({ ...p, cursor: result.events.length - 1, seconds: result.terminal_at_s, playing: false }))}><Flag size={18}/></button></div>
          <div className="timeline-slider"><input type="range" aria-label="Thời gian mô phỏng" min={0} max={result?.terminal_at_s || 1} step="0.1" value={playback.seconds} disabled={!result || result.terminal_at_s === 0} onChange={e => { const seconds = e.target.valueAsNumber; setPlayback(p => ({ ...p, seconds, cursor: eventIndexAt(result!.events, seconds), playing: false })) }}/><div><span>Đặt xe · 0 s</span><span>{result ? `Kết thúc · ${result.terminal_at_s} s` : 'Đang chờ một yêu cầu'}</span></div></div><label className="speed-select">Tốc độ<select aria-label="Tốc độ mô phỏng" value={playback.speed} onChange={e => setPlayback(p => ({ ...p, speed: Number(e.target.value) }))}>{[1, 5, 10].map(n => <option key={n} value={n}>{n}×</option>)}</select></label></div>
      </section>
      <div className="under-map"><div><span className="mini-label">TÌNH HUỐNG</span><p>{scenario.description || `${pickup.label} đến ${destination.label} · ${scenario.candidates.length} xe giả lập.`}</p></div><div className="button-row"><button className="text-button" onClick={() => builtin ? copy(scenario) : edit(scenario)}><Pencil size={15}/>{builtin ? 'Tạo biến thể' : 'Sửa kịch bản'}</button><button className="text-button" onClick={() => { choose(catalog.scenarios[0]); setPolicy('B60'); setDelta(60) }}><RotateCcw size={15}/>Khôi phục bộ gốc</button></div></div>
      {state.terminal && result && <section className="completion panel"><div className="section-heading"><div><span className="eyebrow">YÊU CẦU ĐÃ KẾT THÚC</span><h2>{catalog.outcome_labels[result.outcome]}</h2></div><button className="button secondary" onClick={() => downloadBase64('du_lieu_dieu_phoi.zip', run!.exports['du_lieu_dieu_phoi.zip'])}><Download size={17}/>Tải dữ liệu lần chạy</button></div><div className="completion-metrics"><div><span>T1 · Đặt đến nhận</span><strong>{result.T1_s !== null ? `${result.T1_s} s` : 'Chưa xác định'}</strong></div><div><span>T2 · Nhận đến đón</span><strong>{result.T2_s !== null ? `${result.T2_s} s` : 'Chưa xác định'}</strong></div><div><span>T · Tổng chờ đón</span><strong>{result.T_s !== null ? `${result.T_s} s` : 'Chưa xác định'}</strong></div><div><span>Lời mời đã gửi</span><strong>{result.offer_count}</strong></div></div><details><summary>Điều xảy ra sau đó · dữ liệu hành vi tiềm năng</summary><p className="muted">Các giá trị này thuộc bộ thực thi sự kiện, không thuộc dữ liệu đầu vào của bộ chọn xe.</p><div className="table-scroll"><table><thead><tr><th>Xe</th><th>ETA (s)</th><th>Trễ trả lời (s)</th><th>Phản hồi</th><th>Đi thực tế (s)</th></tr></thead><tbody>{scenario.candidates.map(d => <tr key={d.driver_id}><td>{d.driver_id}</td><td>{d.eta_s ?? '—'}</td><td>{d.reply_s}</td><td>{d.accepts ? 'Nhận' : 'Từ chối'}</td><td>{d.travel_s}</td></tr>)}</tbody></table></div><p className="footnote">Khách hủy: {scenario.cancel_at_s === null ? 'không có' : `@${scenario.cancel_at_s} s nếu chưa kết thúc`}. Tại cùng giây: hủy, hạn tìm, hết hạn offer, phản hồi; hủy thắng khi trùng giờ đón.</p></details></section>}
    </main>}
    {page === 'ride' && <>{mobilePanel && <button className="mobile-sheet-backdrop" aria-label="Đóng bảng điều khiển" onClick={() => setMobilePanel(null)}/>}<div className="mobile-actionbar" aria-label="Bảng điều khiển điện thoại"><button className={mobilePanel === 'booking' ? 'active' : ''} onClick={() => setMobilePanel(p => p === 'booking' ? null : 'booking')}><CarFront size={19}/>Chuyến xe</button><button className={mobilePanel === 'inspector' ? 'active' : ''} onClick={() => setMobilePanel(p => p === 'inspector' ? null : 'inspector')}><Activity size={19}/>Diễn biến</button><button className={mobilePanel === 'playback' ? 'active' : ''} onClick={() => setMobilePanel(p => p === 'playback' ? null : 'playback')}><Play size={19}/>Phát lại</button></div></>}
    {page === 'compare' && <Analysis run={run} catalog={catalog} busy={busy} onCompare={() => execute('compare')} onSuite={() => execute('suite')} onExplore={explore}/>}
    {page === 'library' && <ScenarioLibrary builtins={catalog.scenarios} saved={saved} onChoose={choose} onEdit={s => catalog.scenarios.some(c => c.id === s.id) ? copy(s) : edit(s)} onExport={exportScenario} onDelete={s => { store(saved.filter(item => item.id !== s.id)); if (selected?.id === s.id) choose(catalog.scenarios[0]); setToast('Đã xóa kịch bản khỏi thư viện trình duyệt.') }} onImport={() => importInput.current?.click()}/>}
    {page === 'process' && <main className="process-page"><div className="page-heading"><div><span className="eyebrow">LOGIC ĐẰNG SAU CHUYẾN XE</span><h1>Từ lời mời đến điểm đón.</h1><p className="muted">BPMN mô tả vòng mời lại, hạn tìm và nhánh hủy trước/sau ghép.</p></div><a className="button secondary" href="/assets/dispatch.bpmn" download><Download size={17}/>Tải BPMN 2.0</a></div><article className="panel"><iframe title="Sơ đồ BPMN" src="/process" className="process-frame"/><div className="notice"><Info size={18}/><p>Ca 3: hết hạn C rồi mời B. Ca 7: đã ghép nhưng chưa đón. Ca 8: ba lời mời và hết hạn tìm @60. Quy tắc khi trùng giờ được thực thi bởi engine Python.</p></div></article></main>}
    {editor && <Editor initial={editor} catalog={catalog} onClose={() => setEditor(null)} onSave={save}/>}
    {toast && <div className="toast" role="status"><CheckCircle2 size={19}/>{toast}</div>}
    <input ref={importInput} type="file" accept=".json,application/json" hidden aria-label="Nhập file kịch bản" onChange={e => { const file = e.target.files?.[0]; if (file) void importScenario(file); e.target.value = '' }}/>
    <footer className="site-footer"><span><CarFront size={15}/>car order · Mô phỏng điều phối</span><span>Bản đồ thật. Dữ liệu và tài xế giả lập.</span><button className="text-button" onClick={() => importInput.current?.click()}><FileJson size={14}/>Nhập JSON</button></footer>
  </div>
}
