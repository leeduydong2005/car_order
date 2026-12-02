"""Real Chrome offline smoke test, CSV downloads and BPMN import. No browser download."""
import argparse
import csv
import io
import json
import os
from pathlib import Path
import socket
from statistics import mean
import subprocess
import sys
import time
from urllib.parse import urlparse
from urllib.request import urlopen
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]


def chrome_path():
    options = [Path(os.environ.get("PROGRAMFILES", "C:/Program Files")) / "Google/Chrome/Application/chrome.exe",
               Path(os.environ.get("PROGRAMFILES(X86)", "C:/Program Files (x86)")) / "Microsoft/Edge/Application/msedge.exe"]
    return next((str(p) for p in options if p.exists()), None)


def main():
    from playwright.sync_api import sync_playwright, expect
    expect.set_options(timeout=20000)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", help="Use an already running server instead of starting one")
    parser.add_argument("--browser", help="Path to an existing Chrome/Edge executable")
    args = parser.parse_args()
    evidence = ROOT / "validation"
    evidence.mkdir(exist_ok=True)
    downloads = evidence / "downloads"
    downloads.mkdir(exist_ok=True)
    server = None
    server_log = None
    report = {"browser": args.browser or chrome_path(), "external_network_blocked": True, "checks": []}
    if not report["browser"]:
        raise RuntimeError("Không tìm thấy Chrome/Edge. Dùng --browser đường_dẫn; script không tải trình duyệt.")
    try:
        url = args.url
        if not url:
            with socket.socket() as sock:
                sock.bind(("127.0.0.1", 0))
                port = sock.getsockname()[1]
            url = f"http://127.0.0.1:{port}"
            server_log = (evidence / "browser_server.log").open("w", encoding="utf-8")
            server = subprocess.Popen([sys.executable, "-X", "utf8", "-m", "streamlit", "run", "app.py",
                                       "--server.headless", "true", "--server.port", str(port)],
                                      cwd=ROOT, stdout=server_log, stderr=subprocess.STDOUT,
                                      creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
            deadline = time.monotonic() + 40
            while True:
                try:
                    with urlopen(url + "/_stcore/health", timeout=1) as response:
                        if response.status == 200:
                            break
                except OSError:
                    if server.poll() is not None or time.monotonic() > deadline:
                        raise RuntimeError("Streamlit không khởi động. Xem validation/browser_server.log.")
                    time.sleep(.2)
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=report["browser"], headless=True)
            context = browser.new_context(viewport={"width": 1440, "height": 1100}, accept_downloads=True)
            blocked = []

            def offline(route):
                hostname = urlparse(route.request.url).hostname
                if hostname in ("127.0.0.1", "localhost"):
                    route.continue_()
                else:
                    blocked.append(route.request.url)
                    route.abort()

            context.route("http://**/*", offline)
            context.route("https://**/*", offline)
            page = context.new_page()
            page.set_default_timeout(20000)
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(url)
            expect(page.get_by_role("heading", name="Điều phối yêu cầu đặt xe", exact=True)).to_be_visible()

            def navigate(label):
                page.get_by_text(label, exact=True).first.click()

            def select(label, option):
                combo = page.get_by_role("combobox", name=label, exact=True)
                combo.click()
                combo.fill(option)
                expect(page.get_by_role("option", name=option, exact=True)).to_be_visible()
                combo.press("ArrowDown")
                combo.press("Enter")

            def check(name):
                report["checks"].append(name)
                print("PASS:", name, flush=True)

            select("Chọn ca", "Ca 3 · C phản hồi trễ")
            select("Chính sách", "B60")
            page.get_by_role("button", name="Chạy yêu cầu", exact=True).click()
            expect(page.get_by_text("Chưa có mốc đón", exact=True)).to_be_visible()
            page.get_by_role("button", name="Tiến →", exact=True).click()
            expect(page.get_by_text("Xe C · Được chọn:", exact=False)).to_be_visible()
            page.get_by_role("button", name="Đến cuối", exact=True).click()
            expect(page.get_by_text("330 s", exact=True)).to_be_visible()
            page.screenshot(path=str(evidence / "single_request.png"), full_page=True)
            check("Chọn ca 3/B60, tiến bước, đón ở giây 330")

            navigate("Thử ngưỡng")
            for delta, driver in ((29, "B"), (30, "C")):
                page.get_by_role("button", name=f"Δ = {delta} s", exact=True).click()
                expect(page.get_by_role("spinbutton", name="Δ (s) · nguyên không âm", exact=True)).to_have_value(str(delta))
                page.get_by_role("button", name="Chạy ngưỡng tùy chỉnh", exact=True).click()
                expect(page.get_by_text(f"Đang xem Ca 1 · Bình thường · Δ={delta} s · hạn tìm=60 s", exact=True)).to_be_visible()
                page.get_by_role("button", name="Tiến →", exact=True).click()
                expect(page.get_by_text(f"Xe {driver} · Được chọn:", exact=False)).to_be_visible()
            check("Δ29 chọn B, Δ30 chọn C; hạn tìm vẫn 60")

            navigate("So sánh")
            page.get_by_role("button", name="Chạy tám ca · 24 kết quả", exact=True).click()
            expect(page.get_by_text("24", exact=True)).to_be_visible()
            select("Mở chi tiết một kết quả", "Ca 6 · ETA khác thực tế · B60")
            expect(page.get_by_text("C có ETA = 330 giây nhưng đi thực tế = 600 giây.", exact=False)).to_be_visible()
            page.screenshot(path=str(evidence / "comparison.png"), full_page=True)
            select("Mở chi tiết một kết quả", "Ca 7 · Hủy khi chờ đón · A")
            expect(page.get_by_text("Vì vậy có ghép nhưng không có đón.", exact=False)).to_be_visible()
            check("So sánh 24 kết quả, mở ca 6 và ca 7")

            navigate("Xuất minh chứng")
            for name in ("events.csv", "requests.csv", "decisions.csv", "summary.csv"):
                with page.expect_download() as info:
                    page.get_by_role("button", name=f"Tải {name}", exact=True).click()
                info.value.save_as(downloads / name)
            with page.expect_download() as info:
                page.get_by_role("button", name="Tải toàn bộ minh chứng (.zip)", exact=True).click()
            info.value.save_as(downloads / "minh_chung_dieu_phoi.zip")
            tables = {name: list(csv.DictReader(io.StringIO((downloads / name).read_text(encoding="utf-8-sig"))))
                      for name in ("events.csv", "requests.csv", "decisions.csv", "summary.csv")}
            requests = tables["requests.csv"]
            assert len(requests) == 24, len(requests)
            avg = mean(int(r["T_s"]) for r in requests if r["policy"] == "B60" and r["t2"] != "")
            summary_avg = next(float(s["value"]) for s in tables["summary.csv"] if s["policy"] == "B60" and s["metric"] == "mean_wait_s")
            assert avg == summary_avg == 388
            with ZipFile(downloads / "minh_chung_dieu_phoi.zip") as archive:
                for name in tables:
                    assert archive.read(name) == (downloads / name).read_bytes()
            report["downloaded_request_rows"] = len(requests)
            report["recalculated_b60_mean_wait_s"] = avg
            check("Tải thật 4 CSV + ZIP, đọc lại 24 request và tính lại TB B60 = 388")

            navigate("Sơ đồ quy trình")
            frame = page.frame_locator('iframe[title="Sơ đồ BPMN quy trình điều phối đặt xe"]')
            expect(frame.locator("body")).to_have_attribute("data-loaded", "true")
            status = frame.locator("#status").inner_text()
            assert "0 cảnh báo" in status, status
            expect(frame.locator(".djs-container > svg")).to_be_visible()
            expect(frame.locator('[data-element-id="Start"]')).to_be_visible()
            expect(frame.locator(".bjs-powered-by")).to_be_visible()
            page.screenshot(path=str(evidence / "bpmn_viewer.png"), full_page=True)
            with page.expect_download() as info:
                page.get_by_role("button", name="Tải BPMN 2.0 có DI", exact=True).click()
            info.value.save_as(downloads / "dispatch.bpmn")
            assert (downloads / "dispatch.bpmn").read_bytes() == (ROOT / "assets/dispatch.bpmn").read_bytes()
            report["bpmn_viewer_status"] = status
            check("Nhập BPMN vào viewer thật, 0 cảnh báo, tải XML khớp bản nguồn")

            page.reload()
            navigate("So sánh")
            page.get_by_role("button", name="Chạy tám ca · 24 kết quả", exact=True).click()
            expect(page.get_by_text("24", exact=True)).to_be_visible()
            check("Tải lại ứng dụng và chạy lại bộ chuẩn khi chặn mạng ngoài")
            assert not errors, errors
            report["javascript_errors"] = errors
            report["blocked_external_requests"] = blocked
            context.close()
            browser.close()
        report["passed"] = True
    except Exception as error:
        report["passed"] = False
        report["error"] = str(error)
        raise
    finally:
        (evidence / "browser_report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        if server:
            server.terminate()
            try:
                server.wait(timeout=10)
            except subprocess.TimeoutExpired:
                server.kill()
                server.wait()
        if server_log:
            server_log.close()


if __name__ == "__main__":
    main()
