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


def csv_rows(path: Path):
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        rows = csv.DictReader(stream, strict=True)
        names = rows.fieldnames or []
        if len(names) != len(set(names)) or not {"item", "date", "price"}.issubset(names):
            raise ValueError("CSV 表头缺列或有重名")
        for row in rows:
            yield rows.line_num, row


def records(path: Path):
    if path.suffix.lower() == ".csv":
        yield from csv_rows(path)
        return
    if path.suffix.lower() != ".json":
        raise ValueError("只接受 CSV 或 JSON")
    data = json.loads(path.read_text("utf-8-sig"), parse_float=Decimal)
    if not isinstance(data, list):
        raise ValueError("JSON 顶层应为数组")
    yield from enumerate(data, 1)


def extract(row: object) -> tuple[tuple[str, date], Decimal]:
    if not isinstance(row, dict) or None in row:
        raise ValueError("row")
    return (label(row.get("item")), day(row.get("date"))), amount(row.get("price"))


@dataclass
class Ledger:
    quotes: dict[tuple[str, date], Decimal] = field(default_factory=dict)
    lines: dict[tuple[str, date], int] = field(default_factory=dict)
    issues: list[dict] = field(default_factory=list)

    def accept(self, n: int, row: object) -> None:
        try:
            key, price = extract(row)
        except ValueError as err:
            self.issues.append({"record": n, "kind": str(err)})
            return
        if key in self.quotes:
            kind = "duplicate" if price == self.quotes[key] else "conflict"
            self.issues.append({"record": n, "previous": self.lines[key], "kind": kind})
        self.quotes[key], self.lines[key] = price, n


def load(path: Path) -> Ledger:
    ledger = Ledger()
    for n, row in records(path):
        ledger.accept(n, row)
    return ledger


def series(ledger: Ledger) -> dict[str, list[tuple[date, Decimal]]]:
    groups = defaultdict(list)
    for (item, when), value in sorted(ledger.quotes.items()):
        groups[item].append((when, value))
    return dict(groups)


def gaps(entries: list[tuple[date, Decimal]]) -> list[dict]:
    result = []
    for (left, _), (right, _) in zip(entries, entries[1:]):
        count = (right - left).days - 1
        if count > 0:
            result.append({
                "first": str(left + timedelta(days=1)),
                "last": str(right - timedelta(days=1)),
                "days": count,
            })
    return result


def audit(ledger: Ledger) -> dict:
    items = []
    for item, values in series(ledger).items():
        items.append({
            "item": item,
            "rows": len(values),
            "from": str(values[0][0]),
            "to": str(values[-1][0]),
            "gaps": gaps(values),
        })
    return {
        "valid": len(ledger.quotes),
        "kinds": dict(Counter(i["kind"] for i in ledger.issues)),
        "issues": ledger.issues,
        "items": items,
    }


def reconcile(before: Ledger, after: Ledger) -> list[dict]:
    changes = []
    for key in sorted(before.quotes.keys() | after.quotes.keys()):
        a, b = before.quotes.get(key), after.quotes.get(key)
        if a == b:
            continue
        kind = "added" if a is None else "removed" if b is None else "changed"
        changes.append({
            "item": key[0],
            "day": str(key[1]),
            "kind": kind,
            "before": display(a) if a is not None else None,
            "after": display(b) if b is not None else None,
        })
    return changes


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    parser.add_argument("--against", type=Path, help="较早的导出")
    args = parser.parse_args(argv)
    try:
        latest = load(args.file)
        result = audit(latest)
        if args.against is not None:
            previous = load(args.against)
            result["previous_issues"] = len(previous.issues)
            result["changes"] = reconcile(previous, latest)
    except (OSError, ValueError, csv.Error) as error:
        parser.error(str(error))
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
