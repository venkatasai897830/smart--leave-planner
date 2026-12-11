"""
Smart Leave Planner
Python Programming Hackathon - Malla Reddy Technical Campus

Finds the smartest days to take leave: it bridges weekends and public
holidays so that a few leave days give the longest possible breaks.

Usage examples
    python smart_leave_planner.py
    python smart_leave_planner.py --year 2027 --leaves 10
    python smart_leave_planner.py --leaves 6 --sunday-only
    python smart_leave_planner.py --calendar
"""

import argparse
import csv
import calendar
from bisect import bisect_left
from datetime import date, timedelta


# ---------------------------------------------------------------- 1. INPUT
def load_holidays(path):
    """Read a CSV file (date,name) into a dictionary {date: name}."""
    holidays = {}
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.reader(f):
            if not row or row[0].strip().startswith("#") or row[0] == "date":
                continue
            y, m, d = map(int, row[0].strip().split("-"))
            holidays[date(y, m, d)] = row[1].strip()
    return holidays


# -------------------------------------------------------------- 2. PROCESS
def build_year(year, holidays, sunday_only):
    """Return the list of all dates of the year and a list of 'is day off?' flags."""
    weekend = {6} if sunday_only else {5, 6}          # Mon=0 ... Sun=6
    days, off = [], []
    d = date(year, 1, 1)
    while d.year == year:
        days.append(d)
        off.append(d.weekday() in weekend or d in holidays)
        d += timedelta(days=1)
    return days, off


def find_windows(days, off, holidays, max_leave):
    """
    A window is a block of consecutive days that starts and ends on a day off.
    Working days inside the window are the leave days we must apply for.
    Only 'maximal' windows are kept (the day before / after is a working day).
    """
    n = len(days)
    work_before = [0]                                  # prefix sum of working days
    for flag in off:
        work_before.append(work_before[-1] + (0 if flag else 1))

    off_idx = [i for i in range(n) if off[i]]
    windows = []
    for i in off_idx:
        if i > 0 and off[i - 1]:                       # start must be maximal
            continue
        for j in off_idx:
            if j < i:
                continue
            leave = work_before[j + 1] - work_before[i]
            if leave > max_leave:
                break
            if leave == 0:
                continue
            if j < n - 1 and off[j + 1]:               # end must be maximal
                continue
            length = j - i + 1
            names = [holidays[d] for d in days[i:j + 1] if d in holidays]
            leave_dates = [d for k, d in enumerate(days[i:j + 1], i) if not off[k]]
            windows.append({
                "start": days[i], "end": days[j], "s": i, "e": j,
                "length": length, "leave": leave, "bonus": length - leave,
                "ratio": round(length / leave, 2),
                "leave_dates": leave_dates, "holidays": names,
            })
    return windows


def best_plan(windows, budget):
    """
    Dynamic programming (weighted interval scheduling with a leave budget).
    Picks non-overlapping windows that give the maximum number of bonus days
    (free days gained) without using more than `budget` leave days.
    """
    ws = sorted(windows, key=lambda w: w["e"])
    ends = [w["e"] for w in ws]
    prev = [bisect_left(ends, w["s"]) for w in ws]     # windows ending before this starts
    m = len(ws)

    # score = bonus first, then total length as tie-breaker
    dp = [[0] * (budget + 1) for _ in range(m + 1)]
    for k in range(1, m + 1):
        w = ws[k - 1]
        score = w["bonus"] * 1000 + w["length"]
        for b in range(budget + 1):
            dp[k][b] = dp[k - 1][b]
            if w["leave"] <= b:
                take = score + dp[prev[k - 1]][b - w["leave"]]
                if take > dp[k][b]:
                    dp[k][b] = take

    chosen, k, b = [], m, budget                       # trace back the choices
    while k > 0:
        if dp[k][b] != dp[k - 1][b]:
            w = ws[k - 1]
            chosen.append(w)
            b -= w["leave"]
            k = prev[k - 1]
        else:
            k -= 1
    return sorted(chosen, key=lambda w: w["s"])


# ------------------------------------------------------------- 3. OUTPUT
def fmt(d):
    return d.strftime("%a %d %b")


def print_windows(title, windows):
    print(f"\n{title}")
    print("-" * 78)
    print(f"{'From':<12}{'To':<12}{'Days off':>9}{'Leave':>7}{'Ratio':>7}   Holidays")
    for w in windows:
        hol = ", ".join(w["holidays"]) or "weekend only"
        print(f"{fmt(w['start']):<12}{fmt(w['end']):<12}{w['length']:>9}"
              f"{w['leave']:>7}{w['ratio']:>7}   {hol}")


def print_calendar(year, days, off, plan, holidays):
    leave_set = {d for w in plan for d in w["leave_dates"]}
    print("\nCALENDAR   (L = take leave, H = holiday, . = weekend, number = working day)")
    for month in range(1, 13):
        print(f"\n{calendar.month_name[month]} {year}")
        print("Mo  Tu  We  Th  Fr  Sa  Su")
        first = date(year, month, 1)
        line = "    " * first.weekday()
        d = first
        while d.month == month:
            if d in leave_set:
                cell = "L"
            elif d in holidays:
                cell = "H"
            elif d.weekday() >= 5 and off[(d - date(year, 1, 1)).days]:
                cell = "."
            else:
                cell = str(d.day)
            line += f"{cell:<4}"
            if d.weekday() == 6:
                print(line.rstrip())
                line = ""
            d += timedelta(days=1)
        if line:
            print(line.rstrip())


def save_plan(plan, path):
    with open(path, "w", newline="", encoding="utf-8") as f:
        wr = csv.writer(f)
        wr.writerow(["start", "end", "days_off", "leave_days", "leave_dates", "holidays"])
        for w in plan:
            wr.writerow([w["start"], w["end"], w["length"], w["leave"],
                         " ".join(str(d) for d in w["leave_dates"]),
                         "; ".join(w["holidays"])])


def main():
    ap = argparse.ArgumentParser(description="Smart Leave Planner")
    ap.add_argument("--year", type=int, default=2027)
    ap.add_argument("--leaves", type=int, default=10, help="leave days you have")
    ap.add_argument("--holidays", default="holidays_2027.csv")
    ap.add_argument("--sunday-only", action="store_true",
                    help="Saturday is a working day (only Sunday is off)")
    ap.add_argument("--calendar", action="store_true", help="print month calendars")
    args = ap.parse_args()

    holidays = load_holidays(args.holidays)
    days, off = build_year(args.year, holidays, args.sunday_only)
    windows = find_windows(days, off, holidays, max_leave=min(args.leaves, 5))

    top = sorted(windows, key=lambda w: (-w["ratio"], -w["length"]))[:8]
    print_windows(f"TOP BREAKS IN {args.year} (best days-off per leave day)", top)

    plan = best_plan(windows, args.leaves)
    print_windows(f"BEST PLAN FOR {args.leaves} LEAVE DAYS", plan)

    used = sum(w["leave"] for w in plan)
    total = sum(w["length"] for w in plan)
    print("\nSUMMARY")
    print(f"  Leave days used   : {used} of {args.leaves}")
    print(f"  Days off you get  : {total}")
    print(f"  Free bonus days   : {total - used}")
    print(f"  Overall ratio     : {total / used:.2f} days off per leave day")
    print("\nApply leave on:")
    for w in plan:
        print("  " + ", ".join(d.strftime("%d %b (%a)") for d in w["leave_dates"]))

    save_plan(plan, "leave_plan.csv")
    print("\nPlan saved to leave_plan.csv")
    if args.calendar:
        print_calendar(args.year, days, off, plan, holidays)


if __name__ == "__main__":
    main()
