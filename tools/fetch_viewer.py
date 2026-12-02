"""Download pinned browser assets during setup; runtime never uses the network."""
from pathlib import Path
from urllib.request import urlopen
import hashlib
import json

VERSION = "18.9.1"
ROOT = Path(__file__).resolve().parents[1]


def main():
    target = ROOT / "assets" / "vendor"
    target.mkdir(parents=True, exist_ok=True)
    files = {"bpmn-viewer.production.min.js": f"https://unpkg.com/bpmn-js@{VERSION}/dist/bpmn-viewer.production.min.js",
             "bpmn-js.LICENSE": f"https://unpkg.com/bpmn-js@{VERSION}/LICENSE"}
    checksums = {}
    for filename, url in files.items():
        path = target / filename
        if not path.exists():
            with urlopen(url, timeout=60) as response:
                content = response.read()
            if len(content) < 100:
                raise RuntimeError(f"Tài nguyên không hợp lệ: {filename}")
            path.write_bytes(content)
        checksums[filename] = hashlib.sha256(path.read_bytes()).hexdigest()
        print(f"{filename}: {path.stat().st_size} bytes")
    (target / "manifest.json").write_text(json.dumps({"bpmn_js_version": VERSION, "sha256": checksums}, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
