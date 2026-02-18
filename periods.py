"""Summarize local daily quotes without filling in missing days."""

from __future__ import annotations

import argparse
import csv
import json
from calendar import monthrange
from datetime import date
from decimal import Decimal
from itertools import groupby
from pathlib import Path
from statistics import median

from ledger import day, display, load, series


def clip(entries, start: date | None = None, end: date | None = None):
    if start and end and start > end:
        raise ValueError("开始日期晚于结束日期")
    return [(d, p) for d, p in entries if (not start or d >= start) and (not end or d <= end)]


def key(d: date, unit: str) -> str:
    if unit == "week":
        year, week, _ = d.isocalendar()
        return f"{year:04d}-W{week:02d}"
    if unit == "month":
        return f"{d.year:04d}-{d.month:02d}"
    raise ValueError("只支持 week 和 month")


def capacity(d: date, unit: str) -> int:
    if unit == "week":
        return 7
    if unit == "month":
        return monthrange(d.year, d.month)[1]
    raise ValueError("未知周期")


def quantile(values, q: Decimal) -> Decimal:
    if not values or not 0 <= q <= 1:
        raise ValueError("空序列或无效分位点")
    ordered = sorted(values)
    index = q * (len(ordered) - 1)
    low = int(index)
    fraction = index - low
    if not fraction:
        return ordered[low]
    return ordered[low] + fraction * (ordered[low + 1] - ordered[low])


def bucket(entries, unit):
    first, last = entries[0], entries[-1]
    values = [p for _, p in entries]
    return {
        "period": key(first[0], unit),
        "days": len(entries),
        "capacity": capacity(first[0], unit),
        "first": display(first[1]),
        "last": display(last[1]),
        "low": display(min(values)),
        "q1": display(quantile(values, Decimal("0.25"))),
        "median": display(median(values)),
        "q3": display(quantile(values, Decimal("0.75"))),
        "high": display(max(values)),
    }


def rollup(entries, unit):
    return [bucket(list(rows), unit) for _, rows in groupby(entries, key=lambda e: key(e[0], unit))]


def history(entries, days: int):
    if not 1 <= days <= 366:
        raise ValueError("窗口天数应在 1 到 366 之间")
    start = 0
    for i, (d, price) in enumerate(entries):
        while (d - entries[start][0]).days > days:
            start += 1
        yield d, price, [v for _, v in entries[start:i]]


def deviation(price: Decimal, previous: list[Decimal], factor: int):
    if factor < 1:
        raise ValueError("倍数应大于零")
    center = median(previous)
    mad = median(abs(v - center) for v in previous)
    if abs(price - center) <= mad * factor:
        return None
    return {
        "value": display(price),
        "median": display(center),
        "mad": display(mad),
        "direction": "up" if price > center else "down",
    }


def jumps(entries, days: int, minimum: int, factor: int = 4):
    if not 2 <= minimum <= days <= 366 or factor < 1:
        raise ValueError("需要 2 ≤ 最少样本数 ≤ 窗口天数 ≤ 366，倍数应大于零")
    found = []
    for when, value, previous in history(entries, days):
        if len(previous) >= minimum:
            info = deviation(value, previous, factor)
            if info:
                found.append({"day": str(when), "observations": len(previous), **info})
    return found


def plateaus(entries, length: int = 3):
    if length < 2:
        raise ValueError("同价天数至少为 2")
    result = []
    for _, group in groupby(enumerate(entries), key=lambda x: (x[1][1], x[1][0].toordinal() - x[0])):
        run = [entry for _, entry in group]
        if len(run) >= length:
            result.append({
                "from": str(run[0][0]), "to": str(run[-1][0]),
                "days": len(run), "value": display(run[0][1]),
            })
    return result


def report(ledger, unit="week", start=None, end=None, days=7, minimum=4, factor=4):
    clip([], start, end)
    jumps([], days, minimum, factor)
    result = {"issues": len(ledger.issues), "items": {}}
    for name, rows in series(ledger).items():
        selected = clip(rows, start, end)
        if selected:
            result["items"][name] = {
                "periods": rollup(selected, unit),
                "jumps": jumps(selected, days, minimum, factor),
                "plateaus": plateaus(selected),
            }
    return result


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("file", type=Path)
    p.add_argument("--unit", choices=["week", "month"], default="week")
    p.add_argument("--start", type=day)
    p.add_argument("--end", type=day)
    p.add_argument("--days", type=int, default=7)
    p.add_argument("--minimum", type=int, default=4)
    p.add_argument("--factor", type=int, default=4)
    args = vars(p.parse_args(argv))
    try:
        result = report(load(args.pop("file")), **args)
    except (OSError, ValueError, csv.Error) as error:
        p.error(str(error))
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
