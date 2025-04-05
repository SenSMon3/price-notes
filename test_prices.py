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


def test_json(tmp_path):
    p = tmp_path / "one.json"
    p.write_text(
        json.dumps(
            [
                {"item": "  塔   A ", "price": 12, "date": "2026-02-01"},
                {"item": "塔 A", "price": 9, "date": "2026-02-01"},
            ]
        )
    )
    db = sqlite3.connect(":memory:")
    df = load(db, [p])
    db.close()
    row = summarize(df, {})[0]
    assert row["week"] is None and row["last"] == 9 and row["item"] == "塔 A"
    row["item"] = '</script><script>alert("x")</script>'
    assert row["item"] not in make_page([row], False)


def test_bad_data(tmp_path):
    p = tmp_path / "bad.csv"
    for data in ("date,item,price\n2026-02-30,hi,0", "date,bad\n123,1"):
        p.write_text(data)
        with pytest.raises(ValueError):
            read(p)


def test_template_is_not_an_output(monkeypatch):
    import prices, sys

    before = prices.TEMPLATE.read_bytes()
    monkeypatch.setattr(
        sys, "argv", ["prices.py", "--sample", "--out", str(prices.TEMPLATE)]
    )
    with pytest.raises(SystemExit):
        prices.main()
    assert prices.TEMPLATE.read_bytes() == before


def test_invalid_thresholds():
    import argparse
    from prices import threshold

    for bad in ["=1", "a=zero", "b=nan", "c=inf", "d=-2"]:
        with pytest.raises(argparse.ArgumentTypeError):
            threshold(bad)
    assert threshold("  船  Ｂ =10.5") == ("船 B", 10.5)


def test_write_failure_preserves_previous_page(monkeypatch, tmp_path):
    import prices

    target = tmp_path / "last.html"
    target.write_text("keep")

    def fail(*args):
        raise PermissionError("file locked")

    monkeypatch.setattr(prices.os, "replace", fail)
    with pytest.raises(PermissionError):
        prices.save_report(target, "new")
    assert target.read_text() == "keep" and list(tmp_path.iterdir()) == [target]


def test_bad_second_file_rolls_back_the_import(tmp_path):
    good = tmp_path / "first.csv"
    bad = tmp_path / "second.csv"
    good.write_text("item,date,price\nitem,2000-01-01,12\n", encoding="utf-8")
    bad.write_text("unexpected\n0\n", encoding="utf-8")
    db = sqlite3.connect(":memory:")
    with pytest.raises(ValueError):
        load(db, [good, bad])
    assert not db.execute("select * from quotes").fetchall()
    db.close()
