"""Tương thích lệnh minh họa trong phụ lục; tái sử dụng engine chính."""
import argparse
from dispatch.__main__ import main

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--delta", type=int, default=60)
    parser.add_argument("--case")
    args = parser.parse_args()
    if args.delta < 0:
        parser.error("delta phải không âm")
    for policy in ("A", "B"):
        argv = ["--policy", policy, "--delta", str(args.delta), "--trace"]
        if args.case:
            argv += ["--case", args.case]
        main(argv)
