# Car Order Dispatch · Hệ thống điều phối yêu cầu đặt xe

Ứng dụng mô phỏng, đối chiếu chính sách điều phối và phân tích KPI cho bài toán gán yêu cầu đặt xe cho tài xế. Mọi mốc thời gian trong mô hình được tính bằng giây (`s`); phần lõi nghiệp vụ viết thuần bằng thư viện chuẩn Python 3.11+ và chạy ngoại tuyến hoàn toàn sau bước cài đặt môi trường.

## Tính năng chính

- **Engine mô phỏng sự kiện rời rạc (`dispatch/`)**: Hàng đợi ưu tiên xử lý hủy yêu cầu, hạn tìm xe (`60 s`), hạn phản hồi lời mời (`20 s`), phản hồi tài xế (nhận/từ chối/trễ) và thời điểm đón khách.
- **Chính sách điều phối (`A`, `B0`, `B(Δ)`)**:
  - **A**: chọn ứng viên đủ điều kiện nhỏ nhất theo `(km, driver_id)`.
  - **B(Δ)**: lọc ứng viên có `ETA ≤ min ETA + Δ` ở từng lượt mời, sau đó chọn nhỏ nhất theo `(load, ETA, driver_id)`.
- **Giao diện trực quan Streamlit (`app.py`)**:
  - **Một yêu cầu**: chạy đơn ca và tua từng bước sự kiện mà không làm lộ trước diễn biến tương lai.
  - **So sánh**: chạy đồng loạt 8 kịch bản chuẩn × 3 chính sách (`24` kết quả), tính KPI và vẽ biểu đồ chênh lệch cặp.
  - **Thử ngưỡng**: thử nghiệm giá trị `Δ` tùy chỉnh với `run_id` riêng biệt, giữ nguyên hạn tìm độc lập `60 s`.
  - **Xuất dữ liệu**: tải 4 bảng CSV (UTF-8 BOM) hoặc tệp nén `.zip`.
  - **Sơ đồ quy trình**: xem và tải tệp `BPMN 2.0` kèm tọa độ DI qua viewer `bpmn-js` nhúng cục bộ.

## Cài đặt và khởi chạy (Windows)

1. Ở lần cài đặt đầu tiên (cần Internet để tải môi trường và khóa phụ thuộc), nhấp đúp `setup.cmd`.
2. Để mở ứng dụng web, nhấp đúp `start.cmd` và truy cập <http://127.0.0.1:8501>.

## Chạy bằng dòng lệnh

Từ thư mục gốc dự án:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -m dispatch --suite base --out exports
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Chạy riêng một ca hoặc một ngưỡng `Δ`:

```powershell
.\.venv\Scripts\python.exe -m dispatch --case 3 --policy B60 --trace
.\.venv\Scripts\python.exe -m dispatch --case 1 --policy B --delta 29 --out exports_custom
```

## Quy ước mô hình và dữ liệu xuất

- **Ưu tiên khi trùng giây**: `khách hủy → hạn tìm → hết hạn lời mời → phản hồi`. Hủy trước hoặc đúng giây đón thắng đón; nhận hợp lệ sẽ ngừng đồng hồ hạn tìm.
- **Chỉ số thời gian**: `T1 = t1 - t0` (thời gian đến lúc ghép), `T2 = t2 - t1` (thời gian đi đón thực tế), `T = t2 - t0` (tổng thời gian chờ). Ô trống là không có dữ liệu (`None`), `0` là giá trị hợp lệ tại giây 0.
- **Định dạng CSV xuất ra (`--out`)**:
  - `events.csv`: nhật ký từng sự kiện kèm `sequence`, `at_s`, `driver_id`, `offer_id`.
  - `requests.csv`: tổng hợp 1 dòng/request với `t0`, `t1`, `t2`, `terminal_at_s`, `outcome`, `T1_s`, `T2_s`, `T_s`.
  - `decisions.csv`: chi tiết từng ứng viên ở mỗi lượt xét, ngưỡng `ETA`, thứ hạng và lý do chọn/loại.
  - `summary.csv`: các KPI theo chính sách (`matched_ratio`, `pickup_ratio`, `mean_wait_s`, `common_mean_wait_s`, `p90_wait_s`).

## Cấu trúc dự án

| Đường dẫn | Vai trò |
|---|---|
| `app.py` | Giao diện web Streamlit 5 trang |
| `dispatch/` | Lõi mô hình, kịch bản, bộ chọn xe, engine sự kiện, KPI, xuất CSV và CLI |
| `tests/` | Kiểm thử nghiệp vụ, xuất CSV/CLI, BPMN XML và giao diện `AppTest` |
| `assets/dispatch.bpmn` | Sơ đồ quy trình BPMN 2.0 + DI |
| `assets/vendor/` | Thư viện viewer `bpmn-js` chạy ngoại tuyến và `manifest.json` |
| `tools/build_bpmn.py` | Script sinh `assets/dispatch.bpmn` (chạy lại khi chỉnh sửa quy trình) |
| `tools/fetch_viewer.py` | Tải `bpmn-viewer` đúng phiên bản trong bước setup |
| `setup.cmd`, `start.cmd`, `scripts/setup.ps1` | Script cài đặt môi trường và khởi chạy ứng dụng |
