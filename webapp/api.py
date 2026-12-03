from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles

from dispatch import Policy, standard_policies
from .schemas import ScenarioDocument, SimulationRequest, CompareRequest, PickupRequest
from .pickup import compare_pickup, RoutingUnavailable
from .service import ROOT, catalog_response, execute, standard_documents, to_scenario

app = FastAPI(title="Car Order", version="1.1.0")


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/catalog")
def catalog():
    return catalog_response()


@app.post('/api/pickup/compare')
def fixed_fleet_pickup(body: PickupRequest):
    try:
        return compare_pickup(body.lat, body.lon)
    except RoutingUnavailable as error:
        raise HTTPException(503, str(error)) from error
    except ValueError as error:
        raise HTTPException(422, str(error)) from error


@app.post("/api/scenarios/validate")
def validate_document(document: ScenarioDocument):
    try:
        to_scenario(document)
        return document.model_dump()
    except ValueError as error:
        raise HTTPException(422, str(error)) from error


@app.post("/api/simulate")
def simulate_request(body: SimulationRequest):
    try:
        d, p = body.scenario, body.policy
        return execute([d], [Policy(p.rule, p.delta_s, d.search_limit_s, d.offer_limit_s)])
    except ValueError as error:
        raise HTTPException(422, str(error)) from error


@app.post("/api/compare")
def compare_request(body: CompareRequest):
    if body.suite == (body.scenario is not None):
        raise HTTPException(422, "Chọn một kịch bản hoặc suite=true, không chọn cả hai.")
    try:
        if body.suite:
            return execute(standard_documents(), standard_policies())
        d = body.scenario
        return execute([d], [Policy(p.rule, p.delta_s, d.search_limit_s, d.offer_limit_s) for p in standard_policies()])
    except ValueError as error:
        raise HTTPException(422, str(error)) from error


@app.get("/process", response_class=HTMLResponse)
def process_viewer():
    import json
    script = (ROOT / "assets/vendor/bpmn-viewer.production.min.js").read_text(encoding="utf-8")
    xml = json.dumps((ROOT / "assets/dispatch.bpmn").read_text(encoding="utf-8")).replace("</", "<\\/")
    return ("<!doctype html><html lang='vi'><meta charset='utf-8'><title>Quy trình điều phối</title>"
            "<style>body{margin:0;font:14px system-ui}#canvas{height:85vh}button{padding:8px;margin:4px}</style>"
            "<div id='status'>Đang mở BPMN…</div><div id='canvas'></div>"
            "<button onclick=\"viewer.get('canvas').zoom('fit-viewport')\">Vừa khung</button>"
            "<button onclick=\"viewer.get('canvas').zoom(viewer.get('canvas').zoom()*1.25)\">Phóng to</button>"
            "<button onclick=\"viewer.get('canvas').zoom(viewer.get('canvas').zoom()/1.25)\">Thu nhỏ</button>"
            "<button onclick=\"viewer.get('canvas').scroll({dx:100,dy:0})\">Dịch phải</button>"
            "<button onclick=\"viewer.get('canvas').scroll({dx:-100,dy:0})\">Dịch trái</button>"
            f"<script>{script}</script><script>const viewer=new BpmnJS({{container:'#canvas'}});"
            f"viewer.importXML({xml}).then(r=>{{viewer.get('canvas').zoom('fit-viewport');"
            "document.getElementById('status').textContent='BPMN đã mở · '+r.warnings.length+' cảnh báo';"
            "document.body.dataset.loaded='true';}).catch(e=>document.getElementById('status').textContent=e.message);</script></html>")


app.mount("/assets", StaticFiles(directory=ROOT / "assets"), name="assets")
DIST = ROOT / "frontend/dist"


@app.get("/{path:path}")
def frontend(path: str):
    if path.startswith("api/"):
        raise HTTPException(404, "API không tồn tại.")
    requested = (DIST / path).resolve()
    if requested.is_relative_to(DIST.resolve()) and requested.is_file():
        return FileResponse(requested)
    if (DIST / "index.html").exists():
        return FileResponse(DIST / "index.html")
    return HTMLResponse("<h1>Car Order</h1><p>Chạy setup.cmd để build giao diện, sau đó mở lại trang.</p>", status_code=503)
