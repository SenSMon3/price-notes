import json
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

import ledger as l


SAMPLE = Path(__file__).parent / "examples" / "quotes.csv"


def test_label():
    assert l.label("  灯塔　Ａ１１\n 样品 ") == "灯塔 A11 样品"
    for bad in (" ", "\t", "a\0", None):
        with pytest.raises(ValueError, match="item"):
            l.label(bad)


def test_day():
    assert l.day(" 2024-02-29 ") == date(2024, 2, 29)
    for bad in ("2023-02-29", "20240507", "2024-W02-1", "2024-4-7", "2024-05-01Z"):
        with pytest.raises(ValueError, match="date"):
            l.day(bad)


def test_amount():
    assert l.display(l.amount("00040.200000")) == "40.2"
    assert l.display(l.amount("0.000001")) == "0.000001"
    assert l.display(l.amount("10")) == "10"
    for bad in (False, "NaN", "Infinity", "-1", 0, "1.9999991", "1e9", "1" * 16):
        with pytest.raises(ValueError, match="price"):
            l.amount(bad)
