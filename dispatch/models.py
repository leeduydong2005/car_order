from dataclasses import dataclass, field
from enum import StrEnum
from math import isfinite


class Outcome(StrEnum):
    PICKED_UP = "picked_up"
    CANCELLED_BEFORE = "cancelled_before_match"
    CANCELLED_AFTER = "cancelled_after_match"
    NO_CANDIDATES = "no_candidates"
    SEARCH_TIMEOUT = "search_timeout"


OUTCOME_LABELS = {
    Outcome.PICKED_UP: "Đón thành công",
    Outcome.CANCELLED_BEFORE: "Hủy trước ghép",
    Outcome.CANCELLED_AFTER: "Hủy sau ghép",
    Outcome.NO_CANDIDATES: "Hết ứng viên",
    Outcome.SEARCH_TIMEOUT: "Hết hạn tìm",
}

EVENT_LABELS = {
    "request_created": "Đặt xe",
    "decision": "Xét ứng viên",
    "offer_sent": "Gửi lời mời",
    "offer_expired": "Hết hạn lời mời",
    "offer_rejected": "Từ chối",
    "offer_accepted": "Nhận hợp lệ",
    "late_reply_ignored": "Phản hồi muộn, bỏ qua",
    "request_cancelled": "Khách hủy",
    "search_expired": "Hết hạn tìm",
    "pickup": "Đón khách",
    "terminal": "Kết thúc yêu cầu",
}


def nonnegative_number(value):
    return (isinstance(value, (int, float)) and not isinstance(value, bool)
            and isfinite(value) and value >= 0)


def nonnegative_integer(value):
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


@dataclass(frozen=True)
class Candidate:
    driver_id: str
    km: float | None
    eta_s: int | None
    load: int | None
    online: bool = True
    idle: bool = True
    vehicle_type: str = "car"
    reachable: bool = True


@dataclass(frozen=True)
class Behavior:
    reply_s: int = 10
    accepts: bool = True
    travel_s: int = 300

    def validate(self):
        if not nonnegative_integer(self.reply_s) or not nonnegative_integer(self.travel_s):
            raise ValueError("Độ trễ trả lời và thời gian đi thực tế phải là số nguyên không âm.")
        if not isinstance(self.accepts, bool):
            raise ValueError("Phản hồi nhận/từ chối phải là boolean.")


@dataclass(frozen=True)
class Scenario:
    case_id: str
    title: str
    candidates: tuple[Candidate, ...]
    behaviors: dict[str, Behavior]
    cancel_at_s: int | None = None
    required_vehicle: str = "car"
    alias: str = ""
    description: str = ""

    def validate(self):
        if self.cancel_at_s is not None and not nonnegative_integer(self.cancel_at_s):
            raise ValueError("Thời điểm khách hủy phải là số nguyên không âm hoặc để trống.")
        ids = [c.driver_id for c in self.candidates]
        if any(not isinstance(i, str) or not i.strip() for i in ids) or len(set(ids)) != len(ids):
            raise ValueError("Mã tài xế phải là chuỗi khác rỗng và duy nhất trong ca.")
        if set(ids) != set(self.behaviors):
            raise ValueError("Mỗi tài xế cần đúng một cấu hình hành vi tiềm năng.")
        for behavior in self.behaviors.values():
            behavior.validate()


@dataclass(frozen=True)
class Policy:
    rule: str
    delta_s: int = 0
    search_limit_s: int = 60
    offer_limit_s: int = 20

    def __post_init__(self):
        if self.rule not in ("A", "B"):
            raise ValueError("Chính sách phải là A hoặc B.")
        if not nonnegative_integer(self.delta_s):
            raise ValueError("Δ phải là số nguyên không âm.")
        if not nonnegative_integer(self.search_limit_s) or self.search_limit_s == 0:
            raise ValueError("Hạn tìm phải là số nguyên dương.")
        if not nonnegative_integer(self.offer_limit_s) or self.offer_limit_s == 0:
            raise ValueError("Hạn lời mời phải là số nguyên dương.")

    @property
    def name(self):
        return "A" if self.rule == "A" else f"B{self.delta_s}"


@dataclass
class Result:
    run_id: str
    request_id: str
    case_id: str
    policy: str
    delta_s: int
    search_limit_s: int
    offer_limit_s: int
    t0: int = 0
    t1: int | None = None
    t2: int | None = None
    terminal_at_s: int | None = None
    outcome: Outcome | None = None
    driver_id: str | None = None
    offer_count: int = 0
    events: list[dict] = field(default_factory=list)
    decisions: list[dict] = field(default_factory=list)

    @property
    def T1(self):
        return None if self.t1 is None else self.t1 - self.t0

    @property
    def T2(self):
        return None if self.t2 is None else self.t2 - self.t1

    @property
    def T(self):
        return None if self.t2 is None else self.t2 - self.t0

    def keys(self):
        return {"run_id": self.run_id, "request_id": self.request_id,
                "case_id": self.case_id, "policy": self.policy, "delta_s": self.delta_s}
