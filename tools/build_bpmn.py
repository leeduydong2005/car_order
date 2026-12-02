"""Generate BPMN 2.0 with explicit DI; no external drawing dependency."""
from pathlib import Path
from xml.etree import ElementTree as ET

NS = {"bpmn": "http://www.omg.org/spec/BPMN/20100524/MODEL",
      "bpmndi": "http://www.omg.org/spec/BPMN/20100524/DI",
      "dc": "http://www.omg.org/spec/DD/20100524/DC",
      "di": "http://www.omg.org/spec/DD/20100524/DI"}
for prefix, uri in NS.items():
    ET.register_namespace(prefix, uri)


def element(parent, kind, attrs=None, text=None):
    prefix, local = kind.split(":")
    node = ET.SubElement(parent, f"{{{NS[prefix]}}}{local}", attrs or {})
    node.text = text
    return node


def build(destination):
    root = ET.Element(f"{{{NS['bpmn']}}}definitions", {"id": "Definitions_Dispatch", "targetNamespace": "https://nhom06.local/dispatch"})
    element(root, "bpmn:message", {"id": "CustomerCancel", "name": "Khách hủy"})
    collaboration = element(root, "bpmn:collaboration", {"id": "Collaboration"})
    element(collaboration, "bpmn:participant", {"id": "Platform", "name": "NỀN TẢNG ĐIỀU PHỐI · Dữ liệu giả định", "processRef": "Dispatch"})
    process = element(root, "bpmn:process", {"id": "Dispatch", "name": "Gán yêu cầu đặt xe", "isExecutable": "false"})
    diagram = element(root, "bpmndi:BPMNDiagram", {"id": "Diagram_Dispatch"})
    plane = element(diagram, "bpmndi:BPMNPlane", {"id": "Plane_Dispatch", "bpmnElement": "Collaboration"})
    shapes = {}

    def shape(id_, x, y, w, h, expanded=False, horizontal=False):
        attrs = {"id": f"Shape_{id_}", "bpmnElement": id_}
        if expanded:
            attrs["isExpanded"] = "true"
        if horizontal:
            attrs["isHorizontal"] = "true"
        node = element(plane, "bpmndi:BPMNShape", attrs)
        element(node, "dc:Bounds", {"x": str(x), "y": str(y), "width": str(w), "height": str(h)})
        shapes[id_] = (x, y, w, h)
        return node

    def node(parent, kind, id_, name, bounds, **attrs):
        semantic = element(parent, f"bpmn:{kind}", {"id": id_, "name": name, **attrs})
        visual = shape(id_, *bounds, expanded=kind == "subProcess")
        if kind in ("startEvent", "endEvent", "boundaryEvent", "exclusiveGateway"):
            x, y, w, h = bounds
            label = element(visual, "bpmndi:BPMNLabel")
            element(label, "dc:Bounds", {"x": str(x - 30), "y": str(y + h + 8), "width": str(w + 60), "height": "40"})
        return semantic

    def edge(parent, id_, source, target, points, name="", label_bounds=None):
        element(parent, "bpmn:sequenceFlow", {"id": id_, "sourceRef": source, "targetRef": target, "name": name})
        visual = element(plane, "bpmndi:BPMNEdge", {"id": f"Edge_{id_}", "bpmnElement": id_})
        for x, y in points:
            element(visual, "di:waypoint", {"x": str(x), "y": str(y)})
        if name and label_bounds:
            label = element(visual, "bpmndi:BPMNLabel")
            element(label, "dc:Bounds", dict(zip(("x", "y", "width", "height"), map(str, label_bounds))))

    shape("Platform", 20, 30, 2290, 1100, horizontal=True)
    node(process, "startEvent", "Start", "Đặt xe", (80, 205, 36, 36))
    node(process, "task", "Init", "Tạo request\nKiểm tra hủy t=0", (150, 180, 150, 85))
    node(process, "exclusiveGateway", "InitialCancel", "Đã hủy?", (340, 198, 50, 50))
    find = node(process, "subProcess", "Find", "TÌM TÀI XẾ · tối đa 60 giây, chỉ một offer mở", (440, 140, 1330, 600))
    node(find, "startEvent", "FindStart", "Bắt đầu tìm", (480, 300, 36, 36))
    node(find, "task", "Filter", "Kiểm tra hạn; lọc xe\nonline / rảnh / đúng loại\ncó đường / dữ liệu hợp lệ\nchưa được mời", (550, 270, 190, 100))
    node(find, "exclusiveGateway", "HasCandidates", "Còn xe?", (790, 295, 50, 50))
    node(find, "task", "Choose", "A: min (km, mã)\nB: ETA ≤ min ETA + Δ\nmin (tải, ETA, mã)", (880, 270, 180, 100))
    node(find, "task", "Send", "Tạo offer_id\nGửi một lời mời\nHạn offer = gửi + 20 s", (1100, 270, 165, 100))
    node(find, "receiveTask", "WaitReply", "Chờ phản hồi\ntheo offer_id", (1310, 270, 150, 100))
    timeout = node(find, "boundaryEvent", "OfferTimer", "20 giây", (1367, 352, 36, 36), attachedToRef="WaitReply", cancelActivity="true")
    timer = element(timeout, "bpmn:timerEventDefinition", {"id": "TimerDef_Offer"})
    element(timer, "bpmn:timeDuration", text="PT20S")
    node(find, "exclusiveGateway", "ReplyKind", "Nhận hợp lệ?", (1500, 295, 50, 50))
    node(find, "endEvent", "Matched", "Ghi t1 · Đã ghép", (1640, 302, 36, 36))
    node(find, "endEvent", "NoCandidatesInner", "Kết quả: hết xe", (797, 580, 36, 36))
    node(find, "task", "CloseOffer", "Đóng offer, loại xe\nPhản hồi cũ bỏ qua", (1110, 480, 185, 80))
    edge(find, "f1", "FindStart", "Filter", [(516, 318), (550, 318)])
    edge(find, "f2", "Filter", "HasCandidates", [(740, 320), (790, 320)])
    edge(find, "f3", "HasCandidates", "Choose", [(840, 320), (880, 320)], "Có", (846, 296, 32, 20))
    edge(find, "f4", "HasCandidates", "NoCandidatesInner", [(815, 345), (815, 580)], "Không", (825, 410, 55, 20))
    edge(find, "f5", "Choose", "Send", [(1060, 320), (1100, 320)])
    edge(find, "f6", "Send", "WaitReply", [(1265, 320), (1310, 320)])
    edge(find, "f7", "WaitReply", "ReplyKind", [(1460, 320), (1500, 320)])
    edge(find, "f8", "ReplyKind", "Matched", [(1550, 320), (1640, 320)], "Nhận", (1568, 292, 55, 20))
    edge(find, "f9", "ReplyKind", "CloseOffer", [(1525, 345), (1525, 520), (1295, 520)], "Từ chối", (1534, 450, 65, 20))
    edge(find, "f10", "OfferTimer", "CloseOffer", [(1385, 388), (1385, 520), (1295, 520)], "Hết hạn offer", (1395, 424, 95, 20))
    edge(find, "f11", "CloseOffer", "Filter", [(1110, 520), (645, 520), (645, 370)], "Xét lại ngay, tính lại min ETA", (790, 494, 220, 20))
    deadline = node(process, "boundaryEvent", "SearchTimer", "Hạn tìm 60 s", (1470, 722, 36, 36), attachedToRef="Find", cancelActivity="true")
    timer = element(deadline, "bpmn:timerEventDefinition", {"id": "TimerDef_Search"})
    element(timer, "bpmn:timeDuration", text="PT60S")
    cancellation = node(process, "boundaryEvent", "CancelFinding", "Khách hủy khi tìm", (1080, 722, 36, 36), attachedToRef="Find", cancelActivity="true")
    element(cancellation, "bpmn:messageEventDefinition", {"id": "CancelFindingDef", "messageRef": "CustomerCancel"})
    node(process, "exclusiveGateway", "FindOutcome", "Kết quả tìm?", (1810, 280, 50, 50))
    node(process, "task", "WaitPickup", "Ngừng hạn tìm\nChờ đi đón thực tế\nĐón: t1 + travel", (1920, 260, 160, 90))
    cancel_pickup = node(process, "boundaryEvent", "CancelPickup", "Hủy trước/đúng giờ đón", (1982, 332, 36, 36), attachedToRef="WaitPickup", cancelActivity="true")
    element(cancel_pickup, "bpmn:messageEventDefinition", {"id": "CancelPickupDef", "messageRef": "CustomerCancel"})
    node(process, "endEvent", "PickedUp", "Đón thành công\nGhi t2", (2180, 287, 36, 36))
    node(process, "endEvent", "CancelledAfter", "Hủy sau ghép", (2180, 540, 36, 36))
    node(process, "endEvent", "NoCandidates", "Hết ứng viên", (1817, 600, 36, 36))
    node(process, "endEvent", "CancelledBefore", "Hủy trước ghép", (1080, 875, 36, 36))
    node(process, "endEvent", "SearchExpired", "Hết hạn tìm", (1470, 875, 36, 36))
    edge(process, "p1", "Start", "Init", [(116, 223), (150, 223)])
    edge(process, "p2", "Init", "InitialCancel", [(300, 223), (340, 223)])
    edge(process, "p3", "InitialCancel", "Find", [(390, 223), (440, 223)], "Chưa", (397, 195, 40, 20))
    edge(process, "p4", "InitialCancel", "CancelledBefore", [(365, 248), (365, 893), (1080, 893)], "Có hủy t=0", (270, 650, 90, 20))
    edge(process, "p5", "Find", "FindOutcome", [(1770, 305), (1810, 305)])
    edge(process, "p6", "FindOutcome", "WaitPickup", [(1860, 305), (1920, 305)], "Đã ghép", (1858, 275, 65, 20))
    edge(process, "p7", "FindOutcome", "NoCandidates", [(1835, 330), (1835, 600)], "Hết xe", (1845, 440, 60, 20))
    edge(process, "p8", "WaitPickup", "PickedUp", [(2080, 305), (2180, 305)])
    edge(process, "p9", "CancelPickup", "CancelledAfter", [(2000, 368), (2000, 558), (2180, 558)])
    edge(process, "p10", "CancelFinding", "CancelledBefore", [(1098, 758), (1098, 875)])
    edge(process, "p11", "SearchTimer", "SearchExpired", [(1488, 758), (1488, 875)])
    annotation = element(process, "bpmn:textAnnotation", {"id": "PriorityNote"})
    element(annotation, "bpmn:text", text="Cùng giây: khách hủy → hạn tìm → hạn offer → phản hồi. Hủy thắng khi trùng giờ đón.\nSau ghép không áp hạn tìm. Chi phí chọn/gửi = 0. Mỗi request chỉ có một kết thúc.\nCa 3: C hết hạn rồi mời B. Ca 7: ghép khác đón. Ca 8: ba offer, hết hạn tìm @60.")
    shape("PriorityNote", 460, 970, 1740, 100)
    tree = ET.ElementTree(root)
    ET.indent(tree, space="  ")
    Path(destination).parent.mkdir(parents=True, exist_ok=True)
    tree.write(destination, encoding="utf-8", xml_declaration=True)


if __name__ == "__main__":
    build(Path(__file__).resolve().parents[1] / "assets" / "dispatch.bpmn")
