import csv
import io
import subprocess
import sys
import tempfile
import unittest
from statistics import mean
from pathlib import Path
from zipfile import ZipFile

from dispatch import run_suite
from dispatch.export import export_bytes, export_directory, export_zip


class ExportTests(unittest.TestCase):
    def test_roundtrip_and_recalculate_kpi(self):
        results = run_suite(run_id="export-test")
        files = export_bytes(results)
        self.assertEqual(set(files), {"events.csv", "requests.csv", "decisions.csv", "summary.csv"})
        tables = {}
        for name, content in files.items():
            self.assertTrue(content.startswith(b"\xef\xbb\xbf"))
            tables[name] = list(csv.DictReader(io.StringIO(content.decode("utf-8-sig"))))
        rows = tables["requests.csv"]
        self.assertEqual(len(rows), 24)
        self.assertEqual(len({r["request_id"] for r in rows}), 24)
        b60_waits = [int(r["t2"]) - int(r["t0"]) for r in rows if r["policy"] == "B60" and r["t2"] != ""]
        self.assertEqual(mean(b60_waits), 388)
        self.assertTrue(all(r["t2"] == "" for r in rows if r["outcome"] != "picked_up"))
        request_ids = {r["request_id"] for r in rows}
        for name in ("events.csv", "decisions.csv"):
            self.assertTrue(all(r["request_id"] in request_ids for r in tables[name]))
        offers = {e["offer_id"] for e in tables["events.csv"] if e["event"] == "offer_sent"}
        self.assertTrue(all(e["offer_id"] in offers for e in tables["events.csv"] if e["offer_id"]))
        with ZipFile(io.BytesIO(export_zip(results))) as archive:
            self.assertEqual(set(archive.namelist()), set(files))
            for name, content in files.items():
                self.assertEqual(archive.read(name), content)

    def test_cli_exports_24_rows(self):
        with tempfile.TemporaryDirectory() as temp:
            process = subprocess.run([sys.executable, "-m", "dispatch", "--suite", "base", "--out", temp], capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(process.returncode, 0, process.stderr)
            with (Path(temp) / "requests.csv").open(encoding="utf-8-sig", newline="") as stream:
                self.assertEqual(len(list(csv.DictReader(stream))), 24)

    def test_cli_case_alias_and_invalid_delta(self):
        process = subprocess.run([sys.executable, "-m", "dispatch", "--case", "tre_phan_hoi", "--policy", "B", "--delta", "60"], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(process.returncode, 0, process.stderr)
        self.assertIn("@330s", process.stdout)
        process = subprocess.run([sys.executable, "-m", "dispatch", "--delta", "-1"], capture_output=True)
        self.assertNotEqual(process.returncode, 0)

    def test_directory_outputs_match_memory(self):
        results = run_suite(run_id="disk")
        with tempfile.TemporaryDirectory() as temp:
            export_directory(results, temp)
            for name, content in export_bytes(results).items():
                self.assertEqual((Path(temp) / name).read_bytes(), content)
