from dataclasses import replace
from uuid import uuid4

from .models import Candidate, Behavior, Scenario, Policy
from .engine import simulate


def base_cases():
    candidates = (Candidate("A", 1.2, 480, 2), Candidate("B", 1.8, 300, 4),
                  Candidate("C", 1.9, 330, 1))
    behaviors = {"A": Behavior(travel_s=480), "B": Behavior(travel_s=300), "C": Behavior(travel_s=330)}
    definitions = [
        ("1", "Bình thường", "binh_thuong", "Mọi xe đủ điều kiện, nhận sau 10 giây.", {}, None),
        ("2", "C từ chối", "tu_choi", "Chỉ thay đổi: C từ chối sau 10 giây.", {"C": replace(behaviors["C"], accepts=False)}, None),
        ("3", "C phản hồi trễ", "tre_phan_hoi", "Chỉ thay đổi: C trả lời sau 35 giây kể từ lúc được mời.", {"C": replace(behaviors["C"], reply_s=35)}, None),
        ("4", "Khách hủy sớm", "huy_som", "Khách hủy ở giây 5 nếu yêu cầu chưa kết thúc.", {}, 5),
        ("5", "Hết ứng viên", "het_xe", "Tập ứng viên rỗng.", {}, None),
        ("6", "ETA khác thực tế", "eta_sai", "Chỉ thay đổi: C đi thực tế 600 giây, ETA vẫn là 330 giây.", {"C": replace(behaviors["C"], travel_s=600)}, None),
        ("7", "Hủy khi chờ đón", "huy_khi_cho_don", "Khách hủy ở giây 400 nếu chưa được đón.", {}, 400),
        ("8", "Hết hạn tìm", "het_han", "Mọi tài xế trả lời nhận sau 30 giây tính từ lúc được mời.", {d: replace(b, reply_s=30) for d, b in behaviors.items()}, None),
    ]
    return tuple(Scenario(case_id, title, () if case_id == "5" else candidates,
                          {} if case_id == "5" else {**behaviors, **changes}, cancel,
                          alias=alias, description=description)
                 for case_id, title, alias, description, changes, cancel in definitions)


def standard_policies():
    return Policy("A"), Policy("B", 0), Policy("B", 60)


def run_suite(scenarios=None, policies=None, run_id=None):
    run_id = run_id or uuid4().hex
    scenarios = base_cases() if scenarios is None else tuple(scenarios)
    policies = standard_policies() if policies is None else tuple(policies)
    if len({s.case_id for s in scenarios}) != len(scenarios):
        raise ValueError("Mã ca không được trùng trong một bộ chạy.")
    if len({p.name for p in policies}) != len(policies):
        raise ValueError("Tên chính sách không được trùng trong một bộ chạy.")
    return [simulate(s, p, run_id) for s in scenarios for p in policies]
