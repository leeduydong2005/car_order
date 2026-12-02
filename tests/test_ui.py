import importlib.util
import unittest
from pathlib import Path


@unittest.skipUnless(importlib.util.find_spec("streamlit"), "Cần môi trường UI: chạy setup.cmd")
class UITests(unittest.TestCase):
    def setUp(self):
        from streamlit.testing.v1 import AppTest
        self.app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"), default_timeout=30).run()
        self.assertFalse(self.app.exception)

    def button(self, label):
        return next(b for b in self.app.button if b.label == label)

    def navigate(self, label):
        self.app.sidebar.radio[0].set_value(label).run()
        self.assertFalse(self.app.exception)

    def test_trace_does_not_reveal_future_and_can_step_back(self):
        a = self.app
        a.selectbox(key="single_case").set_value("3")
        a.selectbox(key="single_policy").set_value("B60")
        self.button("Chạy yêu cầu").click().run()
        self.assertFalse(a.exception)
        self.assertEqual(a.metric[0].value, "0")
        self.assertEqual(a.metric[2].value, "Chưa có")
        self.assertFalse(any("Điều xảy ra sau đó" in e.label for e in a.expander))
        self.button("Tiến →").click().run()
        self.assertEqual(a.slider[0].value, 1)
        self.button("Đến cuối").click().run()
        self.assertFalse(a.exception)
        self.assertEqual(a.metric[3].value, "330 s")
        self.assertTrue(any("Điều xảy ra sau đó" in e.label for e in a.expander))
        self.button("← Lùi").click().run()
        self.assertFalse(a.exception)
        self.assertFalse(any("Điều xảy ra sau đó" in e.label for e in a.expander))

    def test_compare_suite_and_case6_case7_details(self):
        self.navigate("So sánh")
        self.button("Chạy tám ca · 24 kết quả").click().run()
        a = self.app
        self.assertFalse(a.exception)
        self.assertEqual(a.metric[0].value, "24")
        self.assertEqual(len(a.session_state.suite), 24)
        detail = next(s for s in a.selectbox if s.label == "Mở chi tiết một kết quả")
        detail.set_value(17).run()  # case 6, B60
        self.assertFalse(a.exception)
        self.assertTrue(any("600" in i.value and "330" in i.value for i in a.info))
        detail = next(s for s in a.selectbox if s.label == "Mở chi tiết một kết quả")
        detail.set_value(18).run()  # case 7, A
        self.assertTrue(any("có ghép nhưng không có đón" in i.value for i in a.info))

    def test_custom_delta_independent_from_standard_suite(self):
        self.navigate("So sánh")
        self.button("Chạy tám ca · 24 kết quả").click().run()
        original_id = self.app.session_state.suite[0].run_id
        self.navigate("Thử ngưỡng")
        for delta, expected_driver in ((29, "B"), (30, "C")):
            self.button(f"Δ = {delta} s").click().run()
            self.button("Chạy ngưỡng tùy chỉnh").click().run()
            self.assertFalse(self.app.exception)
            self.assertEqual(self.app.session_state.custom_result.driver_id, expected_driver)
            self.assertEqual(self.app.session_state.custom_result.search_limit_s, 60)
            self.assertEqual(self.app.session_state.suite[0].run_id, original_id)
        self.button("Khôi phục dữ liệu gốc").click().run()
        self.assertFalse(self.app.exception)
        self.assertNotIn("suite", self.app.session_state)
        self.assertNotIn("custom_result", self.app.session_state)

    def test_export_and_process_pages_render(self):
        self.navigate("Xuất dữ liệu")
        self.button("Tạo dữ liệu bộ chuẩn để xuất").click().run()
        self.assertFalse(self.app.exception)
        self.assertEqual(len(self.app.session_state.suite), 24)
        self.navigate("Sơ đồ quy trình")
        self.assertFalse(self.app.exception)
        self.assertFalse(self.app.error)
        self.assertFalse(self.app.warning)


if __name__ == "__main__":
    unittest.main()
