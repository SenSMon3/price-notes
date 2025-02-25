import json
import sqlite3
from pathlib import Path

import pytest
from prices import load, make_page, read, summarize


def test_real_pipeline():
    sample = Path(__file__).parent / "examples/quotes.csv"
    db = sqlite3.connect(":memory:")
    df = load(db, [sample, sample])
    assert len(df) == 240
    result = summarize(df, {"夜航灯塔": 120})
    assert len(result) == 4 and [i["item"] for i in result if i["alert"]] == [
        "夜航灯塔"
    ]
    assert result[0]["week"] == -1.16 and result[0]["month"] == -11.16
    db.close()
