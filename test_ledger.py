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


def test_csv_line_numbers(tmp_path):
    csv = tmp_path / "list.CSV"
    csv.write_text('item,date,price' + '\n"船\n票",2024-01-01,5\nA,2024-01-02,1,2', "utf-8-sig")
    data = l.load(csv)
    assert data.lines == {("船 票", date(2024, 1, 1)): 3}
    assert data.issues == [{"record": 4, "kind": "row"}]


def test_headers(tmp_path):
    csv = tmp_path / "empty.csv"
    for header in ("", "item,price", "item,date,price,date"):
        csv.write_text(header, "utf8")
        with pytest.raises(ValueError, match="表头"):
            l.load(csv)
    csv.write_text("item,date,price", "utf8")
    assert l.audit(l.load(csv))["items"] == []


def test_json_precision(tmp_path):
    path = tmp_path / "values.json"
    path.write_text('[null,{"item":"A","date":"2022-12-01","price":123456789012345.123456}]', "utf8")
    data = l.load(path)
    assert list(data.quotes.values()) == [Decimal("123456789012345.123456")]
    assert data.issues == [{"record": 1, "kind": "row"}]


def test_wrong_envelope(tmp_path):
    path = tmp_path / "values.json"
    path.write_text('{"quotes": []}', "utf8")
    with pytest.raises(ValueError, match="数组"):
        l.load(path)
    with pytest.raises(ValueError, match="CSV"):
        l.load(tmp_path / "x.bin")


def test_last_valid_wins():
    data = l.Ledger()
    for i, value in enumerate(("2", "2.0", "", "3", None), 1):
        data.accept(i, {"date": "2024-02-01", "item": "Ａ", "price": value})
    assert list(data.quotes.values()) == [3]
    assert [e.get("previous") for e in data.issues] == [1, None, 2, None]
    assert l.audit(data)["kinds"] == {"duplicate": 1, "conflict": 1, "price": 2}


def test_missing_days():
    data = l.Ledger()
    for i, (item, day) in enumerate([("A", "2024-01-02"), ("B", "2023-12-31"), ("A", "2023-12-30")]):
        data.accept(i, {"item": item, "date": day, "price": 2})
    a, b = l.audit(data)["items"]
    assert a["gaps"] == [{"first": "2023-12-31", "last": "2024-01-01", "days": 2}]
    assert b["gaps"] == []


def test_sample():
    result = l.audit(l.load(SAMPLE))
    assert result["valid"] == 240
    assert [x["record"] for x in result["issues"]] == [242, 243, 244]
    assert all(not x["gaps"] for x in result["items"])


def test_reconcile():
    d = date(2023, 5, 6)
    one = l.Ledger({(c, d): Decimal(v) for c, v in zip("ABC", ("1", "2", "3"))})
    two = l.Ledger({(c, d): Decimal(v) for c, v in zip("BCD", ("4", "3.0", "2"))})
    changes = l.reconcile(one, two)
    assert [x["kind"] for x in changes] == ["removed", "changed", "added"]
    assert changes[1]["before"] == "2" and changes[1]["after"] == "4"
    assert [x["kind"] for x in l.reconcile(two, one)] == ["added", "changed", "removed"]


def test_compare_cli(tmp_path, capsys):
    old = tmp_path / "old.csv"
    old.write_text("date,item,price\n2024-01-01,A,2\n", "utf8")
    l.main([str(SAMPLE), "--against", str(old)])
    result = json.loads(capsys.readouterr().out)
    assert len(result["changes"]) == 241 and result["previous_issues"] == 0
    assert list(tmp_path.iterdir()) == [old]
