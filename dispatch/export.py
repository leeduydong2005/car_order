import csv
from io import StringIO, BytesIO
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

from .metrics import summarize

KEYS = ["run_id", "request_id", "case_id", "policy", "delta_s"]
FIELDS = {
    "events.csv": KEYS + ["sequence", "at_s", "event", "driver_id", "offer_id", "round_no", "expires_at_s", "outcome"],
    "requests.csv": KEYS + ["t0", "t1", "t2", "terminal_at_s", "outcome", "driver_id", "offer_count", "T1_s", "T2_s", "T_s", "search_limit_s", "offer_limit_s"],
    "decisions.csv": KEYS + ["round_no", "sequence", "at_s", "driver_id", "km", "eta_s", "load", "online", "idle", "vehicle_type", "reachable", "already_invited", "eligible", "eta_min_s", "threshold_s", "within_threshold", "rank", "selected", "reason"],
    "summary.csv": ["run_id", "policy", "delta_s", "metric", "value", "unit", "numerator", "denominator", "n", "case_ids"],
}


def request_row(result):
    return {**result.keys(), **{k: getattr(result, k) for k in
            ("t0", "t1", "t2", "terminal_at_s", "driver_id", "offer_count", "search_limit_s", "offer_limit_s")},
            "outcome": result.outcome.value, "T1_s": result.T1, "T2_s": result.T2, "T_s": result.T}


def export_bytes(results):
    tables = {"events.csv": [e for r in results for e in r.events],
              "requests.csv": [request_row(r) for r in results],
              "decisions.csv": [d for r in results for d in r.decisions],
              "summary.csv": summarize(results)}
    files = {}
    for name, rows in tables.items():
        stream = StringIO(newline="")
        writer = csv.DictWriter(stream, fieldnames=FIELDS[name])
        writer.writeheader()
        writer.writerows(rows)
        files[name] = stream.getvalue().encode("utf-8-sig")
    return files


def export_directory(results, directory):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    for name, content in export_bytes(results).items():
        (directory / name).write_bytes(content)
    return directory


def export_zip(results):
    stream = BytesIO()
    with ZipFile(stream, "w", ZIP_DEFLATED) as archive:
        for name, content in export_bytes(results).items():
            archive.writestr(name, content)
    return stream.getvalue()
