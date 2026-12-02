from math import ceil
from statistics import mean


def paired_differences(results, left="A", right="B60"):
    a = {r.case_id: r for r in results if r.policy == left and r.t2 is not None}
    b = {r.case_id: r for r in results if r.policy == right and r.t2 is not None}
    return [{"case_id": c, "left_policy": left, "right_policy": right,
             "left_T_s": a[c].T, "right_T_s": b[c].T, "difference_s": b[c].T - a[c].T}
            for c in sorted(a.keys() & b.keys(), key=lambda c: (len(c), c))]


def summarize(results):
    """Return normalized metrics; absent denominators/means remain None, never zero."""
    output = []
    policies = list(dict.fromkeys(r.policy for r in results))
    success_sets = [{r.case_id for r in results if r.policy == p and r.t2 is not None} for p in policies]
    common = set.intersection(*success_sets) if success_sets else set()
    for policy in policies:
        group = [r for r in results if r.policy == policy]
        total, matched = len(group), sum(r.t1 is not None for r in group)
        waits = sorted(r.T for r in group if r.t2 is not None)
        common_waits = [r.T for r in group if r.case_id in common and r.t2 is not None]
        base = {"run_id": group[0].run_id, "policy": policy, "delta_s": group[0].delta_s}

        def add(metric, value, unit, numerator=None, denominator=None, n=None, case_ids=None):
            output.append({**base, "metric": metric, "value": value, "unit": unit,
                           "numerator": numerator, "denominator": denominator, "n": n,
                           "case_ids": ";".join(sorted(case_ids)) if case_ids is not None else None})

        add("matched_ratio", matched / total if total else None, "ratio", matched, total)
        add("pickup_ratio", len(waits) / total if total else None, "ratio", len(waits), total)
        add("mean_wait_s", mean(waits) if waits else None, "s", n=len(waits))
        add("common_mean_wait_s", mean(common_waits) if common_waits else None,
            "s", n=len(common_waits), case_ids=common)
        add("p90_wait_s", waits[ceil(.9 * len(waits)) - 1] if waits else None, "s", n=len(waits))
    return output
