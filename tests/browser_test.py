"""Website end-to-end QA using installed Chrome/Edge; no browser or map-tile download."""
import argparse
import base64
import csv
import io
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time
from urllib.parse import urlparse
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]


def main():
    from playwright.sync_api import sync_playwright, expect
    expect.set_options(timeout=15000)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--url')
    args = parser.parse_args()
    evidence = ROOT / 'validation'
    evidence.mkdir(exist_ok=True)
    report = {'checks': [], 'passed': False, 'external_http_blocked': True}
    chrome = next((p for p in [Path('C:/Program Files/Google/Chrome/Application/chrome.exe'),
                               Path('C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe')] if p.exists()), None)
    if not chrome:
        raise RuntimeError('Cần Chrome/Edge đã cài sẵn. Script không tải trình duyệt.')
    server = None
    log = (evidence / 'web_server.log').open('w', encoding='utf-8')
    try:
        url = args.url
        if not url:
            with socket.socket() as s:
                s.bind(('127.0.0.1', 0)); port = s.getsockname()[1]
            url = f'http://127.0.0.1:{port}'
            server = subprocess.Popen([sys.executable, '-m', 'webapp', '--port', str(port)], cwd=ROOT,
                                      stdout=log, stderr=subprocess.STDOUT,
                                      creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
            deadline = time.monotonic() + 30
            while True:
                try:
                    with urlopen(url + '/api/health', timeout=1) as response:
                        if response.status == 200: break
                except OSError:
                    if time.monotonic() > deadline or server.poll() is not None: raise RuntimeError('Backend không khởi động.')
                    time.sleep(.2)
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=str(chrome), headless=True)
            context = browser.new_context(viewport={'width': 1536, 'height': 1100}, accept_downloads=True)
            blocked = []
            def offline(route):
                if urlparse(route.request.url).hostname in ('127.0.0.1', 'localhost'): route.continue_()
                else:
                    blocked.append(route.request.url); route.abort()
            context.route('http://**/*', offline); context.route('https://**/*', offline)
            page = context.new_page()
            errors = []
            page.on('pageerror', lambda error: errors.append(str(error)))
            def check(label):
                report['checks'].append(label); print('PASS:', label, flush=True)
            def nav(name):
                page.get_by_role('navigation').get_by_role('button', name=name, exact=True).click()
            def end():
                page.get_by_role('button', name='Đến kết thúc', exact=True).click()
            page.goto(url)
            nav('Ca kiểm thử')
            expect(page.get_by_role('heading', name='Một chuyến xe. Nhiều cách điều phối.')).to_be_visible()
            expect(page.get_by_text('Chưa tải được nền bản đồ.', exact=False)).to_be_visible()
            assert page.locator('.driver-marker').count() == 3
            page.screenshot(path=str(evidence / 'website_desktop.png'), full_page=True)
            check('Trang đặt xe, ba xe và tuyến vẫn hoạt động khi chặn bản đồ nền')

            page.get_by_label('Tình huống đang xem').select_option('3')
            page.get_by_role('button', name='Đặt xe mô phỏng', exact=True).click()
            expect(page.get_by_role('button', name='Tạm dừng', exact=True)).to_be_enabled()
            page.get_by_role('button', name='Tạm dừng', exact=True).click()
            before = page.get_by_test_id('simulation-time').inner_text()
            page.wait_for_timeout(200)
            assert page.get_by_test_id('simulation-time').inner_text() == before
            end()
            expect(page.get_by_role('heading', name='Đón thành công', level=2, exact=True)).to_be_visible()
            expect(page.locator('.completion-metrics')).to_contain_text('330 s')
            page.get_by_role('button', name='Nhật ký', exact=False).click()
            expect(page.locator('.event-list')).to_contain_text('Phản hồi muộn, bỏ qua')
            page.get_by_role('button', name='Về đầu', exact=True).click()
            expect(page.locator('.completion')).to_have_count(0)
            page.get_by_role('button', name='Quyết định', exact=True).click()
            page.get_by_role('button', name='Tiến một sự kiện', exact=True).click()
            expect(page.locator('.driver-card.chosen')).to_contain_text('Xe C')
            check('Ca 3/B60 đúng 330 s; phản hồi muộn; tạm dừng và tua lại không lộ kết quả cuối')

            page.get_by_label('Tình huống đang xem').select_option('1')
            for delta, driver in ((29, 'B'), (30, 'C')):
                page.get_by_role('button', name=f'Δ {delta}', exact=True).click()
                page.get_by_role('button', name='Đặt xe mô phỏng', exact=True).click()
                expect(page.get_by_role('button', name='Đến kết thúc', exact=True)).to_be_enabled()
                end()
                expect(page.locator('.playback-status')).to_contain_text(f'Xe {driver}')
                expect(page.locator('.booking-summary')).to_contain_text('60 s')
            check('Ngưỡng 29/30 đổi từ B sang C, hạn tìm độc lập')

            page.get_by_role('button', name='Sửa tình huống', exact=True).click()
            expect(page.get_by_role('dialog')).to_be_visible()
            page.get_by_label('Tên kịch bản', exact=True).fill('Tình huống kiểm thử đã lưu')
            page.get_by_label('Khách hủy tại giây', exact=True).fill('5')
            page.get_by_role('button', name='Thêm xe', exact=True).click()
            expect(page.locator('.driver-editor')).to_have_count(4)
            page.get_by_role('button', name='Lưu kịch bản', exact=True).click()
            expect(page.get_by_role('dialog')).to_have_count(0)
            page.get_by_role('button', name='Đặt xe mô phỏng', exact=True).click(); end()
            expect(page.get_by_role('heading', name='Hủy trước ghép', level=2, exact=True)).to_be_visible()
            nav('Kịch bản')
            card = page.locator('.scenario-card').filter(has=page.get_by_role('heading', name='Tình huống kiểm thử đã lưu', exact=True))
            with page.expect_download() as info: card.get_by_role('button', name='JSON', exact=True).click()
            json_path = evidence / 'custom_scenario.json'; info.value.save_as(json_path)
            imported = json.loads(json_path.read_text(encoding='utf-8'))
            assert imported['cancel_at_s'] == 5 and len(imported['candidates']) == 4
            page.reload()
            nav('Kịch bản')
            expect(page.get_by_role('heading', name='Tình huống kiểm thử đã lưu', exact=True)).to_be_visible()
            page.get_by_label('Nhập file kịch bản').set_input_files(str(json_path))
            expect(page.get_by_label('Tình huống đang xem')).to_contain_text('Tình huống kiểm thử đã lưu')
            check('Thêm/sửa xe, lưu localStorage, hủy theo kịch bản, xuất/nhập JSON và tải lại trang')

            nav('So sánh')
            page.get_by_role('button', name='Chạy 8 ca chuẩn', exact=True).click()
            expect(page.get_by_text('24 kết quả', exact=True)).to_be_visible()
            expect(page.locator('.metric-cards')).to_contain_text('388 s')
            assert page.locator('tbody tr').count() == 24
            with page.expect_download() as info:
                page.get_by_role('button', name='requests.csv', exact=True).click()
            csv_path = evidence / 'requests_browser.csv'; info.value.save_as(csv_path)
            with csv_path.open(encoding='utf-8-sig', newline='') as f: rows = list(csv.DictReader(f))
            assert len(rows) == 24
            assert sum(int(r['T_s']) for r in rows if r['policy'] == 'B60' and r['t2']) / 5 == 388
            page.get_by_role('button', name='Xem 6 B60 trên bản đồ', exact=True).click(); end()
            expect(page.locator('.completion-metrics')).to_contain_text('610 s')
            page.locator('summary').click()
            expect(page.locator('.completion tbody')).to_contain_text('600')
            check('So sánh 24 đầu ra, tải thật CSV và tính lại B60=388; ca 6 có ETA/thực tế tách biệt')

            nav('Quy trình')
            frame = page.frame_locator('iframe[title="Sơ đồ BPMN"]')
            expect(frame.locator('body')).to_have_attribute('data-loaded', 'true')
            expect(frame.locator('#status')).to_contain_text('0 cảnh báo')
            with page.expect_download() as info:
                page.get_by_role('link', name='Tải BPMN 2.0', exact=True).click()
            bpmn_path = evidence / 'dispatch_browser.bpmn'; info.value.save_as(bpmn_path)
            assert bpmn_path.read_bytes() == (ROOT / 'assets/dispatch.bpmn').read_bytes()
            check('BPMN được nhập vào viewer thật, không cảnh báo, XML tải khớp byte')

            nav('Ca kiểm thử')
            page.set_viewport_size({'width': 390, 'height': 844})
            page.get_by_role('button', name='Chuyến xe', exact=True).click()
            expect(page.get_by_role('button', name='Đặt xe mô phỏng', exact=True)).to_be_visible()
            page.screenshot(path=str(evidence / 'website_mobile_sheet.png'), full_page=False, animations='disabled')
            page.get_by_role('button', name='Đóng bảng đặt xe', exact=True).click()
            page.screenshot(path=str(evidence / 'website_mobile.png'), full_page=True)
            assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth + 1')
            check('Giao diện điện thoại 390px không tràn ngang')
            assert not errors, errors
            report.update(passed=True, javascript_errors=errors, blocked_external_requests=len(blocked), request_rows=24, b60_mean_s=388)
            context.close(); browser.close()
    except Exception as error:
        report['error'] = str(error)
        raise
    finally:
        (evidence / 'website_report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
        if server:
            server.terminate()
            try: server.wait(timeout=10)
            except subprocess.TimeoutExpired: server.kill(); server.wait()
        log.close()


if __name__ == '__main__':
    main()
