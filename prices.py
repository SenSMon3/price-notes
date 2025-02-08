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


def read(path):
    path = Path(path)
    if path.suffix.lower() == ".json":
        df = pd.DataFrame(json.loads(path.read_text("utf-8-sig")))
    else:
        df = pd.read_csv(path, encoding="utf-8-sig", dtype=str)
    columns = ["date", "item", "price"]
    if not set(columns) <= set(df):
        raise ValueError("需要 date, item, price 三列")
    data = df[columns].copy()
    data["date"] = pd.to_datetime(
        data.date, errors="coerce", format="%Y-%m-%d"
    ).dt.strftime("%Y-%m-%d")
    data["item"] = (
        data.item.astype("string")
        .str.normalize("NFKC")
        .str.split()
        .str.join(" ")
        .str.strip()
    )
    data["price"] = pd.to_numeric(data.price, errors="coerce")
    valid = data.dropna()
    valid = valid[(valid.item != "") & (valid.price > 0) & (valid.price < float("inf"))]
    clean = valid.drop_duplicates(["date", "item"], keep="last")
    print(
        f"输入 {len(data)} 行 | 无效 {len(data) - len(valid)} | 重复 {len(valid) - len(clean)} | 有效 {len(clean)}"
    )
    if clean.empty:
        raise ValueError("没有可用报价")
    return clean


def load(db, files):
    with db:
        db.execute(
            "CREATE TABLE IF NOT EXISTS quotes(day TEXT,item TEXT,price REAL,PRIMARY KEY(day,item))"
        )
        for p in files:
            rows = read(p)
            db.executemany(
                "INSERT OR REPLACE INTO quotes VALUES(?,?,?)",
                rows.itertuples(index=False, name=None),
            )
    return pd.read_sql(
        "SELECT * FROM quotes ORDER BY item,day", db, parse_dates=["day"]
    )


def summarize(df, limits):
    result = []
    for item, g in df.groupby("item"):
        p = g.set_index("day").price
        now = p.index[-1]
        v = float(p.iloc[-1])

        def diff(days):
            before = p.get(now - pd.Timedelta(days=days))
            return None if before is None else round((v / float(before) - 1) * 100, 2)

        data = dict(
            item=item,
            x=p.index.strftime("%Y-%m-%d").tolist(),
            y=p.tolist(),
            ma=p.rolling("7D").mean().round(3).tolist(),
            last=v,
            week=diff(7),
            month=diff(30),
            low=float(p.min()),
            high=float(p.max()),
            threshold=limits.get(item),
        )
        data["alert"] = item in limits and v <= limits[item]
        result.append(data)
    return result


def make_page(items, sample):
    raw = json.dumps(items, ensure_ascii=False, allow_nan=False).replace("<", r"\u003c")
    template = TEMPLATE.read_text("utf8")
    return (
        template.replace(
            "SOURCE_TAG", "虚构样例  /  离线数据" if sample else "本地数据  /  离线报告"
        )
        .replace("PLOTLY_LIB", get_plotlyjs())
        .replace("QUOTE_DATA", raw)
    )
