"""Fixed-fleet browser flow using a local, explicitly mocked routing provider."""
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
from threading import Thread
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]


def main():
    from playwright.sync_api import sync_playwright, expect
    expect.set_options(timeout=20000)
    evidence = ROOT / 'validation'
    evidence.mkdir(exist_ok=True)
    calls, behavior = [], {'fail': False}
    class Provider(BaseHTTPRequestHandler):
        def do_GET(self):
            calls.append(self.path)
            if behavior['fail']:
                self.send_response(503); self.end_headers(); return
            path = self.path.split('?', 1)[0]
            coordinates = path.rsplit('/', 1)[-1]
            if path.startswith('/nearest/'):
                lon, lat = map(float, coordinates.split(','))
                payload = {'code': 'Ok', 'waypoints': [{'location': [lon, lat], 'distance': 0}]}
            else:
                source, destination = coordinates.split(';')
                a, b = [list(map(float, pair.split(','))) for pair in (source, destination)]
                distance = 500 + abs(a[0] - b[0]) * 100000 + abs(a[1] - b[1]) * 100000
                payload = {'code': 'Ok', 'routes': [{'distance': distance, 'duration': distance / 6,
                           'geometry': {'type': 'LineString', 'coordinates': [a, b]}}]}
            body = json.dumps(payload).encode()
            self.send_response(200); self.send_header('Content-Type', 'application/json'); self.end_headers(); self.wfile.write(body)
        def log_message(self, *args):
            pass
    provider = ThreadingHTTPServer(('127.0.0.1', 0), Provider)
    thread = Thread(target=provider.serve_forever, daemon=True); thread.start()
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0)); port = sock.getsockname()[1]
    log = (evidence / 'pickup_server.log').open('w', encoding='utf-8')
    env = {**os.environ, 'CAR_ORDER_OSRM_URL': f'http://127.0.0.1:{provider.server_port}', 'PYTHONUTF8': '1'}
    server = subprocess.Popen([sys.executable, '-m', 'webapp', '--port', str(port)], cwd=ROOT, env=env,
                              stdout=log, stderr=subprocess.STDOUT,
                              creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
    report = {'passed': False, 'routing_provider': 'local test fixture; not live OSRM', 'checks': []}
    try:
        deadline = time.monotonic() + 30
        while True:
            try:
                with urlopen(f'http://127.0.0.1:{port}/api/health', timeout=1): break
            except OSError:
                if time.monotonic() > deadline: raise RuntimeError('Backend chưa sẵn sàng')
                time.sleep(.2)
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path='C:/Program Files/Google/Chrome/Application/chrome.exe', headless=True)
            context = browser.new_context(viewport={'width': 1440, 'height': 1050})
            context.route('https://**/*', lambda route: route.abort())
            page = context.new_page(); errors = []
            page.on('pageerror', lambda error: errors.append(str(error)))
            def check(label):
                report['checks'].append(label); print('PASS:', label, flush=True)
            page.goto(f'http://127.0.0.1:{port}')
            expect(page.get_by_role('heading', name='Đội xe cố định. Bạn chọn điểm đón.', exact=True)).to_be_visible()
            expect(page.get_by_test_id('winner-A')).to_have_text('Tài xế A')
            expect(page.get_by_test_id('winner-B0')).to_have_text('Tài xế B')
            expect(page.get_by_test_id('winner-B60')).to_have_text('Tài xế C')
            assert len(calls) == 0
            assert page.locator('.driver-marker').count() == 3
            check('Mặc định vào chọn điểm đón; đội xe A/B/C và ba lựa chọn có cùng snapshot')
            page.screenshot(path=str(evidence / 'fixed_fleet_desktop.png'), full_page=True)
            old = page.locator('.selected-pickup').inner_text()
            box = page.locator('.map-canvas').bounding_box()
            page.locator('.map-canvas').click(position={'x': box['width'] * .67, 'y': box['height'] * .54})
            expect(page.locator('.routing-overlay')).to_be_visible()
            expect(page.locator('.routing-overlay')).to_have_count(0)
            assert page.locator('.selected-pickup').inner_text() != old
            assert len(calls) == 4
            for driver, load in (('A', 2), ('B', 4), ('C', 1)):
                expect(page.get_by_test_id(f'fixed-driver-{driver}')).to_contain_text(f'Tải {load} cuốc')
            assert page.locator('.driver-marker').count() == 3
            check('Bấm bản đồ tạo điểm tự chọn; lấy lại km/ETA và giữ nguyên 3 xe cùng tải')
            count = len(calls)
            page.get_by_role('button', name='Xem cách B0', exact=True).click()
            expect(page.locator('.driver-marker.selected')).to_contain_text(page.get_by_test_id('winner-B0').inner_text().replace('Tài xế ', ''))
            page.get_by_role('button', name='Xem cách B60', exact=True).click()
            expect(page.locator('.driver-marker.selected')).to_contain_text(page.get_by_test_id('winner-B60').inner_text().replace('Tài xế ', ''))
            page.get_by_role('button', name='Phát xe đến đón', exact=True).click()
            page.get_by_role('button', name='Tạm dừng xe', exact=True).click()
            page.get_by_role('button', name='Kết thúc lựa chọn', exact=True).click()
            assert len(calls) == count
            expect(page.locator('.pickup-replay')).to_contain_text('Đón thành công')
            check('Đổi chính sách và phát lại không gọi lại định tuyến hoặc đổi dữ liệu')
            page.get_by_role('button', name='Về đầu lựa chọn', exact=True).click()
            marker = page.locator('.leaflet-marker-icon[aria-label^="Điểm đón:"]')
            marker.scroll_into_view_if_needed(); position = marker.bounding_box()
            page.mouse.move(position['x'] + position['width'] / 2, position['y'] + position['height'] / 2)
            page.mouse.down(); page.mouse.move(position['x'] + 85, position['y'] + 45, steps=10); page.mouse.up()
            expect(page.locator('.routing-overlay')).to_be_visible()
            expect(page.locator('.routing-overlay')).to_have_count(0)
            assert len(calls) == count + 4
            assert page.locator('.driver-marker').count() == 3
            check('Kéo ghim đổi điểm đón, tài xế vẫn ở các điểm xuất phát cố định')
            good_point = page.locator('.selected-pickup').inner_text()
            behavior['fail'] = True
            page.get_by_label('Vĩ độ điểm đón').fill('10.77777'); page.get_by_label('Kinh độ điểm đón').fill('106.69999')
            page.get_by_role('button', name='Dùng điểm này', exact=True).click()
            expect(page.get_by_role('alert')).to_contain_text('đang bận')
            assert page.locator('.selected-pickup').inner_text() == good_point
            check('Lỗi tuyến đường giữ snapshot cũ, hiển thị lỗi và không bịa km/ETA')
            page.set_viewport_size({'width': 390, 'height': 844})
            page.screenshot(path=str(evidence / 'fixed_fleet_mobile.png'), full_page=True, animations='disabled')
            assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth + 1')
            assert not errors, errors
            report.update(passed=True, javascript_errors=errors, provider_calls=len(calls))
            context.close(); browser.close()
    except Exception as error:
        report['error'] = str(error); raise
    finally:
        (evidence / 'fixed_fleet_report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
        server.terminate()
        try: server.wait(timeout=10)
        except subprocess.TimeoutExpired: server.kill(); server.wait()
        provider.shutdown(); provider.server_close(); log.close()


if __name__ == '__main__':
    main()
