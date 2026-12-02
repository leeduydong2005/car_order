import unittest
from dataclasses import replace

from dispatch import Candidate, Behavior, Scenario, Policy, simulate, base_cases, run_suite
from dispatch.models import Outcome
from dispatch.selection import choose
from dispatch.metrics import summarize, paired_differences


def scenario(candidates=None, behaviors=None, cancel=None):
    candidates = (Candidate("X", 1, 10, 0),) if candidates is None else tuple(candidates)
    behaviors = {c.driver_id: Behavior(reply_s=1, travel_s=10) for c in candidates} if behaviors is None else behaviors
    return Scenario("test", "Test", candidates, behaviors, cancel)


class AcceptanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.results = run_suite(run_id="acceptance")

    def test_all_24_results(self):
        expected = {
            "1": [490, 310, 340], "2": [490, 310, 320], "3": [490, 310, 330],
            "4": [(Outcome.CANCELLED_BEFORE, 5)] * 3,
            "5": [(Outcome.NO_CANDIDATES, 0)] * 3,
            "6": [490, 310, 610], "7": [(Outcome.CANCELLED_AFTER, 400), 310, 340],
            "8": [(Outcome.SEARCH_TIMEOUT, 60)] * 3,
        }
        self.assertEqual(len(self.results), 24)
        for r in self.results:
            with self.subTest(case=r.case_id, policy=r.policy):
                value = expected[r.case_id][["A", "B0", "B60"].index(r.policy)]
                outcome, at = value if isinstance(value, tuple) else (Outcome.PICKED_UP, value)
                self.assertEqual((r.outcome, r.terminal_at_s), (outcome, at))
                self.assertEqual(r.t2, at if outcome == Outcome.PICKED_UP else None)

    def test_all_kpis(self):
        expected = {"A": (5, 4, 490, 490, 490), "B0": (5, 5, 310, 310, 310), "B60": (5, 5, 388, 400, 610)}
        summary = {(s["policy"], s["metric"]): s for s in summarize(self.results)}
        for policy, (matched, picked, avg, common, p90) in expected.items():
            with self.subTest(policy=policy):
                for metric, numerator in (("matched_ratio", matched), ("pickup_ratio", picked)):
                    self.assertEqual((summary[policy, metric]["numerator"], summary[policy, metric]["denominator"]), (numerator, 8))
                for metric, value in (("mean_wait_s", avg), ("common_mean_wait_s", common), ("p90_wait_s", p90)):
                    self.assertEqual(summary[policy, metric]["value"], value)
                self.assertEqual(summary[policy, "common_mean_wait_s"]["n"], 4)

    def test_pairwise_intersection(self):
        diffs = paired_differences(self.results)
        self.assertEqual([(d["case_id"], d["difference_s"]) for d in diffs],
                         [("1", -150), ("2", -170), ("3", -160), ("6", 120)])
        self.assertEqual(len(paired_differences(self.results, "B0", "B60")), 5)

    def test_case3_trace_and_late_offer(self):
        r = next(r for r in self.results if (r.case_id, r.policy) == ("3", "B60"))
        significant = [(e["event"], e["at_s"], e["driver_id"]) for e in r.events
                       if e["event"] in ("offer_sent", "offer_expired", "offer_accepted", "pickup", "late_reply_ignored")]
        self.assertEqual(significant, [("offer_sent", 0, "C"), ("offer_expired", 20, "C"),
                                       ("offer_sent", 20, "B"), ("offer_accepted", 30, "B"),
                                       ("late_reply_ignored", 35, "C"), ("pickup", 330, "B")])
        c_offer = next(e["offer_id"] for e in r.events if e["event"] == "offer_sent")
        self.assertEqual(next(e["offer_id"] for e in r.events if e["event"] == "late_reply_ignored"), c_offer)

    def test_case8_three_offers_and_recomputed_minimum(self):
        for r in (r for r in self.results if r.case_id == "8"):
            offers = [e for e in r.events if e["event"] == "offer_sent"]
            self.assertEqual([e["at_s"] for e in offers], [0, 20, 40])
        b = next(r for r in self.results if (r.case_id, r.policy) == ("8", "B60"))
        self.assertEqual([d["eta_min_s"] for d in b.decisions if d["selected"]], [300, 300, 480])

    def test_invariants_every_request(self):
        for r in self.results:
            with self.subTest(case=r.case_id, policy=r.policy):
                self.assertEqual(sum(e["event"] == "terminal" for e in r.events), 1)
                self.assertEqual(r.events[-1]["event"], "terminal")
                self.assertEqual([e["sequence"] for e in r.events], list(range(1, len(r.events) + 1)))
                self.assertEqual([e["at_s"] for e in r.events], sorted(e["at_s"] for e in r.events))
                opened, invited = None, set()
                for e in r.events:
                    if e["event"] == "offer_sent":
                        self.assertIsNone(opened)
                        self.assertNotIn(e["driver_id"], invited)
                        opened = e["offer_id"]
                        invited.add(e["driver_id"])
                    if e["event"] in ("offer_expired", "offer_rejected", "offer_accepted"):
                        self.assertEqual(opened, e["offer_id"])
                        opened = None
                    if e["event"] == "terminal":
                        opened = None

    def test_repeatable_except_run_identifiers(self):
        again = run_suite(run_id="acceptance")
        self.assertEqual(self.results, again)
        self.assertEqual(len({r.request_id for r in again}), 24)


class SelectionTests(unittest.TestCase):
    def test_delta29_delta30_boundary_and_independent_deadline(self):
        case = base_cases()[0]
        for delta, driver in ((0, "B"), (29, "B"), (30, "C"), (60, "C")):
            r = simulate(case, Policy("B", delta))
            self.assertEqual(r.driver_id, driver)
            self.assertEqual(r.search_limit_s, 60)

    def test_a_distance_tie_uses_id(self):
        pool = (Candidate("B", 1, 20, 0), Candidate("A", 1, 30, 9))
        self.assertEqual(choose(pool, Policy("A"))[0].driver_id, "A")

    def test_b0_eta_tie_still_uses_load(self):
        pool = (Candidate("A", 1, 20, 5), Candidate("B", 2, 20, 1))
        self.assertEqual(choose(pool, Policy("B", 0))[0].driver_id, "B")

    def test_b_load_tie_uses_eta_then_id(self):
        pool = (Candidate("C", 1, 25, 1), Candidate("B", 2, 20, 1), Candidate("A", 3, 20, 1))
        self.assertEqual(choose(pool, Policy("B", 60))[0].driver_id, "A")

    def test_all_exclusions_even_for_a(self):
        base = Candidate("X", 1, 20, 1)
        changes = [{"online": False}, {"idle": False}, {"reachable": False}, {"vehicle_type": "bike"},
                   {"km": None}, {"km": -1}, {"km": float("nan")}, {"km": float("inf")},
                   {"eta_s": None}, {"eta_s": -1}, {"eta_s": 1.5}, {"load": None}, {"load": -1}, {"load": True}]
        for change in changes:
            with self.subTest(change=change):
                winner, rows = choose((replace(base, **change),), Policy("A"))
                self.assertIsNone(winner)
                self.assertFalse(rows[0]["eligible"])
                self.assertTrue(rows[0]["reason"])
        self.assertIsNone(choose((base,), Policy("B"), {"X"})[0])

    def test_zero_features_are_valid(self):
        self.assertEqual(choose((Candidate("Z", 0, 0, 0),), Policy("B"))[0].driver_id, "Z")

    def test_future_behavior_does_not_affect_choice(self):
        original = base_cases()[0]
        changed = replace(original, behaviors={d: Behavior(100, False, 900) for d in original.behaviors})
        for policy in (Policy("A"), Policy("B", 0), Policy("B", 60)):
            a, b = simulate(original, policy), simulate(changed, policy)
            self.assertEqual(a.decisions[0]["driver_id"], b.decisions[0]["driver_id"])
            self.assertEqual([d["driver_id"] for d in a.decisions if d["round_no"] == 1 and d["selected"]],
                             [d["driver_id"] for d in b.decisions if d["round_no"] == 1 and d["selected"]])


class EventBoundaryTests(unittest.TestCase):
    def test_cancel_zero_precedes_selection_even_when_empty(self):
        r = simulate(scenario([], {}, 0), Policy("A"))
        self.assertEqual((r.outcome, r.terminal_at_s, r.offer_count), (Outcome.CANCELLED_BEFORE, 0, 0))
        self.assertFalse(r.decisions)

    def test_cancel_at_acceptance_wins(self):
        r = simulate(scenario(cancel=1), Policy("A"))
        self.assertEqual(r.outcome, Outcome.CANCELLED_BEFORE)
        self.assertIsNone(r.t1)

    def test_cancel_at_pickup_wins(self):
        r = simulate(scenario(cancel=11), Policy("A"))
        self.assertEqual((r.outcome, r.t1, r.t2), (Outcome.CANCELLED_AFTER, 1, None))

    def test_response_exactly20_loses_to_offer_timeout(self):
        r = simulate(scenario(behaviors={"X": Behavior(20, True, 10)}), Policy("A"))
        self.assertEqual((r.outcome, r.t1, r.terminal_at_s), (Outcome.NO_CANDIDATES, None, 20))
        self.assertIn("offer_expired", [e["event"] for e in r.events])

    def test_response_at_search_deadline_loses(self):
        r = simulate(scenario(behaviors={"X": Behavior(60, True, 10)}), Policy("A", offer_limit_s=100))
        self.assertEqual((r.outcome, r.t1, r.terminal_at_s), (Outcome.SEARCH_TIMEOUT, None, 60))

    def test_cancel_precedes_all_deadlines(self):
        r = simulate(scenario(behaviors={"X": Behavior(20, True, 10)}, cancel=20),
                     Policy("B", 60, search_limit_s=20))
        self.assertEqual(r.outcome, Outcome.CANCELLED_BEFORE)
        self.assertNotIn("offer_expired", [e["event"] for e in r.events])
        self.assertNotIn("search_expired", [e["event"] for e in r.events])

    def test_search_deadline_precedes_offer_deadline(self):
        r = simulate(scenario(behaviors={"X": Behavior(20, True, 10)}), Policy("A", search_limit_s=20))
        self.assertEqual(r.outcome, Outcome.SEARCH_TIMEOUT)
        self.assertNotIn("offer_expired", [e["event"] for e in r.events])

    def test_valid_acceptance_stops_search_clock(self):
        r = simulate(scenario(behaviors={"X": Behavior(19, True, 600)}), Policy("B", 0))
        self.assertEqual((r.outcome, r.t1, r.t2), (Outcome.PICKED_UP, 19, 619))

    def test_zero_reply_and_travel_not_missing(self):
        r = simulate(scenario(behaviors={"X": Behavior(0, True, 0)}), Policy("A"))
        self.assertEqual((r.t1, r.t2, r.T1, r.T2, r.T), (0, 0, 0, 0, 0))

    def test_terminal_ignores_future_cancellation(self):
        r = simulate(scenario(cancel=12), Policy("A"))
        self.assertEqual((r.outcome, r.t2), (Outcome.PICKED_UP, 11))
        self.assertNotIn("request_cancelled", [e["event"] for e in r.events])

    def test_all_cancelled_no_undefined_metrics_as_zero(self):
        results = run_suite([replace(c, cancel_at_s=0) for c in base_cases()])
        for row in summarize(results):
            if row["unit"] == "s":
                self.assertIsNone(row["value"])
                self.assertEqual(row["n"], 0)
            else:
                self.assertEqual((row["numerator"], row["denominator"]), (0, 8))
        self.assertEqual(paired_differences(results), [])

    def test_negative_and_invalid_configuration(self):
        for kwargs in ({"delta_s": -1}, {"delta_s": 1.5}, {"search_limit_s": 0}, {"offer_limit_s": -1}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                Policy("B", **kwargs)
        for behavior in (Behavior(-1, True, 0), Behavior(0, True, -1)):
            with self.assertRaises(ValueError):
                simulate(scenario(behaviors={"X": behavior}), Policy("A"))
        with self.assertRaises(ValueError):
            simulate(scenario(cancel=-1), Policy("A"))

    def test_duplicate_and_missing_driver_behavior_rejected(self):
        with self.assertRaises(ValueError):
            simulate(scenario([Candidate("X", 1, 1, 1)] * 2), Policy("A"))
        with self.assertRaises(ValueError):
            simulate(scenario(behaviors={}), Policy("A"))


if __name__ == "__main__":
    unittest.main()
