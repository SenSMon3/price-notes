"""Local daily quotes. No network or account required."""

import argparse
import json
import math
import os
import sqlite3
import tempfile
import unicodedata
from pathlib import Path

import pandas as pd
from plotly.offline import get_plotlyjs

TEMPLATE = Path(__file__).with_name("report.html")


def threshold(spec):
    name, sep, raw = spec.rpartition("=")
    name = " ".join(unicodedata.normalize("NFKC", name).split())
    try:
        value = float(raw)
    except ValueError:
        value = math.nan
    if not name or not sep or not math.isfinite(value) or value <= 0:
        raise argparse.ArgumentTypeError("提醒价请写成 商品名=正数")
    return name, value


def save_report(path, page):
    # A failed write should leave the user's last good report intact.
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(page)
        os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)
