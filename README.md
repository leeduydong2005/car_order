# Nhóm 06 · Demo điều phối yêu cầu đặt xe

Ứng dụng tiếng Việt để so sánh A, B0 và B60 trên **8 ca độc lập, 24 kết quả**, xem từng lời mời và tái lập số liệu bằng CSV. Đặc tả gốc: [CODEX_DEMO_DIEU_PHOI.md](CODEX_DEMO_DIEU_PHOI.md).

**Dữ liệu giả định. Mọi thời gian trong mô hình đều tính bằng giây.** Không dùng bản đồ, API, khóa bí mật hay đăng nhập. Sau khi chuẩn bị môi trường, ứng dụng chạy ngoại tuyến.

## Mở demo trên Windows

Máy hiện tại đã được cài môi trường `.venv`. **Nhấp đúp `start_demo.cmd`**, sau đó dùng địa chỉ <http://127.0.0.1:8501>. Giữ cửa sổ lệnh khi demo; nhấn `Ctrl+C` để dừng.

Trên máy mới:

1. Giải nén toàn bộ thư mục vào ổ cứng; giữ `assets/vendor` cùng mã nguồn.
2. Có Internet ở lần chuẩn bị đầu tiên, nhấp đúp `setup.cmd`. Script chuẩn bị CPython Windows 3.12, môi trường ảo, thư viện đã khóa phiên bản, chạy kiểm thử và xuất CSV.
3. Nhấp đúp `start_demo.cmd`. Những lần mở sau không cài hoặc tải tài nguyên.

Script ưu tiên môi trường CPython 3.12 đang hoạt động hoặc Python được uv quản lý đã có trên máy. Nếu chưa có, uv tải Python vào `.runtime/python`. Cache đặt trong `.uv-cache`; không thay đổi Python mặc định hay PATH của hệ thống. Nếu thiếu uv, script tải bản Windows 0.12.9 vào `.runtime`. Máy Windows khác cần chạy setup riêng; `.venv` không phải gói Python di động.

Nếu cổng 8501 đang được một ứng dụng khác sử dụng, có thể dùng lệnh dưới với `--server.port 8502`. Nếu trình duyệt không tự mở, nhập địa chỉ được in trong terminal.

## Chạy bằng terminal

Từ thư mục dự án, dùng trực tiếp Python của môi trường ảo; không cần kích hoạt PowerShell profile:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m dispatch --suite base --out exports
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Đây lần lượt là các lệnh `python -m unittest discover -s tests -v`, `python -m dispatch --suite base --out exports`, `python -m streamlit run app.py` khi dùng đúng interpreter. Nghiệp vụ và CLI chỉ dùng thư viện chuẩn, chạy được với Python 3.11+. Giao diện dùng các phiên bản đã khóa trong `uv.lock` và `requirements.txt`.

Chạy riêng một ca hoặc ngưỡng:

```powershell
.\.venv\Scripts\python.exe -m dispatch --case 3 --policy B60 --trace
.\.venv\Scripts\python.exe -m dispatch --case 1 --policy B --delta 29 --out exports_custom
.\.venv\Scripts\python.exe demo_dieu_phoi.py --case tre_phan_hoi --delta 60
```

`--policy B --delta N` tạo chính sách BN; `--policy B0`/`B60` luôn dùng đúng ngưỡng trong tên. Không truyền `--policy` thì chạy bộ A/B0/B60 chuẩn. Lệnh tương thích phụ lục `demo_dieu_phoi.py` chạy A và B(Δ), tái sử dụng engine chính.

## Sử dụng và thuyết trình 2–3 phút

| Thời lượng | Thao tác và ý giải thích |
|---|---|
| 0:00–0:30 | Trang **Một yêu cầu**, chọn ca 1. Cho giảng viên dự đoán từ km, ETA và tải của A/B/C; chạy từng chính sách. |
| 0:30–1:00 | Trang **Thử ngưỡng**, ca 1, chạy Δ29 rồi Δ30. B đổi sang C vì 330 ≤ 300 + 30. Hạn tìm vẫn là 60 s. |
| 1:00–1:30 | Ca 3/B60: dùng **Tiến →** hoặc thanh bước. C mời @0, hết hạn @20; B mời @20, nhận @30; C trả lời muộn @35 bị bỏ qua; B đón @330. |
| 1:30–2:10 | Trang **So sánh**, chạy tám ca; chọn dòng ca 6/B60 để thấy ETA C=330 và thực tế=600; chọn ca 7/A để thấy có nhận nhưng không có đón. Có thể dùng ô **Mở chi tiết một kết quả** nếu chưa chọn dòng. |
| 2:10–2:40 | Đọc KPI cùng tử/mẫu và n. Biểu đồ B60−A chỉ dùng giao các ca được đón; âm là đón sớm hơn. Sang **Xuất minh chứng** tải CSV/ZIP. |
| 2:40–3:00 | Mở **Sơ đồ quy trình**, chỉ vòng mời lại, hạn tìm và nhánh hủy sau ghép; tải BPMN có DI. |

Trong **Một yêu cầu**, nhật ký chỉ hiển thị đến bước hiện tại. Thời gian thực tế và kết quả cuối chỉ xuất hiện khi đến cuối; bản CSV tải xuống chứa toàn bộ lần chạy. Trong **So sánh**, các yêu cầu đã hoàn tất nên có thể xem đầy đủ diễn biến. Kết quả ngưỡng tùy chỉnh có run_id riêng, không ghi đè bộ chuẩn. **Khôi phục dữ liệu gốc** xóa kết quả phiên và đưa cấu hình về mặc định; bấm chạy tám ca để sinh lại bộ chuẩn.

## Quy ước mô hình và dữ liệu

- Snapshot chỉ chứa mã xe, km đường bộ đến điểm đón, ETA, cuốc trong 30 phút và các điều kiện đủ/loại. Bộ chọn xe không nhận phản hồi tương lai, thời điểm hủy hoặc thời gian đi thực tế.
- A chọn nhỏ nhất theo `(km, mã xe)`. B tính lại ETA nhỏ nhất mỗi lượt, giữ `ETA ≤ min ETA + Δ`, rồi chọn `(tải, ETA, mã xe)`. Mã xe so sánh theo chuỗi tăng dần.
- Tải là snapshot đầu ca; mỗi ca đặt lại toàn bộ trạng thái. Không mô phỏng lịch sử cửa sổ 30 phút hoặc phân bổ dài hạn.
- Hạn tìm 60 s độc lập với Δ; hạn offer 20 s. Chi phí chọn/gửi bằng 0. Tối đa một offer mở; không mời lại xe đã được mời trong cùng request.
- Khi cùng giờ: **hủy → hạn tìm → hết hạn offer → phản hồi**. Phản hồi đúng giây hết hạn offer không được nhận. `sequence` ghi thứ tự xử lý; thao tác xét và gửi ngay sau đóng offer có thể cùng giây.
- Tại t=0, hủy được xử lý trước khi xét xe. Nhận hợp lệ thì ngừng hạn tìm; hủy trước hoặc đúng giờ đón thắng đón. Khách lên xe ngay khi tài xế đến. Sự kiện sau kết thúc không làm thay đổi kết quả.
- Trong CSV, `t0`, `t1`, `t2` là các thời điểm đặt/nhận/đón từ gốc đồng hồ của ca; **`t2` không phải khoảng thời gian đi đón**. `T1_s=t1−t0`, `T2_s=t2−t1`, `T_s=t2−t0`. T1 có thể có khi hủy sau ghép; t2/T2/T chỉ có khi đón thật.
- Ô trống là không có dữ liệu; `0` là giá trị hợp lệ. Tỷ lệ dùng toàn bộ request. Trung bình riêng dùng lượt đón của mỗi chính sách. Trung bình giao dùng các case_id thành công chung; biểu đồ tính giao riêng cho hai chính sách đang chọn. P90 là phần tử thứ `ceil(0.9n)` của dãy tăng, đếm từ 1. Khi n=0, thời gian chờ chưa xác định.
- Thiếu/km âm/ETA âm/tải âm hoặc không hợp lệ làm xe bị loại và lưu lý do. Thời gian sự kiện âm, Δ âm, mã xe trùng hoặc thiếu cấu hình hành vi bị báo lỗi.

## Cấu trúc và tệp bàn giao

| Đường dẫn | Nội dung |
|---|---|
| `app.py` | Giao diện Streamlit năm khu vực |
| `dispatch/` | Dữ liệu ca, kiểu dữ liệu, chọn xe, engine sự kiện, KPI, xuất CSV và CLI |
| `demo_dieu_phoi.py` | CLI tương thích các lệnh trong phụ lục |
| `tests/` | Kiểm thử nghiệp vụ, CSV/CLI, cấu trúc BPMN và Streamlit AppTest |
| `assets/dispatch.bpmn` | BPMN 2.0 và DI: vị trí nút, cạnh, nhãn |
| `assets/vendor/` | Viewer bpmn-js 18.9.1, giấy phép và SHA-256 |
| `exports/` | Bốn CSV của một lần chạy bộ chuẩn bằng CLI |
| `validation/` | Log kiểm thử, báo cáo JSON, ảnh UI và file tải từ trình duyệt |
| `setup.cmd`, `start_demo.cmd` | Chuẩn bị môi trường và mở demo bằng nhấp đúp |

CSV mã hóa UTF-8 BOM, dùng dấu phẩy, tiêu đề trường ổn định để phân tích bằng mã:

- `events.csv`: định danh run/request/case/policy, Δ, `sequence`, `at_s`, sự kiện, xe, offer; thời điểm hết hạn offer nếu có.
- `requests.csv`: một dòng/request, các mốc thời gian, kết thúc, xe nhận, số offer, T1/T2/T và hai hạn thời gian.
- `decisions.csv`: mỗi ứng viên mỗi lượt xét, đặc trưng và điều kiện đủ/loại, ETA nhỏ nhất, ngưỡng, thứ hạng, lý do chọn/loại; liên kết về sự kiện `decision` bằng `sequence`.
- `summary.csv`: KPI theo chính sách, giá trị, đơn vị, tử/mẫu hoặc n, danh sách ca trong trung bình giao.

`run_id` thay đổi mỗi lần chạy; so sánh tái lập theo case/policy và giá trị nghiệp vụ, không yêu cầu UUID giống nhau. Toàn bộ suite dùng một run_id, mỗi request và offer có ID riêng.

BPMN là sơ đồ mô tả (`isExecutable=false`), có một pool nền tảng và subprocess tìm xe. Timer 60 s gắn vào subprocess tìm, timer 20 s gắn vào task chờ phản hồi; hủy khi tìm và khi chờ đón là hai nhánh riêng. Quy tắc ưu tiên khi trùng giờ được chú thích trong sơ đồ và thực thi trong Python. Viewer nhập chính XML tải xuống; watermark bpmn.io và giấy phép được giữ nguyên.

## Kiểm chứng và tái chạy

Chi tiết các lệnh đã thực sự chạy và giới hạn kiểm chứng nằm trong [VALIDATION.md](VALIDATION.md). Log đầy đủ và số liệu tính lại ở `validation/`.

Để chạy lại kiểm thử trình duyệt trên Chrome/Edge đã có, cài nhóm thư viện phát triển:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/setup.ps1 -IncludeDev
.\.venv\Scripts\python.exe -X utf8 tools/browser_smoke.py
.\.venv\Scripts\python.exe -X utf8 tools/verify_delivery.py
```

`browser_smoke.py` dùng trình duyệt có sẵn, không tải Chromium. Có thể truyền `--browser "đường_dẫn_chrome.exe"` và `--url http://127.0.0.1:8501`. Mặc định script khởi động server ở một cổng trống, kiểm tra rồi dừng server; mọi HTTP(S) ra ngoài localhost bị chặn trong trình duyệt. `verify_delivery.py` lưu log test/CLI, tái xuất bộ chuẩn và tính lại KPI từ CSV. Hai script này cập nhật minh chứng của lần kiểm tra mới.

Nếu sửa BPMN, cập nhật `tools/build_bpmn.py`, chạy `python tools/build_bpmn.py` rồi kiểm lại parser và viewer. Không sửa số kỳ vọng để che sai lệch; xuất ca, chính sách, CSV và nhật ký liên quan để nhóm đối chiếu.

## Phân công, khai báo và phạm vi bàn giao

Hai thành viên tự điền, kèm tệp hoặc commit minh chứng; không coi các ô trống là công việc đã thực hiện:

| Người thực hiện | Chuẩn bị/đối chiếu dữ liệu | Dự đoán bằng tay | Mở XML và thử giao diện | Minh chứng |
|---|---|---|---|---|
| Thành viên 1: … | … | … | … | … |
| Thành viên 2: … | … | … | … | … |

AI đã hỗ trợ: phân tích đặc tả, lập kế hoạch, viết mã Python/UI, sinh BPMN, viết kiểm thử, chạy kiểm chứng tự động, xuất dữ liệu và soạn hướng dẫn. Việc mở UI/nhập XML trong minh chứng hiện tại do tự động hóa Chrome thực hiện, không phải xác nhận thao tác của thành viên.

Chưa có tài liệu quan sát thực tế trong thư mục; dữ liệu mẫu không đại diện đo đạc ngoài đời. Chưa triển khai mô phỏng nối tiếp/độ nhạy, chưa soạn `Nhom06_GanYeuCauDatXe_BaoCao.pdf`, chưa đăng Drive. Nhóm tự bổ sung liên kết và cấp quyền xem theo quy định lớp: **…**.
