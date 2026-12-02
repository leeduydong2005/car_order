"""Capture actual checks and independently recompute KPI from exported CSV."""
import csv
from datetime import datetime, timezone, timedelta
import hashlib
import json
from math import ceil
import os
from pathlib import Path
import re
from statistics import mean
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def main():
    evidence = ROOT / "validation"
    evidence.mkdir(exist_ok=True)
    env = {**os.environ, "PYTHONUTF8": "1"}
    commands = [([sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"], "unittest.log"),
                ([sys.executable, "-m", "dispatch", "--suite", "base", "--out", "exports"], "cli.log")]
    report = {"checked_at": datetime.now(timezone(timedelta(hours=7))).isoformat(),
              "timezone": "Asia/Ho_Chi_Minh", "python": sys.version, "commands": []}
    for command, filename in commands:
        process = subprocess.run(command, cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                 encoding="utf-8")
        (evidence / filename).write_text(process.stdout, encoding="utf-8")
        report["commands"].append({"argv": command, "exit_code": process.returncode, "log": f"validation/{filename}"})
        if process.returncode:
            raise RuntimeError(f"Lệnh lỗi: xem validation/{filename}")
        if filename == "unittest.log":
            report["unittest_count"] = int(re.search(r"Ran (\d+) tests", process.stdout).group(1))
            assert "skipped=" not in process.stdout
    tables = {}
    for name in ("events.csv", "requests.csv", "decisions.csv", "summary.csv"):
        with (ROOT / "exports" / name).open(encoding="utf-8-sig", newline="") as stream:
            tables[name] = list(csv.DictReader(stream))
    requests = tables["requests.csv"]
    assert len(requests) == 24
    report["request_rows"] = len(requests)
    report["run_id"] = requests[0]["run_id"]
    recomputed = {}
    success = {policy: {r["case_id"] for r in requests if r["policy"] == policy and r["t2"] != ""}
               for policy in ("A", "B0", "B60")}
    common = set.intersection(*success.values())
    for policy in success:
        rows = [r for r in requests if r["policy"] == policy]
        waits = sorted(int(r["t2"]) - int(r["t0"]) for r in rows if r["t2"] != "")
        shared = [int(r["t2"]) - int(r["t0"]) for r in rows if r["case_id"] in common]
        values = {"matched_ratio": sum(r["t1"] != "" for r in rows) / len(rows),
                  "pickup_ratio": len(waits) / len(rows), "mean_wait_s": mean(waits),
                  "common_mean_wait_s": mean(shared), "p90_wait_s": waits[ceil(.9 * len(waits)) - 1]}
        for metric, value in values.items():
            exported = next(s for s in tables["summary.csv"] if s["policy"] == policy and s["metric"] == metric)
            assert float(exported["value"]) == value
        recomputed[policy] = {**values, "matched_numerator": sum(r["t1"] != "" for r in rows),
                              "pickup_numerator": len(waits), "denominator": len(rows), "common_n": len(shared)}
    a = {r["case_id"]: int(r["T_s"]) for r in requests if r["policy"] == "A" and r["t2"] != ""}
    b = {r["case_id"]: int(r["T_s"]) for r in requests if r["policy"] == "B60" and r["t2"] != ""}
    report["csv_recomputed_metrics"] = recomputed
    report["paired_b60_minus_a_s"] = {c: b[c] - a[c] for c in sorted(a.keys() & b.keys())}
    report["artifact_sha256"] = {f"exports/{name}": hashlib.sha256((ROOT / "exports" / name).read_bytes()).hexdigest() for name in tables}
    browser_report = json.loads((evidence / "browser_report.json").read_text(encoding="utf-8"))
    assert browser_report["passed"], "Kiểm thử trình duyệt chưa đạt."
    report["browser_report"] = "validation/browser_report.json"
    report["passed"] = True
    (evidence / "verification.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"PASS: {report['unittest_count']} tests; 24 CSV requests; all KPI recomputed; browser verified.")


if __name__ == "__main__":
    main()
