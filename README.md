# Car Order · Website mô phỏng đặt xe

Giữ nguyên **3 tài xế A/B/C**, tự chọn điểm đón trên bản đồ thật và so sánh A/B0/B60 sẽ chọn ai, vì sao. Mô phỏng kết thúc **tại lúc đón khách**. Các ca kiểm thử, trình sửa kịch bản và Streamlit vẫn có trong khu vực đối chiếu.

Giao diện React/TypeScript/Leaflet gọi FastAPI. `dispatch/` vẫn là lõi Python dùng chung cho website, CLI và Streamlit; không viết lại thuật toán ở frontend.

## Mở website trên Windows

1. Lần đầu cần Internet và **Node.js 24 LTS** để build giao diện. Python được chuẩn bị bằng uv.
2. Nhấp đúp **setup.cmd** để đồng bộ phụ thuộc đã khóa, build và chạy test.
3. Nhấp đúp **start.cmd**, mở http://127.0.0.1:8501. Nhấn Ctrl+C trong cửa sổ lệnh để dừng.

Sau khi build, mở website chỉ cần Python trong `.venv`, không cần Node. **Nền bản đồ và điểm đón mới cần Internet**. Khi chọn điểm mới, backend lấy đường bộ từ OSRM rồi chốt cùng một snapshot cho cả ba chính sách. Đổi chính sách/phát lại không gọi lại tuyến. Điểm khởi đầu và các ca gốc dùng tuyến đã lưu, có thể xem khi không có mạng; mất nền bản đồ vẫn thấy xe và tuyến.

`start.cmd --no-browser` không tự mở trình duyệt. `start_analysis.cmd` mở Streamlit cũ tại cổng **8502** để đối chiếu.

```powershell
.\.venv\Scripts\python.exe -m webapp --port 8503 --open
.\.venv\Scripts\python.exe -m dispatch --suite base --out exports
.\.venv\Scripts\python.exe -m dispatch --case 3 --policy B60 --trace
.\.venv\Scripts\python.exe -m dispatch --case 1 --policy B --delta 29
.\.venv\Scripts\python.exe -m streamlit run app.py --server.port 8502
```

## Sử dụng

- **Chọn điểm đón (mặc định):** bấm bản đồ, kéo ghim đón hoặc nhập vĩ độ/kinh độ rồi bấm Dùng điểm này. Ba xe giữ nguyên vị trí ban đầu, tải và phản hồi. Km/ETA được tính lại theo đường đến điểm vừa chọn; ba thẻ A/B0/B60 cho thấy tài xế được mời và lý do. Chọn một thẻ rồi phát xe đến đón.
- **Đội xe cố định:** A/B/C xuất phát từ d1/d2/d3, tải lần lượt 2/4/1 cuốc trong 30 phút, đều nhận sau 10 giây. ETA mô phỏng bằng thời gian tuyến OSRM nhân hệ số cố định: A=3× (giả định đi chậm), B=C=1×. Thời gian đi thực tế trong chế độ này bằng ETA mô phỏng. Đây không phải dữ liệu giao thông trực tiếp; hệ số không đổi khi di chuyển điểm đón.
- **Phạm vi điểm đón:** trong 20 km quanh đội xe trung tâm TP.HCM, đưa về đường ô tô gần nhất trong 200 m. Không tìm được đường thì báo lỗi hoặc loại xe không thể đến đón, không thay bằng khoảng cách thẳng. Lỗi dịch vụ giữ điểm đã chốt trước đó. Snapshot của cùng tọa độ được cache trong bộ nhớ 30 phút (tối đa 128 điểm); khởi động lại server xóa cache.
- **Ca kiểm thử:** chọn ca, điểm đón/đến mẫu và A/B0/B60 hoặc Delta tùy chỉnh. Đây là khu vực đối chiếu giữ bộ tám ca gốc, tách khỏi màn hình đội xe cố định.
- **Phát lại:** phát/tạm dừng, 1×/5×/10×, về đầu, lùi/tiến sự kiện hoặc đến kết thúc. Thanh thời gian xử lý tất cả sự kiện đã xảy ra tại giây đang xem; nút bước cho xem riêng thứ tự các sự kiện trùng giờ.
- **Trên điện thoại:** ba nút Chuyến xe / Diễn biến / Phát lại ở cuối màn hình mở các bảng từ dưới lên; đóng bảng để xem lại toàn bộ bản đồ.
- **Quyết định / Nhật ký:** dữ liệu hiển thị đến thời điểm hiện tại. Hành vi tiềm năng và thời gian thực tế nằm trong phần phân tích sau kết thúc.
- **Sửa tình huống:** nút cấu hình cạnh tên ca. Thêm/xóa xe, đổi vị trí, km/ETA/tải, điều kiện đủ, hành vi nhận/từ chối/trễ, thời gian đi, giờ khách hủy. Hạn tìm, hạn offer và Delta độc lập. Nút lấy km/ETA từ tuyến điền thông số địa lý đã lưu.
- **Kịch bản:** tám ca gốc được bảo vệ; sửa tạo bản sao. Bản tùy chỉnh lưu trong localStorage. Xuất/nhập JSON để giữ bản sao hoặc chuyển máy; dữ liệu nhập được API kiểm tra. Đổi điểm trên màn hình tạo bản nháp, giữ km/ETA giả định; mở trình sửa để lưu hoặc lấy lại thông số tuyến.
- **So sánh:** cùng kịch bản qua A/B0/B60, hoặc tám ca × ba chính sách. Mỗi dòng có nút xem trên bản đồ. Tải CSV/ZIP từ chính lần chạy đang xem.
- **Quy trình:** xem và tải BPMN 2.0 có DI bằng viewer cục bộ.

Khôi phục bộ gốc đưa màn hình về ca 1, không xóa kịch bản cá nhân. LocalStorage gắn với trình duyệt, địa chỉ và cổng; không có tài khoản hoặc cơ sở dữ liệu.

## Bản đồ và giả định

Khu vực mẫu ở trung tâm TP.HCM. Chế độ chính dùng 3 vị trí xe cố định và điểm đón tự chọn. `assets/map_catalog.json` giữ 18 tuyến chuẩn (ba điểm đón mẫu, sáu mốc xe) để đối chiếu và khởi tạo ngoại tuyến. Điểm mới lấy tuyến lúc người dùng chọn. Mỗi snapshot mới trả GeoJSON, khoảng cách đường bộ, thời gian cơ sở, hệ số ETA, nguồn và thời điểm chốt; không phải GPS đo trực tiếp.

- Tám ca chuẩn giữ nguyên km/ETA gốc để tái lập kết quả; tuyến trên bản đồ minh họa địa lý. Không tự thay số chuẩn bằng khoảng cách hình học.
- Xe mới mặc định lấy thông số tuyến lưu sẵn. Km, ETA và thời gian đi thực tế có thể chỉnh độc lập để tạo giả định.
- Tuyến luôn hướng **từ tài xế đến điểm đón**. Điểm đến chỉ là ngữ cảnh; chưa mô phỏng chở khách đến đích hoặc giá cước.
- Thuộc tính xe máy dùng để thử điều kiện lọc; tuyến mẫu dùng định tuyến ô tô, không phải bộ tuyến chuyên dụng xe máy.
- `tools/fetch_routes.py` chỉ dùng khi chủ động chuẩn bị dữ liệu. Mặc định tái sử dụng catalog, không gọi mạng. `--refresh` lấy lại tuyến và cần kiểm thử lại snapshot.

Giữ attribution © OpenStreetMap contributors và cache trình duyệt thông thường; không tải trước vùng bản đồ. Nguồn: [OSM tile policy](https://operations.osmfoundation.org/policies/tiles/), [OSRM](https://project-osrm.org/docs/v5.15.2/api/), [Leaflet](https://leafletjs.com/).

## Logic mô phỏng và dữ liệu

A tối thiểu hóa `(km, driver_id)`. B tính lại min ETA mỗi lượt, giữ `ETA <= min ETA + Delta`, rồi tối thiểu hóa `(load, ETA, driver_id)`. B0 vẫn phá hòa theo tải nếu cùng ETA. Snapshot gồm km/ETA/tải/điều kiện xe; bộ chọn không nhận phản hồi tương lai, thời gian thực tế hoặc giờ hủy.

Ưu tiên cùng giây: **hủy → hạn tìm → hết hạn offer → phản hồi**. Hủy thắng khi trùng giờ đón. Nhận hợp lệ ngừng hạn tìm. Tối đa một offer mở, không mời lặp xe, phản hồi cũ bị bỏ qua. Tải là snapshot đầu ca; chi phí chọn/gửi bằng 0; mỗi ca độc lập.

Engine tính kết quả trước, website phát lại nhật ký. Tốc độ, tạm dừng và tua lại không đổi kết quả. Hủy sau ghép làm xe dừng tại vị trí tương ứng thời điểm kết thúc.

`t0/t1/t2` là giờ đặt/nhận/đón. `T1=t1-t0`, `T2=t2-t1`, `T=t2-t0`. Chỉ có t2 khi đón thật; ô trống là không có, 0 là giá trị hợp lệ. Tỷ lệ dùng toàn bộ request; trung bình/P90 chỉ dùng lượt đón. So sánh cặp dùng giao ca được đón; trung bình giao trong bảng dùng giao mọi chính sách đang báo cáo. P90 là phần tử thứ `ceil(0.9n)` của dãy tăng; n=0 hiển thị chưa xác định.

Bốn CSV UTF-8 BOM: `events.csv` sự kiện/thứ tự; `requests.csv` một dòng/request; `decisions.csv` mỗi xe mỗi lượt; `summary.csv` KPI kèm tử/mẫu hoặc n. UUID thay đổi giữa lần chạy, số liệu nghiệp vụ có thể tái lập.

## API và phát triển

| Endpoint | Nội dung |
|---|---|
| GET /api/catalog | Điểm, tuyến, tám kịch bản và nhãn |
| POST /api/scenarios/validate | Kiểm và chuẩn hóa kịch bản JSON |
| POST /api/simulate | `{scenario, policy: {rule, delta_s}}` |
| POST /api/compare | `{scenario}` hoặc `{suite: true}` |
| POST /api/pickup/compare | `{lat, lon}`; đội xe do server cố định, trả cả A/B0/B60 và map_context |
| GET /api/health | Trạng thái server |

Kịch bản có `version:1`, `id/title/description`, `pickup_id/destination_id`, `required_vehicle`, `cancel_at_s`, `search_limit_s/offer_limit_s` và `candidates` chứa đặc trưng xe, `origin_id` cùng hành vi. Mã xe trùng, vị trí sai, thời gian âm, hạn không dương hoặc trường ngoài schema trả HTTP 422. Km/ETA/tải thiếu hoặc âm được giữ để engine loại xe kèm lý do. Tối đa 100 xe/kịch bản.

Response gồm `scenarios/results/summary/differences/exports`; exports là bốn CSV và ZIP base64 sinh bởi Python từ cùng kết quả/run_id. Endpoint điểm đón tự chọn bổ sung `map_context`: điểm đã đưa về đường, các tuyến, đội xe cố định, tọa độ yêu cầu, mô hình ETA, snapshot_id và prepared_at. Cache chỉ phục vụ lại snapshot, không cập nhật vị trí/tải sau mỗi lần thử. API không nhận tài xế do client gửi ở chế độ này và không tin KPI do frontend tính. Có thể cấu hình dịch vụ tương thích OSRM bằng biến môi trường `CAR_ORDER_OSRM_URL`; mặc định dùng dịch vụ demo công cộng.

Sau khi backend mở tại 8501, phát triển frontend trong terminal riêng:

```powershell
cd frontend
npm ci
npm run dev
```

Vite proxy `/api`, `/assets`, `/process` về backend. Build dùng `/web-assets/`, tách khỏi tài nguyên địa lý/BPMN `/assets/`.

## Kiểm thử

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/setup.ps1 -IncludeDev
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
cd frontend
npm test
npm run build
cd ..
.\.venv\Scripts\python.exe -X utf8 tests/browser_test.py
.\.venv\Scripts\python.exe -X utf8 tests/pickup_browser.py
```

Nhóm `test` cài HTTPX cho TestClient; `dev` thêm Playwright. Browser test dùng Chrome/Edge đã cài trên Windows, không tải Chromium; chặn HTTP(S) ngoài localhost và không tải/quét tile. `browser_test.py` kiểm các chức năng đối chiếu cũ; `pickup_browser.py` kiểm bấm/kéo ghim, đội xe không đổi, snapshot dùng chung, lỗi mạng và giao diện điện thoại với dịch vụ tuyến thử nghiệm cục bộ. Kiểm API bao gồm đường thực đã lưu và mock tình huống lỗi; đã gọi OSRM thật riêng cho một điểm tự chọn. Minh chứng được ghi vào `validation/` có gitignore.

| Thành phần | Vai trò |
|---|---|
| frontend/ | React/TypeScript, Leaflet, trình sửa, phát lại và so sánh |
| webapp/ | FastAPI, kiểm JSON, adapter và phục vụ frontend |
| dispatch/ | Nghiệp vụ Python, tám ca, KPI, CSV và CLI |
| app.py | Streamlit để đối chiếu |
| assets/ | Catalog tuyến, BPMN và viewer/giấy phép |
| tests/ | Unit, API, Streamlit và Chrome đầu cuối |
| tools/ | Chuẩn bị tuyến, sinh BPMN và lấy viewer |

Phiên bản đầu chạy tại máy. Hosting công khai, GPS trực tiếp, tài khoản/thanh toán và lịch nhiều yêu cầu là các hướng mở rộng riêng.
