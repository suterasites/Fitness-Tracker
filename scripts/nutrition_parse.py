"""
Parse logs/nutrition.md into data/nutrition/diary.sqlite.

The markdown file is the source of truth — the DB is regenerated from it each run
so corrections in the MD flow through cleanly. Rows without a kcal value are skipped.

Usage:
    python scripts/nutrition_parse.py            # parse + write DB, print summary
    python scripts/nutrition_parse.py --show 14  # also print last 14 days table
"""

import argparse
import re
import sqlite3
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOG_FILE = ROOT / "logs" / "nutrition.md"
DATA_DIR = ROOT / "data" / "nutrition"
DB_FILE = DATA_DIR / "diary.sqlite"

DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def parse_markdown(text):
    rows = []
    for lineno, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line.startswith("|") or not line.endswith("|"):
            continue
        cells = [c.strip() for c in line.strip("|").split("|")]
        if not cells or not DATE_RE.match(cells[0]):
            continue
        if len(cells) < 5:
            print(f"  line {lineno}: skipping, need 5+ columns (got {len(cells)})")
            continue
        try:
            d = datetime.strptime(cells[0], "%Y-%m-%d").date()
        except ValueError:
            continue

        def num(s):
            s = s.strip()
            if not s:
                return None
            try:
                return float(s.replace(",", ""))
            except ValueError:
                print(f"  line {lineno}: could not parse number {s!r}")
                return None

        kcal = num(cells[1])
        if kcal is None:
            continue
        rows.append({
            "date": d,
            "calories": kcal,
            "protein": num(cells[2]),
            "carbs": num(cells[3]),
            "fat": num(cells[4]),
            "notes": cells[5] if len(cells) > 5 else "",
        })
    return rows


def write_db(rows):
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_FILE)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS diary (
            date TEXT PRIMARY KEY,
            calories REAL,
            protein REAL,
            carbs REAL,
            fat REAL,
            notes TEXT,
            synced_at TEXT
        )
    """)
    conn.execute("DELETE FROM diary")
    now = datetime.now().isoformat(timespec="seconds")
    conn.executemany(
        "INSERT INTO diary VALUES (?,?,?,?,?,?,?)",
        [(r["date"].isoformat(), r["calories"], r["protein"], r["carbs"],
          r["fat"], r["notes"], now) for r in rows],
    )
    conn.commit()
    conn.close()


def summary(rows, last_n=None):
    if not rows:
        print("No logged days yet. Fill in logs/nutrition.md and re-run.")
        return
    rows_sorted = sorted(rows, key=lambda r: r["date"])
    if last_n:
        rows_sorted = rows_sorted[-last_n:]

    print(f"\nLogged days: {len(rows_sorted)}  "
          f"({rows_sorted[0]['date']} -> {rows_sorted[-1]['date']})")

    kcal_vals = [r["calories"] for r in rows_sorted]
    prot_vals = [r["protein"] for r in rows_sorted if r["protein"] is not None]
    print(f"Mean kcal:    {sum(kcal_vals)/len(kcal_vals):.0f}")
    if prot_vals:
        print(f"Mean protein: {sum(prot_vals)/len(prot_vals):.0f} g")

    print(f"\n{'Date':<12}{'kcal':>6}{'P':>6}{'C':>6}{'F':>6}  Notes")
    for r in rows_sorted:
        p = f"{r['protein']:.0f}" if r["protein"] is not None else "-"
        c = f"{r['carbs']:.0f}" if r["carbs"] is not None else "-"
        f = f"{r['fat']:.0f}" if r["fat"] is not None else "-"
        print(f"{r['date'].isoformat():<12}{r['calories']:>6.0f}{p:>6}{c:>6}{f:>6}  {r['notes']}")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--show", type=int, default=0,
                   help="Also print the last N days after parsing")
    args = p.parse_args()

    if not LOG_FILE.exists():
        sys.exit(f"Missing {LOG_FILE}. Create it first (see README).")

    rows = parse_markdown(LOG_FILE.read_text(encoding="utf-8"))
    write_db(rows)
    print(f"Parsed {len(rows)} day(s) -> {DB_FILE}")

    if args.show:
        summary(rows, last_n=args.show)
    elif rows:
        summary(rows, last_n=7)


if __name__ == "__main__":
    main()
