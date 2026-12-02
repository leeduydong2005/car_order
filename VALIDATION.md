# Biên bản kiểm chứng demo Nhóm 06

Ngày kiểm tra: **29/11/2026**, múi giờ Việt Nam. Thời điểm cụ thể, interpreter và mã lần chạy lưu trong [validation/verification.json](validation/verification.json). Tài liệu này ghi kết quả thực thi trên máy hiện tại.

## Những bước đã chạy đạt

| Lệnh / phương pháp | Kết quả | Minh chứng |
|---|---|---|
| `powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/setup.ps1 -IncludeDev` | Exit 0; đồng bộ phụ thuộc, kiểm tra UI/nghiệp vụ và xuất 24 request | Script chuẩn bị môi trường đã chạy trên môi trường hiện có |
| `.\.venv\Scripts\python.exe -m unittest discover -s tests -v` | **36 tests, OK, không skip** | [unittest.log](validation/unittest.log) |
| `.\.venv\Scripts\python.exe -m dispatch --suite base --out exports` | Exit 0; đủ 24 kết quả | [cli.log](validation/cli.log), [requests.csv](exports/requests.csv) |
| `python -m streamlit run app.py` bằng Python trong `.venv`, server headless trên cổng trống do script chọn | Server khởi động; trình duyệt Chrome truy cập được | [browser_server.log](validation/browser_server.log) |
| `.\.venv\Scripts\python.exe -X utf8 tools/browser_smoke.py` | **6 nhóm kiểm tra đầu cuối đạt**, không lỗi JavaScript | [browser_report.json](validation/browser_report.json) |
| `.\.venv\Scripts\python.exe -X utf8 tools/verify_delivery.py` | Tính lại toàn bộ KPI từ CSV; khớp summary; kiểm tra chéo báo cáo trình duyệt | [verification.json](validation/verification.json) |

Các lệnh có `python` trong mô tả đều dùng `.venv/Scripts/python.exe`, CPython Windows 3.12.14. Python MSYS trên PATH chưa có pip không được dùng để chạy giao diện.

## Bộ số liệu nghiệm thu

Cả 24 đầu ra đã được `unittest` đối chiếu với bảng nghiệm thu trong tài liệu yêu cầu; giá trị kỳ vọng nằm trong test, không cấp cho UI.

| Chỉ số tính lại từ CSV | A | B0 | B60 |
|---|---:|---:|---:|
| Có nhận / toàn bộ | 5/8 | 5/8 | 5/8 |
| Được đón / toàn bộ | 4/8 | 5/8 | 5/8 |
| Chờ TB tập đón riêng (s) | 490 | 310 | 388 |
| n tập đón riêng | 4 | 5 | 5 |
| Chờ TB giao ca (s) | 490 | 310 | 400 |
| n giao ca | 4 | 4 | 4 |
| P90 (s) | 490 | 310 | 610 |

Giao A/B60 gồm ca 1,2,3,6; chênh lệch B60−A lần lượt **−150, −170, −160, +120 s**. Các trường `csv_recomputed_metrics`, `paired_b60_minus_a_s` và `artifact_sha256` trong JSON cho phép đối chiếu đúng lần xuất.

Kiểm thử bổ sung đã chạy: hòa khoảng cách/ETA/tải; B0 vẫn phá hòa theo tải; loại xe không đủ điều kiện và thiếu/âm/NaN/vô hạn; Δ29/30; các thời gian bằng 0; hủy đúng giờ nhận/đón; hủy t=0; phản hồi đúng hạn offer/hạn tìm; ưu tiên các hạn khi trùng giờ; nhận hợp lệ ngừng hạn tìm; phản hồi cũ không sửa trạng thái; tối đa một offer mở; không mời lặp; đúng một kết thúc/request; toàn bộ ca hủy và không có trung bình/P90 giả bằng 0.

## Trình duyệt, tải file và ngoại tuyến

Chrome có sẵn trên máy đã chạy headless bằng Playwright; không tải thêm Chromium. Script mở server thật, thao tác điều khiển thật và lưu file qua cơ chế download của trình duyệt:

1. Chọn ca 3/B60, tiến bước và xem đón tại giây 330.
2. Chạy Δ29 chọn B và Δ30 chọn C, hạn tìm vẫn 60.
3. Chạy so sánh 24 kết quả; mở ca 6/B60 và ca 7/A bằng điều khiển chọn chi tiết.
4. Tải **4 CSV và ZIP**; đọc lại `requests.csv` có **24 dòng dữ liệu**; tính lại trung bình B60 **388 s**. Các CSV trong ZIP khớp byte với các CSV tải riêng.
5. Mở viewer BPMN, xác nhận nhập XML **0 cảnh báo**, có các nút đã render và watermark bpmn.io; tải XML khớp byte với nguồn.
6. Tải lại ứng dụng và chạy lại suite trong lúc chặn mọi HTTP(S) ngoài localhost.

Trong lần chạy đạt: **0 lỗi JavaScript, 0 yêu cầu HTTP(S) ra ngoài**. Đây là kiểm chứng chạy khi chặn mạng ngoài trong trình duyệt, không phải tuyên bố đã rút cáp mạng hoặc kiểm tra trên mọi máy. Server thực thi nghiệp vụ cục bộ, không có lời gọi mạng trong engine, KPI hay UI; việc tải phụ thuộc chỉ thuộc bước setup.

File tải thực tế ở [validation/downloads](validation/downloads), có run_id riêng với bộ CLI trong `exports/`. Chỉ số nghiệp vụ khớp; run_id thay đổi là chủ ý.

Ảnh chụp từ trình duyệt thật:

- [Một yêu cầu](validation/single_request.png)
- [So sánh và biểu đồ](validation/comparison.png)
- [BPMN trong viewer](validation/bpmn_viewer.png)

## BPMN

Đã dùng **hai phương pháp**: parser `xml.etree.ElementTree` kiểm ID, tham chiếu nguồn/đích, một pool, timer gắn đúng đối tượng, bounds và waypoints trong DI; sau đó viewer **bpmn-js 18.9.1** nhập và render XML thật trong Chrome với **0 cảnh báo**.

Luồng sơ đồ đối chiếu engine: ca 3 đi vòng hết hạn offer rồi xét lại; ca 7 đi nhánh hủy khi đang đợi đón; ca 8 có ba offer rồi timer tổng kết thúc ở giây 60. Sơ đồ có `isExecutable=false`, dùng giải thích nghiệp vụ; Python là nơi thực thi mô phỏng.

## Giới hạn kiểm chứng và việc nhóm tự bổ sung

- Đã chạy phần thân script setup qua PowerShell trên môi trường hiện tại; chưa thử quy trình cài mới trên một máy Windows sạch hoặc thao tác nhấp đúp thủ công trong Explorer.
- Đã thao tác bằng tự động hóa Chrome và AppTest. Chưa thay thế việc hai thành viên tự mở UI/XML và ký xác nhận trong mẫu README. Luồng chọn dòng của bảng dùng cơ chế selection của Streamlit; ca 6/7 được kiểm đầu cuối qua ô chọn chi tiết tương đương.
- Chưa mở XML bằng ứng dụng desktop Camunda Modeler riêng; việc nhập bằng viewer thực và parser đã thực hiện như trên.
- Không có dữ liệu quan sát thực tế, báo cáo PDF hay liên kết Drive trong bộ đầu vào; chưa tạo hoặc đăng các tài liệu này.
- Mô phỏng dài hạn và độ nhạy ngoài bộ tám ca chưa được triển khai, đúng phạm vi đã chốt.
