"""Local Vietnamese UI. All simulation and metrics live in dispatch/."""
from pathlib import Path

import altair as alt
import streamlit as st

from dispatch import base_cases, Policy, simulate, run_suite
from dispatch.models import OUTCOME_LABELS, EVENT_LABELS, Outcome
from dispatch.metrics import summarize, paired_differences
from dispatch.export import export_bytes, export_zip

ROOT = Path(__file__).resolve().parent
CASES = base_cases()
BY_ID = {c.case_id: c for c in CASES}

st.set_page_config(page_title="Điều phối đặt xe · Nhóm 06", page_icon="🚕", layout="wide")
st.markdown("""<style>
.block-container {max-width: 1400px; padding-top: 4rem;}
[data-testid="stMetric"] {background: white; border: 1px solid #dce5ed;
 border-radius: 12px; padding: 16px;}
.eyebrow {color:#087f8c; letter-spacing:.12em; font-size: .8rem; font-weight:700;}
[data-testid="stMetricValue"] {font-size: 1.5rem;}
.intro {color:#526580; max-width:850px; margin-bottom:1.4rem;}
</style>""", unsafe_allow_html=True)


def reset():
    st.session_state.clear()


def case_label(case_id):
    return f"Ca {case_id} · {BY_ID[case_id].title}"


def number(value):
    return "chưa xác định" if value is None else f"{value:g}"


def observed_candidates(case):
    return [{"Xe": c.driver_id, "Km đường bộ": c.km, "ETA (s)": c.eta_s,
             "Cuốc / 30 phút": c.load, "Online": c.online, "Rảnh": c.idle,
             "Loại xe": c.vehicle_type, "Có đường đến đón": c.reachable}
            for c in case.candidates]


def decision_table(rows):
    return [{"Xe": d["driver_id"], "Km đường bộ": d["km"], "ETA (s)": d["eta_s"],
             "Cuốc / 30 phút": d["load"], "Đủ điều kiện": d["eligible"],
             "ETA nhỏ nhất (s)": d["eta_min_s"], "Ngưỡng ETA (s)": d["threshold_s"],
             "Trong ngưỡng": d["within_threshold"], "Được chọn": d["selected"],
             "Lý do": d["reason"]} for d in rows]


def download_set(results, prefix):
    st.caption("Dữ liệu giả định · Thời gian mô phỏng (giây) · CSV UTF-8 BOM dành cho Excel")
    for col, (name, data) in zip(st.columns(4), export_bytes(results).items()):
        col.download_button(f"Tải {name}", data, name, "text/csv", key=f"{prefix}_{name}")
    st.download_button("Tải toàn bộ minh chứng (.zip)", export_zip(results),
                       "minh_chung_dieu_phoi.zip", "application/zip", key=f"{prefix}_zip")


def future_details(case, result):
    with st.expander("Điều xảy ra sau đó · Đối chiếu khi yêu cầu đã kết thúc", expanded=case.case_id in ("6", "7")):
        st.caption("Dữ liệu dưới đây thuộc bộ thực thi sự kiện; bộ chọn xe không nhận các trường này.")
        st.dataframe([{"Xe": c.driver_id, "ETA khi chọn (s)": c.eta_s,
                       "Trễ trả lời (s)": case.behaviors[c.driver_id].reply_s,
                       "Phản hồi tiềm năng": "Nhận" if case.behaviors[c.driver_id].accepts else "Từ chối",
                       "Đi thực tế nếu nhận (s)": case.behaviors[c.driver_id].travel_s}
                      for c in case.candidates], hide_index=True, width="stretch")
        st.write(f"Khách hủy theo kịch bản: {case.cancel_at_s if case.cancel_at_s is not None else 'không có'}"
                 + (" giây nếu chưa kết thúc." if case.cancel_at_s is not None else "."))
        if case.case_id == "6":
            st.info("C có ETA = 330 giây nhưng đi thực tế = 600 giây. ETA là dự báo, không bảo đảm thời gian đón thực tế.")
        if case.case_id == "7":
            st.info("A có tài xế nhận ở giây 10 nhưng khách hủy ở giây 400 trước lúc đón dự kiến 490. Vì vậy có ghép nhưng không có đón. B0/B60 đón trước khi khách hủy.")


def move_step(key, delta, maximum):
    st.session_state[key] = max(0, min(maximum, st.session_state[key] + delta))


def render_trace(result, case, prefix):
    key = f"{prefix}_step"
    maximum = len(result.events) - 1
    st.session_state.setdefault(key, 0)
    st.session_state[key] = min(st.session_state[key], maximum)
    controls = st.columns([1, 1, 1, 5])
    controls[0].button("← Lùi", key=f"{prefix}_prev", on_click=move_step,
                       args=(key, -1, maximum), disabled=st.session_state[key] == 0)
    controls[1].button("Tiến →", key=f"{prefix}_next", on_click=move_step,
                       args=(key, 1, maximum), disabled=st.session_state[key] == maximum)
    controls[2].button("Đến cuối", key=f"{prefix}_last", on_click=move_step,
                       args=(key, maximum, maximum), disabled=st.session_state[key] == maximum)
    step = st.slider("Bước trong nhật ký", 0, maximum, key=key)
    visible = result.events[:step + 1]
    event = visible[-1]
    is_final = event["event"] == "terminal"
    accepted = next((e for e in visible if e["event"] == "offer_accepted"), None)
    status = OUTCOME_LABELS[result.outcome] if is_final else "Đang chờ đón" if accepted else "Đang tìm xe"
    cols = st.columns(4)
    cols[0].metric("Thời gian mô phỏng (giây)", event["at_s"])
    cols[1].metric("Trạng thái tại bước này", status)
    cols[2].metric("Tài xế đã nhận", accepted["driver_id"] if accepted else "Chưa có")
    cols[3].metric("Thời gian từ đặt đến đón", f"{result.T} s" if is_final and result.t2 is not None else "Chưa có mốc đón")
    st.markdown("#### Dữ liệu khi chọn")
    st.caption("Dữ liệu giả định · Km đường bộ đến đúng điểm đón · ETA tính từ lúc nhận · Tải là snapshot đầu ca")
    decisions = [d for d in result.decisions if d["sequence"] <= event["sequence"]]
    if decisions:
        latest_round = max(d["round_no"] for d in decisions)
        rows = [d for d in decisions if d["round_no"] == latest_round]
        st.caption(f"Lượt xét {latest_round} · t={rows[0]['at_s']} s · Chính sách {result.policy}")
        st.dataframe(decision_table(rows), hide_index=True, width="stretch")
        winner = next((d for d in rows if d["selected"]), None)
        if winner:
            st.success(f"Xe {winner['driver_id']} · {winner['reason']}")
    elif case.candidates:
        st.dataframe(observed_candidates(case), hide_index=True, width="stretch")
        st.caption("Chưa xử lý bước chọn xe.")
    else:
        st.info("Tập ứng viên rỗng.")
    st.markdown("#### Nhật ký đến bước đang xem")
    st.dataframe([{"Thứ tự": e["sequence"], "Giây": e["at_s"], "Sự kiện": EVENT_LABELS[e["event"]],
                   "Xe": e["driver_id"], "Mã lời mời": e["offer_id"],
                   "Hết hạn offer (s)": e.get("expires_at_s")}
                  for e in visible], hide_index=True, width="stretch")
    st.caption("Nếu cùng giây: hủy → hạn tìm → hạn lời mời → phản hồi. Hủy cũng thắng khi trùng giờ đón.")
    if is_final:
        st.write(f"**Kết thúc:** {OUTCOME_LABELS[result.outcome]} tại {result.terminal_at_s} s · "
                 f"{result.offer_count} lời mời · T1={number(result.T1)} s · T2={number(result.T2)} s · T={number(result.T)} s")
        future_details(case, result)


def single_page():
    st.header("Theo dõi một yêu cầu")
    st.write("Chọn cùng một đầu vào, dự đoán tài xế được mời rồi lần theo từng sự kiện.")
    cols = st.columns([3, 2, 2, 2])
    case_id = cols[0].selectbox("Chọn ca", list(BY_ID), format_func=case_label, key="single_case")
    policy_name = cols[1].selectbox("Chính sách", ["A", "B0", "B60"], key="single_policy")
    cols[2].text_input("Hạn tìm xe (s)", "60", disabled=True, key="single_deadline")
    cols[3].text_input("Hạn lời mời (s)", "20", disabled=True, key="single_offer")
    st.caption("A: tối thiểu (km, mã xe). B: lọc theo ETA nhỏ nhất + Δ, rồi tối thiểu (tải, ETA, mã xe).")
    if st.button("Chạy yêu cầu", type="primary"):
        policy = Policy("A") if policy_name == "A" else Policy("B", int(policy_name[1:]))
        st.session_state.single_result = simulate(BY_ID[case_id], policy)
        st.session_state.single_trace_step = 0
    result = st.session_state.get("single_result")
    if result:
        st.caption(f"Đang xem kết quả: {case_label(result.case_id)} · {result.policy}. Bấm Chạy để áp dụng lựa chọn mới.")
        render_trace(result, BY_ID[result.case_id], "single_trace")
        with st.expander("Tải dữ liệu đầy đủ của lần chạy này"):
            st.caption("Bản xuất chứa toàn bộ kết quả, kể cả các bước chưa tua tới.")
            download_set([result], "single")
    else:
        st.dataframe(observed_candidates(BY_ID[case_id]), hide_index=True, width="stretch")
        st.info("Bấm Chạy yêu cầu để bắt đầu ở giây 0.")


def summary_table(results):
    rows = summarize(results)
    metrics = {(r["policy"], r["metric"]): r for r in rows}
    display = []
    for p in dict.fromkeys(r.policy for r in results):
        matched, picked = metrics[p, "matched_ratio"], metrics[p, "pickup_ratio"]
        avg, common, p90 = (metrics[p, name] for name in ("mean_wait_s", "common_mean_wait_s", "p90_wait_s"))
        display.append({"Chính sách": p, "Có nhận / toàn bộ": f"{matched['numerator']}/{matched['denominator']}",
                        "Được đón / toàn bộ": f"{picked['numerator']}/{picked['denominator']}",
                        "Chờ TB lượt đón (s)": avg["value"], "n lượt đón": avg["n"],
                        "Chờ TB giao ca (s)": common["value"], "n giao": common["n"], "P90 (s)": p90["value"]})
    st.dataframe(display, hide_index=True, width="stretch")
    st.caption("Tỷ lệ dùng toàn bộ yêu cầu. Trung bình lượt đón dùng tập thành công riêng; trung bình giao ca dùng các ca thành công ở mọi chính sách trong bảng. P90 là phần tử thứ ceil(0,9n) của dãy tăng.")


def comparison_page():
    st.header("Cùng đầu vào, ba cách điều phối")
    st.write("Mỗi ca đặt lại trạng thái. Hành vi tiềm năng của từng xe giữ nguyên giữa các chính sách.")
    if st.button("Chạy tám ca · 24 kết quả", type="primary"):
        st.session_state.suite = run_suite()
    results = st.session_state.get("suite")
    if not results:
        st.info("Chạy bộ chuẩn để sinh kết quả và KPI từ engine.")
        return
    cols = st.columns(3)
    cols[0].metric("Yêu cầu mô phỏng", len(results))
    cols[1].metric("Ca độc lập", len({r.case_id for r in results}))
    cols[2].metric("Chính sách", len({r.policy for r in results}))
    st.markdown("#### KPI tính từ kết quả chạy")
    st.caption("Dữ liệu giả định · Thời gian mô phỏng (giây)")
    summary_table(results)
    st.markdown("#### Kết quả theo ca · chọn một dòng để xem chi tiết")
    display = [{"Ca": r.case_id, "Chính sách": r.policy, "Kết quả": OUTCOME_LABELS[r.outcome],
                "Tài xế nhận": r.driver_id, "Giờ nhận (s)": r.t1, "Giờ đón (s)": r.t2,
                "Kết thúc (s)": r.terminal_at_s, "Lời mời": r.offer_count,
                "T1 (s)": r.T1, "T2 (s)": r.T2, "T (s)": r.T} for r in results]
    selection = st.dataframe(display, hide_index=True, width="stretch", key="suite_rows",
                             on_select="rerun", selection_mode="single-row")
    st.markdown("#### Chênh lệch thời gian chờ trên giao các ca được đón")
    controls = st.columns(2)
    left = controls[0].selectbox("Chính sách gốc", ["A", "B0", "B60"], key="pair_left")
    right = controls[1].selectbox("Chính sách đối chiếu", ["B60", "B0", "A"], key="pair_right")
    diffs = paired_differences(results, left, right)
    if diffs:
        values = [{"Ca": f"Ca {d['case_id']}", "Chênh lệch (s)": d["difference_s"],
                   "Diễn giải": "Chờ lâu hơn" if d["difference_s"] > 0 else "Chờ ít hơn" if d["difference_s"] < 0 else "Bằng nhau"} for d in diffs]
        data = alt.Data(values=values)
        bars = alt.Chart(data).mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4).encode(
            x=alt.X("Ca:N", sort=None, title="Ca được đón ở cả hai chính sách"),
            y=alt.Y("Chênh lệch (s):Q", title=f"T({right}) − T({left}) · giây", scale=alt.Scale(zero=True)),
            color=alt.Color("Diễn giải:N", scale=alt.Scale(domain=["Chờ ít hơn", "Chờ lâu hơn", "Bằng nhau"], range=["#087f8c", "#ce7040", "#526580"])),
            tooltip=["Ca:N", "Chênh lệch (s):Q", "Diễn giải:N"])
        zero = alt.Chart(alt.Data(values=[{"zero": 0}])).mark_rule(color="#172b4d").encode(y="zero:Q")
        st.altair_chart((bars + zero).properties(height=290), width="stretch")
        st.caption(f"Âm: {right} đón sớm hơn {left}. Dương: chờ lâu hơn. n={len(diffs)} ca chung; ca không được đón ở một trong hai phía không có chênh lệch.")
    else:
        st.info("Chưa xác định: không có ca đón thành công chung.")
    selected_rows = selection.selection.rows
    if selected_rows:
        selected = results[selected_rows[0]]
    else:
        fallback = st.selectbox("Mở chi tiết một kết quả", range(len(results)),
                                format_func=lambda i: f"{case_label(results[i].case_id)} · {results[i].policy}")
        selected = results[fallback]
    st.markdown(f"#### {case_label(selected.case_id)} · {selected.policy}")
    st.info(BY_ID[selected.case_id].description)
    future_details(BY_ID[selected.case_id], selected)
    with st.expander("Mở nhật ký của kết quả đã chọn"):
        render_trace(selected, BY_ID[selected.case_id], f"compare_{selected.case_id}_{selected.policy}")


def custom_page():
    st.header("Một giây có thể đổi tài xế được chọn")
    st.write("B(Δ) giới hạn ETA trước, rồi mới ưu tiên tài xế có ít cuốc hơn. Thử mốc 29 và 30 để quan sát điểm đổi.")
    st.session_state.setdefault("custom_delta", 60)
    for col, delta in zip(st.columns(4), (0, 29, 30, 60)):
        col.button(f"Δ = {delta} s", key=f"preset_{delta}", on_click=lambda d=delta: st.session_state.update(custom_delta=d))
    cols = st.columns([2, 3, 2])
    delta = cols[0].number_input("Δ (s) · nguyên không âm", min_value=0, step=1, key="custom_delta")
    case_id = cols[1].selectbox("Ca tùy chỉnh", list(BY_ID), format_func=case_label)
    cols[2].text_input("Hạn tìm độc lập (s)", "60", disabled=True)
    if st.button("Chạy ngưỡng tùy chỉnh", type="primary"):
        st.session_state.custom_result = simulate(BY_ID[case_id], Policy("B", int(delta)))
        st.session_state.custom_trace_step = 0
    st.caption("Kết quả tùy chỉnh có run_id riêng. Bộ so sánh chuẩn luôn chạy A/B0/B60 trên dữ liệu gốc.")
    result = st.session_state.get("custom_result")
    if result:
        st.caption(f"Đang xem {case_label(result.case_id)} · Δ={result.delta_s} s · hạn tìm={result.search_limit_s} s")
        render_trace(result, BY_ID[result.case_id], "custom_trace")
        with st.expander("Tải kết quả tùy chỉnh"):
            download_set([result], "custom")


def exports_page():
    st.header("Minh chứng để tái lập số liệu")
    st.write("Bốn bảng dùng chung run_id và các khóa request/offer để lần từ KPI về từng lời mời.")
    if st.button("Tạo bộ chuẩn để xuất", type="primary"):
        st.session_state.suite = run_suite()
    results = st.session_state.get("suite")
    if results:
        st.success(f"Bộ chuẩn hiện tại: {len(results)} request · run_id={results[0].run_id}")
        download_set(results, "suite_export")
    else:
        st.info("Chạy tám ca ở trang So sánh hoặc bấm Tạo bộ chuẩn để xuất.")
    st.dataframe([
        {"Tệp": "events.csv", "Nội dung": "Thời điểm, thứ tự xử lý, request, tài xế và offer của từng sự kiện"},
        {"Tệp": "requests.csv", "Nội dung": "Một dòng/request: t0/t1/t2, kết thúc, T1/T2/T, số lời mời"},
        {"Tệp": "decisions.csv", "Nội dung": "Một dòng/ứng viên/lượt: đặc trưng, ngưỡng, thứ hạng và lý do"},
        {"Tệp": "summary.csv", "Nội dung": "KPI, đơn vị, tử/mẫu hoặc n; danh sách ca dùng cho trung bình giao"},
    ], hide_index=True, width="stretch")
    st.caption("Ô trống là dữ liệu không có. Số 0 là sự kiện xảy ra tại giây 0. Khi n=0, KPI thời gian chưa xác định.")
    st.code("python -m dispatch --suite base --out exports", language="shell")


def process_page():
    st.header("Quy trình từ đặt xe đến kết thúc")
    st.write("Một pool nền tảng · Các cổng XOR xét kết quả của task chờ · Vòng mời lại chỉ chạy khi chưa ghép.")
    path = ROOT / "assets" / "dispatch.bpmn"
    if not path.exists():
        st.error("Thiếu tệp BPMN trong bộ bàn giao.")
        return
    raw_xml = path.read_bytes()
    xml = raw_xml.decode("utf-8")
    st.download_button("Tải BPMN 2.0 có DI", raw_xml, "dispatch.bpmn", "application/xml")
    viewer = ROOT / "assets" / "vendor" / "bpmn-viewer.production.min.js"
    if viewer.exists():
        import json
        script = viewer.read_text(encoding="utf-8")
        encoded_xml = json.dumps(xml, ensure_ascii=True).replace("</", "<\\/")
        html = ("<html><head><meta charset='utf-8'></head><body style='margin:0;background:white'>"
                "<div id='status' style='font:13px sans-serif;padding:8px'>Đang mở BPMN…</div>"
                "<div id='canvas' style='width:100%;height:560px;border:1px solid #dde4ec'></div>"
                "<button onclick=\"viewer.get('canvas').zoom('fit-viewport')\">Vừa khung</button> "
                "<button onclick=\"viewer.get('canvas').zoom(viewer.get('canvas').zoom()*1.25)\">+</button> "
                "<button onclick=\"viewer.get('canvas').zoom(viewer.get('canvas').zoom()/1.25)\">−</button>"
                f"<script>{script}</script><script>const viewer=new BpmnJS({{container:'#canvas'}});"
                f"viewer.importXML({encoded_xml}).then(function(result){{viewer.get('canvas').zoom('fit-viewport');"
                "document.getElementById('status').textContent='BPMN đã mở · '+result.warnings.length+' cảnh báo';"
                "document.body.dataset.loaded='true';}).catch(function(e){document.getElementById('status').textContent=e.message;"
                "document.body.dataset.loaded='false';});</script></body></html>")
        st.iframe(html, height=630, alt="Sơ đồ BPMN quy trình điều phối đặt xe")
        st.caption("Viewer bpmn-js được lưu cùng ứng dụng và chạy ngoại tuyến. Có thể tải XML để mở trong modeler khác.")
    else:
        st.warning("Chưa có thư viện viewer cục bộ. Chạy bước chuẩn bị môi trường để tải đủ tài nguyên.")
    st.info("Đối chiếu: ca 3 đi vòng mời lại; ca 7 nhận rồi hủy trước đón; ca 8 lặp ba offer và kết thúc ở hạn tìm 60 giây.")
    st.caption("Tại t=0 xử lý hủy trước khi chọn. Khi đang tìm: hủy → hạn tìm → hạn offer → phản hồi. Sau ghép, hạn tìm không còn hiệu lực; hủy thắng nếu trùng giờ đón.")


with st.sidebar:
    st.markdown("### NHÓM 06")
    st.caption("KHOA HỌC DỊCH VỤ")
    page = st.radio("Không gian demo", ["Một yêu cầu", "So sánh", "Thử ngưỡng", "Xuất minh chứng", "Sơ đồ quy trình"])
    st.divider()
    st.markdown("**Dữ liệu giả định**")
    st.caption("Chạy tại máy · Không API bản đồ · Không đăng nhập")
    st.button("Khôi phục dữ liệu gốc", on_click=reset, width="stretch")
    st.caption("Khôi phục cấu hình và xóa kết quả đang xem. Có thể chạy lại bộ chuẩn bất kỳ lúc nào.")

st.markdown('<div class="eyebrow">MÔ PHỎNG · QUAN SÁT · TÁI LẬP</div>', unsafe_allow_html=True)
st.title("Điều phối yêu cầu đặt xe")
st.markdown('<div class="intro">Từ một lời mời đến một chuyến đón: quan sát cách khoảng cách, ETA và tải tài xế ảnh hưởng đến quyết định.</div>', unsafe_allow_html=True)

{"Một yêu cầu": single_page, "So sánh": comparison_page, "Thử ngưỡng": custom_page,
 "Xuất minh chứng": exports_page, "Sơ đồ quy trình": process_page}[page]()
