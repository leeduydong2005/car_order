import base64
import json
from dataclasses import asdict
from pathlib import Path
from uuid import uuid4

from dispatch import Candidate, Behavior, Scenario, Policy, base_cases, run_suite
from dispatch.models import OUTCOME_LABELS, EVENT_LABELS
from dispatch.export import export_bytes, export_zip, request_row
from dispatch.metrics import summarize, paired_differences
from .schemas import ScenarioDocument, DriverDocument

ROOT = Path(__file__).resolve().parents[1]


def map_catalog():
    return json.loads((ROOT / "assets/map_catalog.json").read_text(encoding="utf-8"))


def standard_documents():
    documents = []
    for case in base_cases():
        drivers = []
        for index, candidate in enumerate(case.candidates):
            behavior = case.behaviors[candidate.driver_id]
            drivers.append(DriverDocument(**asdict(candidate), **asdict(behavior), origin_id=f"d{index + 1}"))
        documents.append(ScenarioDocument(id=case.case_id, title=case.title, description=case.description,
                                          cancel_at_s=case.cancel_at_s, candidates=drivers))
    return documents


def to_scenario(document: ScenarioDocument):
    catalog = map_catalog()
    pickups = {p["id"] for p in catalog["locations"] if p["kind"] == "pickup"}
    origins = {p["id"] for p in catalog["locations"] if p["kind"] == "driver"}
    route_keys = {(r["from_id"], r["to_id"]) for r in catalog["routes"]}
    if document.pickup_id not in pickups or document.destination_id not in pickups:
        raise ValueError("Điểm đón/đến không thuộc danh sách địa điểm mẫu.")
    if document.pickup_id == document.destination_id:
        raise ValueError("Điểm đón và điểm đến tham khảo phải khác nhau.")
    for d in document.candidates:
        if d.origin_id not in origins:
            raise ValueError(f"Vị trí xe {d.driver_id} không thuộc danh sách điểm xuất phát.")
        if (d.origin_id, document.pickup_id) not in route_keys:
            raise ValueError(f"Thiếu tuyến đường đã chuẩn bị cho xe {d.driver_id}.")
    candidates = tuple(Candidate(**{k: getattr(d, k) for k in Candidate.__dataclass_fields__}) for d in document.candidates)
    behaviors = {d.driver_id: Behavior(d.reply_s, d.accepts, d.travel_s) for d in document.candidates}
    result = Scenario(document.id, document.title, candidates, behaviors, document.cancel_at_s, document.required_vehicle)
    result.validate()
    return result


def execute(documents, policies):
    scenarios = [to_scenario(d) for d in documents]
    results = run_suite(scenarios, policies, run_id=uuid4().hex)
    return bundle_results(documents, results)


def bundle_results(documents, results):
    files = export_bytes(results)
    files["du_lieu_dieu_phoi.zip"] = export_zip(results)
    return {
        "scenarios": [d.model_dump() for d in documents],
        "results": [{**request_row(r), "events": r.events, "decisions": r.decisions} for r in results],
        "summary": summarize(results),
        "differences": paired_differences(results),
        "exports": {name: base64.b64encode(data).decode("ascii") for name, data in files.items()},
    }


def catalog_response():
    return {**map_catalog(), "scenarios": [d.model_dump() for d in standard_documents()],
            "outcome_labels": {k.value: v for k, v in OUTCOME_LABELS.items()}, "event_labels": EVENT_LABELS,
            "tile_url": "https://tile.openstreetmap.org/{z}/{x}/{y}.png",
            "attribution": '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'}
