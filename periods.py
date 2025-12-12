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
