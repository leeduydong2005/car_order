import unittest
from pathlib import Path
from xml.etree import ElementTree as ET


class BPMNTests(unittest.TestCase):
    def test_semantics_and_di_references(self):
        root = ET.parse(Path(__file__).resolve().parents[1] / "assets" / "dispatch.bpmn").getroot()
        ns = {"b": "http://www.omg.org/spec/BPMN/20100524/MODEL",
              "v": "http://www.omg.org/spec/BPMN/20100524/DI",
              "dc": "http://www.omg.org/spec/DD/20100524/DC", "di": "http://www.omg.org/spec/DD/20100524/DI"}
        nodes = {e.attrib["id"]: e for e in root.iter() if "id" in e.attrib}
        self.assertEqual(len(nodes), sum("id" in e.attrib for e in root.iter()))
        self.assertEqual(len(root.findall(".//b:participant", ns)), 1)
        shapes = root.findall(".//v:BPMNShape", ns)
        edges = root.findall(".//v:BPMNEdge", ns)
        self.assertGreater(len(shapes), 20)
        flows = root.findall(".//b:sequenceFlow", ns)
        self.assertEqual(len(flows), len(edges))
        visual_refs = {e.attrib["bpmnElement"] for e in shapes + edges}
        for e in shapes + edges:
            self.assertIn(e.attrib["bpmnElement"], nodes)
        for shape in shapes:
            self.assertIsNotNone(shape.find("dc:Bounds", ns))
        for edge in edges:
            self.assertGreaterEqual(len(edge.findall("di:waypoint", ns)), 2)
        for flow in flows:
            self.assertIn(flow.attrib["sourceRef"], nodes)
            self.assertIn(flow.attrib["targetRef"], nodes)
            self.assertIn(flow.attrib["id"], visual_refs)
        self.assertEqual(nodes["SearchTimer"].attrib["attachedToRef"], "Find")
        self.assertEqual(nodes["OfferTimer"].attrib["attachedToRef"], "WaitReply")
        self.assertEqual(nodes["CancelPickup"].attrib["attachedToRef"], "WaitPickup")
        self.assertEqual(nodes["TimerDef_Search"].find("b:timeDuration", ns).text, "PT60S")
        self.assertEqual(nodes["TimerDef_Offer"].find("b:timeDuration", ns).text, "PT20S")
        self.assertEqual(nodes["p6"].attrib["targetRef"], "WaitPickup")
        self.assertEqual(nodes["p7"].attrib["targetRef"], "NoCandidates")


if __name__ == "__main__":
    unittest.main()
