import json
from datetime import date, timedelta
from decimal import Decimal as D
from pathlib import Path

import pytest

import periods as p


SAMPLE = Path(__file__).parent / "examples" / "quotes.csv"


def rows(*amounts):
    return [
        (date(2024, 2, 26) + timedelta(days=i), D(v))
        for i, v in enumerate(amounts)
        if v is not None
    ]


def test_clip():
    values = rows(1, 2, 3)
    day = values[1][0]
    assert p.clip(values, day, day) == [values[1]]
    assert p.clip(values, day) == values[1:]
    assert p.clip(values, end=day) == values[:2]
    with pytest.raises(ValueError):
        p.clip([], values[-1][0], day)


def test_iso_week():
    d = date(2021, 1, 1)
    assert p.key(d, "week") == "2020-W53"
    assert p.key(d, "month") == "2021-01"
    assert p.key(date(2021, 1, 4), "week") == "2021-W01"


def test_capacity():
    assert p.capacity(date(2024, 2, 1), "month") == 29
    assert p.capacity(date(2023, 2, 1), "month") == 28
    assert p.capacity(date.max, "month") == 31
    assert p.capacity(date.max, "week") == 7


def test_linear_percentile():
    v = [D(5), D(2)]
    assert p.quantile(v, D("0.25")) == D("2.75")
    assert p.quantile(v, D(1)) == 5
    assert p.quantile(v[:1], D("0.5")) == 5
    assert v == [5, 2]
    with pytest.raises(ValueError):
        p.quantile([], D(1))
    with pytest.raises(ValueError):
        p.quantile(v, D("1.01"))


def test_month():
    a, b = p.rollup(rows(3, 2, 4, 1, 5), "month")
    assert (a["first"], a["last"], a["low"], a["high"]) == ("3", "1", "1", "4")
    assert a["median"] == "2.5"
    assert (b["days"], b["first"]) == (1, "5")


def test_empty_week():
    values = rows(1, *([None] * 14), 2)
    assert [x["period"] for x in p.rollup(values, "week")] == ["2024-W09", "2024-W11"]
    assert p.rollup([], "week") == []


def test_window():
    seq = rows(10, None, 30, 40, None, None, 70)
    for days in (1, 2, 4, 30):
        for d, price, prior in p.history(seq, days):
            assert prior == [v for when, v in seq if 0 < (d - when).days <= days]


def test_flat_history():
    assert p.deviation(D(5), [D(5)] * 3, 4) is None
    drop = p.deviation(D(4), [D(5)] * 3, 4)
    assert drop["mad"] == "0" and drop["direction"] == "down"


def test_jump_boundary():
    prior = [D(1), D(2), D(3)]
    assert p.deviation(D(6), prior, 4) is None
    assert p.deviation(D(7), prior, 4)["direction"] == "up"


def test_sparse_history():
    v = rows(1, None, 1, None, 3)
    assert p.jumps(v, 4, 3) == []
    assert p.jumps(v, 4, 2)[0]["observations"] == 2
    assert p.jumps(v, 3, 2) == []


def test_bad_limits():
    for days, minimum, factor in ((5, 8, 2), (367, 4, 2), (2, 1, 3), (5, 5, 0)):
        with pytest.raises(ValueError):
            p.jumps([], days, minimum, factor)


def test_plateaus():
    data = rows(2, 2, None, 2, 2, 2, 4, 4, 4)
    blocks = p.plateaus(data)
    assert [(x["days"], x["value"]) for x in blocks] == [(3, "2"), (3, "4")]
    assert blocks[0]["from"] == "2024-02-29"


def test_cli(capsys):
    p.main([str(SAMPLE), "--unit", "month", "--start", "2026-04-01"])
    r = json.loads(capsys.readouterr().out)
    assert r["issues"] == 3 and len(r["items"]) == 4
    for item in r["items"].values():
        assert len(item["periods"]) == 1
        assert item["periods"][0]["days"] == 29
