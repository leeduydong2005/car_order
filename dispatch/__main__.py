import argparse
import sys

from .cases import base_cases, run_suite, standard_policies
from .models import Policy, OUTCOME_LABELS, EVENT_LABELS
from .export import export_directory
from .metrics import summarize


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Hệ thống mô phỏng và phân tích điều phối đặt xe")
    parser.add_argument("--suite", choices=["base"], default="base")
    parser.add_argument("--case", help="Mã ca 1–8 hoặc tên ca trong tài liệu")
    parser.add_argument("--policy", choices=["A", "B0", "B60", "B"])
    parser.add_argument("--delta", type=int, default=60)
    parser.add_argument("--out", help="Thư mục xuất bốn CSV")
    parser.add_argument("--trace", action="store_true", help="In nhật ký từng sự kiện")
    args = parser.parse_args(argv)
    cases = base_cases()
    if args.case:
        cases = tuple(c for c in cases if args.case in (c.case_id, c.alias))
        if not cases:
            parser.error("Không tìm thấy ca. Dùng 1–8 hoặc alias trong tài liệu.")
    if args.delta < 0:
        parser.error("Δ phải không âm.")
    policies = standard_policies()
    if args.policy:
        policies = (Policy("A") if args.policy == "A" else Policy("B", args.delta if args.policy == "B" else int(args.policy[1:])),)
    results = run_suite(cases, policies)
    for r in results:
        print(f"Ca {r.case_id:>2} | {r.policy:>5} | {OUTCOME_LABELS[r.outcome]:<18} @{r.terminal_at_s}s | mời {r.offer_count} | T={r.T if r.T is not None else '—'}")
        if args.trace:
            for e in r.events:
                print(f"  #{e['sequence']:02} {e['at_s']:>4}s {EVENT_LABELS[e['event']]:<24} xe={e['driver_id'] or '—'} offer={e['offer_id'] or '—'}")
    print("\nKPI (số liệu tính từ kết quả chạy):")
    for row in summarize(results):
        detail = (f"{row['numerator']}/{row['denominator']}" if row["denominator"] is not None
                  else f"{row['value']} s, n={row['n']}" if row["value"] is not None else "chưa xác định")
        print(f"  {row['policy']:>5} | {row['metric']:<20} | {detail}")
    if args.out:
        print(f"\nĐã xuất {len(results)} yêu cầu: {export_directory(results, args.out).resolve()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
