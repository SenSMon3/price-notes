"""Check a local export before adding it to the price database."""

from __future__ import annotations

import argparse
import csv
import json
import re
import unicodedata
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path


def label(raw: str) -> str:
    if not isinstance(raw, str):
        raise ValueError("item")
    value = " ".join(unicodedata.normalize("NFKC", raw).split())
    if not value or not value.isprintable():
        raise ValueError("item")
    return value


def day(raw: str) -> date:
    if isinstance(raw, str) and re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", raw.strip()):
        try:
            return date.fromisoformat(raw.strip())
        except ValueError:
            pass
    raise ValueError("date")


def amount(raw: object) -> Decimal:
    value = str(raw).strip()
    if re.fullmatch(r"[0-9]{1,15}(?:\.[0-9]{1,6})?", value):
        number = Decimal(value)
        if number > 0:
            return number
    raise ValueError("price")


def display(number: Decimal) -> str:
    value = format(number, "f")
    return value.rstrip("0").rstrip(".") if "." in value else value
