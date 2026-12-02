"""Heap events: cancellation, search deadline, offer expiry, reply, pickup."""
import heapq
from itertools import count
from uuid import uuid4

from .models import Scenario, Policy, Result, Outcome
from .selection import choose

PRIORITY = {"cancel": 0, "search_deadline": 1, "offer_expiry": 2, "reply": 3, "pickup": 4}


def simulate(scenario: Scenario, policy: Policy, run_id: str | None = None) -> Result:
    scenario.validate()
    run_id = run_id or uuid4().hex
    result = Result(run_id, f"{run_id}:{scenario.case_id}:{policy.name}", scenario.case_id,
                    policy.name, policy.delta_s, policy.search_limit_s, policy.offer_limit_s)
    queue, serial = [], count()
    invited = set()
    active = None
    round_no = 0

    def schedule(at, kind, driver=None, offer=None):
        heapq.heappush(queue, (at, PRIORITY[kind], next(serial), kind, driver, offer))

    def log(at, event, driver=None, offer=None, **extra):
        row = {**result.keys(), "sequence": len(result.events) + 1, "at_s": at,
               "event": event, "driver_id": driver, "offer_id": offer, **extra}
        result.events.append(row)
        return row["sequence"]

    def finish(at, outcome):
        nonlocal active
        result.outcome, result.terminal_at_s = outcome, at
        log(at, "terminal", result.driver_id, active[1] if active else None, outcome=outcome.value)
        active = None

    def search(at):
        nonlocal active, round_no
        if at >= policy.search_limit_s:
            log(at, "search_expired")
            finish(at, Outcome.SEARCH_TIMEOUT)
            return
        round_no += 1
        winner, rows = choose(scenario.candidates, policy, invited, scenario.required_vehicle)
        sequence = log(at, "decision", round_no=round_no)
        for row in rows:
            result.decisions.append({**result.keys(), "round_no": round_no,
                                     "sequence": sequence, "at_s": at, **row})
        if winner is None:
            finish(at, Outcome.NO_CANDIDATES)
            return
        result.offer_count += 1
        offer = f"{result.request_id}:offer-{result.offer_count}"
        active = winner.driver_id, offer
        invited.add(winner.driver_id)
        behavior = scenario.behaviors[winner.driver_id]
        log(at, "offer_sent", *active, expires_at_s=at + policy.offer_limit_s)
        schedule(at + policy.offer_limit_s, "offer_expiry", *active)
        schedule(at + behavior.reply_s, "reply", *active)

    log(0, "request_created")
    if scenario.cancel_at_s == 0:
        log(0, "request_cancelled")
        finish(0, Outcome.CANCELLED_BEFORE)
        return result
    if scenario.cancel_at_s is not None:
        schedule(scenario.cancel_at_s, "cancel")
    schedule(policy.search_limit_s, "search_deadline")
    search(0)
    while queue and result.outcome is None:
        at, _, _, kind, driver, offer = heapq.heappop(queue)
        if kind == "cancel":
            log(at, "request_cancelled", result.driver_id)
            finish(at, Outcome.CANCELLED_BEFORE if result.t1 is None else Outcome.CANCELLED_AFTER)
        elif kind == "search_deadline":
            if result.t1 is None:
                log(at, "search_expired")
                finish(at, Outcome.SEARCH_TIMEOUT)
        elif kind == "offer_expiry":
            if result.t1 is None and active == (driver, offer):
                log(at, "offer_expired", driver, offer)
                active = None
                search(at)
        elif kind == "reply":
            if result.t1 is not None or active != (driver, offer):
                log(at, "late_reply_ignored", driver, offer)
            elif not scenario.behaviors[driver].accepts:
                log(at, "offer_rejected", driver, offer)
                active = None
                search(at)
            else:
                result.t1, result.driver_id = at, driver
                log(at, "offer_accepted", driver, offer)
                active = None
                schedule(at + scenario.behaviors[driver].travel_s, "pickup", driver, offer)
        elif kind == "pickup":
            result.t2 = at
            log(at, "pickup", driver, offer)
            finish(at, Outcome.PICKED_UP)
    return result
