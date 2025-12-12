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
