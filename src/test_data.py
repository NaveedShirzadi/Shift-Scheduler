"""Create and check small and large sample employee CSV files."""
from __future__ import annotations
import argparse
import csv
import random
import tempfile
import time
from pathlib import Path
from .data import InputError, read_employees

ROLES = ["cook", "cashier", "drive_thru", "cook|cashier", "cashier|drive_thru"]


def generate(path, count=30, *, bad=False, seed=17):
    randomizer = random.Random(seed)
    columns = ["id", "name", "roles", "available_start", "available_end", "max_hours",
               "days_available", "max_weekly_hours", "hours_already_worked",
               "desired_weekly_hours", "avoid_mornings", "avoid_days", "waive_meal"]
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(columns)
        for i in range(1, count+1):
            start = randomizer.choice([8, 9, 10, 11, 12, 13, 14])
            end = min(start + randomizer.choice([4, 5, 6, 7, 8]), 22)
            ident = i
            maxh = randomizer.choice([6, 8])
            available = f"{start:02d}:00"
            if bad:
                if i == count-2:
                    ident = 1  # duplicate ID
                elif i == count-1:
                    available = "12:15"  # invalid half-hour start
                elif i == count:
                    maxh = 0
            w.writerow([ident, f"Worker{i:03d}", randomizer.choice(ROLES), available,
                        f"{end:02d}:00", maxh, "Mon|Tue|Wed|Thu|Fri|Sat|Sun",
                        48, randomizer.choice([0,8,16,24]), 32,
                        randomizer.choice(["no","no","yes"]), "", "no"])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--counts", nargs="*", type=int, default=[8,30,100,300])
    parser.add_argument("--save-dir", default=None, help="Optional directory for generated CSVs")
    args = parser.parse_args()
    from contextlib import ExitStack
    with ExitStack() as stack:
        folder = Path(args.save_dir) if args.save_dir else Path(stack.enter_context(tempfile.TemporaryDirectory()))
        folder.mkdir(exist_ok=True, parents=True)
        for n in args.counts:
            good = folder / f"employees_{n}.csv"
            generate(good, n)
            start = time.perf_counter()
            emps = read_employees(good)
            elapsed = time.perf_counter() - start
            print(f"VALID {n:4d} records: {len(emps):4d} accepted, validation {elapsed:.5f} sec")
        n = max(4, max(args.counts))
        broken = folder / f"employees_{n}_messy.csv"
        generate(broken, n, bad=True)
        try:
            read_employees(broken)
        except InputError as exc:
            print("MESSY data REJECTED as expected:", exc)
        else:
            raise AssertionError("Messy data was incorrectly accepted")


if __name__ == "__main__":
    main()
