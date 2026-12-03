import { useEffect, useRef, useState } from 'react'
import { Plus, Save, Trash2, X, Route as RouteIcon, Info } from 'lucide-react'
import type { Catalog, Driver, Scenario } from './types'
import { api, scenarioError } from './simulation'

export function Editor({ initial, catalog, onClose, onSave }: { initial: Scenario; catalog: Catalog; onClose: () => void; onSave: (s: Scenario) => void }) {
  const [draft, setDraft] = useState<Scenario>(() => structuredClone(initial))
  const [error, setError] = useState('')
  const [saving, setSaving] = useState(false)
  const dialog = useRef<HTMLElement>(null)
  useEffect(() => {
    const previous = document.activeElement as HTMLElement | null
    const trap = (event: KeyboardEvent) => {
      if (event.key !== 'Tab' || !dialog.current) return
      const fields = [...dialog.current.querySelectorAll<HTMLElement>('button:not(:disabled), input:not(:disabled), select:not(:disabled), textarea:not(:disabled), a[href]')]
      if (event.shiftKey && document.activeElement === fields[0]) { event.preventDefault(); fields.at(-1)?.focus() }
      else if (!event.shiftKey && document.activeElement === fields.at(-1)) { event.preventDefault(); fields[0]?.focus() }
    }
    document.addEventListener('keydown', trap)
    return () => { document.removeEventListener('keydown', trap); previous?.focus() }
  }, [])
  function patch(values: Partial<Scenario>) { setDraft(d => ({ ...d, ...values })) }
  function update(index: number, values: Partial<Driver>) { patch({ candidates: draft.candidates.map((d, i) => i === index ? { ...d, ...values } : d) }) }
  function defaults(driver: Driver): Driver {
    const route = catalog.routes.find(r => r.from_id === driver.origin_id && r.to_id === draft.pickup_id)
    return route ? { ...driver, km: Number((route.distance_m / 1000).toFixed(3)), eta_s: Math.round(route.duration_s), travel_s: Math.round(route.duration_s) } : driver
  }
  function addDriver() {
    let id = draft.candidates.length + 1
    while (draft.candidates.some(d => d.driver_id === `XE${id}`)) id++
    patch({ candidates: [...draft.candidates, defaults({ driver_id: `XE${id}`, origin_id: 'd1', km: 0, eta_s: 0, load: 0, online: true, idle: true, vehicle_type: 'car', reachable: true, reply_s: 10, accepts: true, travel_s: 300 })] })
  }
  async function save() {
    const message = scenarioError(draft, catalog)
    if (message) { setError(message); return }
    setSaving(true); setError('')
    try { const result = await api<Scenario>('scenarios/validate', draft); onSave(result) }
    catch (e) { setError((e as Error).message) } finally { setSaving(false) }
  }
  return <div className="modal-backdrop" onClick={onClose}><section ref={dialog} className="editor modal" role="dialog" aria-modal="true" aria-labelledby="editor-title" onClick={e => e.stopPropagation()}>
    <header className="modal-header"><div><span className="eyebrow">THIẾT KẾ TÌNH HUỐNG</span><h2 id="editor-title">Điều gì sẽ xảy ra nếu…</h2></div><button autoFocus className="icon-button" aria-label="Đóng trình sửa" onClick={onClose}><X/></button></header>
    <div className="editor-body">
      <div className="form-grid"><label className="span2">Tên kịch bản<input value={draft.title} onChange={e => patch({ title: e.target.value })} maxLength={160}/></label>
        <label className="span2">Mô tả<textarea value={draft.description} onChange={e => patch({ description: e.target.value })} rows={2}/></label>
        <label>Điểm đón<select value={draft.pickup_id} onChange={e => patch({ pickup_id: e.target.value })}>{catalog.locations.filter(l => l.kind === 'pickup').map(l => <option key={l.id} value={l.id}>{l.label}</option>)}</select></label>
        <label>Điểm đến tham khảo<select value={draft.destination_id} onChange={e => patch({ destination_id: e.target.value })}>{catalog.locations.filter(l => l.kind === 'pickup').map(l => <option key={l.id} value={l.id}>{l.label}</option>)}</select></label>
        <label>Hạn tìm (s)<input type="number" min={1} step={1} value={draft.search_limit_s} onChange={e => patch({ search_limit_s: e.target.valueAsNumber })}/></label>
        <label>Hạn lời mời (s)<input type="number" min={1} step={1} value={draft.offer_limit_s} onChange={e => patch({ offer_limit_s: e.target.valueAsNumber })}/></label>
        <label>Khách hủy tại giây<input type="number" min={0} step={1} placeholder="Để trống nếu không hủy" value={draft.cancel_at_s ?? ''} onChange={e => patch({ cancel_at_s: e.target.value === '' ? null : e.target.valueAsNumber })}/></label>
        <label>Loại xe yêu cầu<select value={draft.required_vehicle} onChange={e => patch({ required_vehicle: e.target.value })}><option value="car">Ô tô</option><option value="bike">Xe máy (giả lập)</option></select></label>
      </div>
      <div className="section-heading"><div><h3>Đội xe trong kịch bản</h3><p className="muted">Tải là số cuốc đã nhận trong 30 phút trước.</p></div><button className="button secondary" onClick={addDriver} disabled={draft.candidates.length >= 100}><Plus size={16}/>Thêm xe</button></div>
      {draft.candidates.length === 0 && <div className="empty compact">Không có xe. Kịch bản sẽ kết thúc do hết ứng viên.</div>}
      {draft.candidates.map((d, index) => <article className="driver-editor" key={index}>
        <div className="driver-editor-header"><h4>Xe {d.driver_id || 'chưa đặt mã'}</h4><div className="button-row"><button className="text-button" onClick={() => update(index, defaults(d))}><RouteIcon size={15}/> Lấy km/ETA từ tuyến</button><button className="icon-button danger" aria-label={`Xóa xe ${d.driver_id}`} onClick={() => patch({ candidates: draft.candidates.filter((_, i) => i !== index) })}><Trash2 size={17}/></button></div></div>
        <div className="form-grid driver-fields"><label>Mã xe<input value={d.driver_id} onChange={e => update(index, { driver_id: e.target.value })} maxLength={40}/></label>
          <label className="span2">Vị trí xuất phát<select value={d.origin_id} onChange={e => update(index, { origin_id: e.target.value })}>{catalog.locations.filter(l => l.kind === 'driver').map(l => <option key={l.id} value={l.id}>{l.label}</option>)}</select></label>
          <label>Km đường bộ<input type="number" step="0.001" value={d.km ?? ''} onChange={e => update(index, { km: e.target.value === '' ? null : e.target.valueAsNumber })}/></label>
          <label>ETA dự báo (s)<input type="number" step={1} value={d.eta_s ?? ''} onChange={e => update(index, { eta_s: e.target.value === '' ? null : e.target.valueAsNumber })}/></label>
          <label>Cuốc / 30 phút<input type="number" step={1} value={d.load ?? ''} onChange={e => update(index, { load: e.target.value === '' ? null : e.target.valueAsNumber })}/></label>
          <label>Loại xe<select value={d.vehicle_type} onChange={e => update(index, { vehicle_type: e.target.value })}><option value="car">Ô tô</option><option value="bike">Xe máy (giả lập)</option></select></label>
        </div><div className="checkbox-row">{(['online', 'idle', 'reachable'] as const).map(key => <label key={key}><input type="checkbox" checked={d[key]} onChange={e => update(index, { [key]: e.target.checked })}/>{{ online: 'Online', idle: 'Rảnh', reachable: 'Có đường đến đón' }[key]}</label>)}</div>
        <div className="behavior-box"><span className="mini-label">HÀNH VI TIỀM NĂNG · KHÔNG ĐƯA VÀO BỘ CHỌN XE</span><div className="form-grid driver-fields">
          <label>Trễ trả lời (s)<input type="number" min={0} step={1} value={d.reply_s} onChange={e => update(index, { reply_s: e.target.valueAsNumber })}/></label>
          <label>Phản hồi<select value={d.accepts ? 'yes' : 'no'} onChange={e => update(index, { accepts: e.target.value === 'yes' })}><option value="yes">Nhận chuyến</option><option value="no">Từ chối</option></select></label>
          <label>Đi thực tế (s)<input type="number" min={0} step={1} value={d.travel_s} onChange={e => update(index, { travel_s: e.target.valueAsNumber })}/></label>
        </div></div>
      </article>)}
      <div className="notice"><Info size={17}/><p>Tuyến đường là dữ liệu địa lý đã lưu. Km/ETA là giả định có thể chỉnh; thời gian đi thực tế điều khiển chuyển động sau khi xe nhận. Km/ETA/tải thiếu hoặc âm sẽ làm xe bị loại.</p></div>
    </div>
    <footer className="modal-footer">{error && <p className="error-text" role="alert">{error}</p>}<span className="muted">Lưu trên trình duyệt này, có thể xuất JSON.</span><div className="button-row"><button className="button secondary" onClick={onClose}>Đóng</button><button className="button primary" onClick={save} disabled={saving}><Save size={17}/>{saving ? 'Đang kiểm tra…' : 'Lưu kịch bản'}</button></div></footer>
  </section></div>
}
