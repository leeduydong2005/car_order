"""Selection uses observable candidates only; future behavior cannot enter this API."""
from .models import Candidate, Policy, nonnegative_number, nonnegative_integer


def exclusion(candidate: Candidate, invited: set[str], required_vehicle: str):
    reasons = []
    if candidate.driver_id in invited:
        reasons.append("Đã được mời trong yêu cầu này")
    if not candidate.online:
        reasons.append("Offline")
    if not candidate.idle:
        reasons.append("Đang bận")
    if candidate.vehicle_type != required_vehicle:
        reasons.append("Sai loại xe")
    if not candidate.reachable:
        reasons.append("Không có đường đến điểm đón")
    if not nonnegative_number(candidate.km):
        reasons.append("Khoảng cách thiếu hoặc không hợp lệ")
    if not nonnegative_integer(candidate.eta_s):
        reasons.append("ETA thiếu hoặc không hợp lệ")
    if not nonnegative_integer(candidate.load):
        reasons.append("Tải thiếu hoặc không hợp lệ")
    return "; ".join(reasons)


def choose(candidates: tuple[Candidate, ...], policy: Policy,
           invited: set[str] | None = None, required_vehicle="car"):
    invited = invited or set()
    reasons = {c.driver_id: exclusion(c, invited, required_vehicle) for c in candidates}
    eligible = [c for c in candidates if not reasons[c.driver_id]]
    eta_min = min((c.eta_s for c in eligible), default=None)
    threshold = None if policy.rule == "A" or eta_min is None else eta_min + policy.delta_s
    qualified = [c for c in eligible if threshold is None or c.eta_s <= threshold]
    sort_key = ((lambda c: (c.km, c.driver_id)) if policy.rule == "A"
                else (lambda c: (c.load, c.eta_s, c.driver_id)))
    ranked = sorted(qualified, key=sort_key)
    winner = ranked[0] if ranked else None
    ranks = {c.driver_id: i + 1 for i, c in enumerate(ranked)}
    rows = []
    for c in sorted(candidates, key=lambda c: c.driver_id):
        selected = winner is not None and c.driver_id == winner.driver_id
        reason = reasons[c.driver_id]
        if not reason and threshold is not None and c.eta_s > threshold:
            reason = f"Ngoài ngưỡng ETA: {c.eta_s} > {eta_min} + {policy.delta_s}"
        if not reason:
            criterion = "(km, mã xe)" if policy.rule == "A" else "(tải, ETA, mã xe)"
            reason = (f"Được chọn: nhỏ nhất theo {criterion} = {sort_key(c)}" if selected
                      else f"Đủ ngưỡng, xếp sau theo {criterion} = {sort_key(c)}")
        rows.append({"driver_id": c.driver_id, "km": c.km, "eta_s": c.eta_s,
                     "load": c.load, "online": c.online, "idle": c.idle,
                     "vehicle_type": c.vehicle_type, "reachable": c.reachable,
                     "already_invited": c.driver_id in invited,
                     "eligible": not bool(reasons[c.driver_id]),
                     "eta_min_s": eta_min, "threshold_s": threshold,
                     "within_threshold": not bool(reasons[c.driver_id]) and
                         (threshold is None or c.eta_s <= threshold),
                     "rank": ranks.get(c.driver_id), "selected": selected, "reason": reason})
    return winner, rows
