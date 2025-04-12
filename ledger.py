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
