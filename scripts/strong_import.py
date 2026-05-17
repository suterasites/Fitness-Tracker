"""
Parse a Strong app CSV export into a structured JSON and a human-readable
markdown log.

Usage:
    python scripts/strong_import.py                       # uses data/gym/strong_export.csv
    python scripts/strong_import.py path/to/export.csv

Strong CSV columns (typical):
    Date, Workout Name, Duration, Exercise Name, Set Order,
    Weight, Reps, Distance, Seconds, Notes, Workout Notes, RPE
"""

import csv
import json
import sys
from collections import defaultdict
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CSV = ROOT / "data" / "gym" / "strong_export.csv"
SESSIONS_JSON = ROOT / "data" / "gym" / "sessions.json"
SESSIONS_MD = ROOT / "data" / "gym" / "sessions.md"


def parse_float(v):
    if v is None or v == "":
        return None
    try:
        return float(v)
    except ValueError:
        return None


def load_rows(csv_path):
    with open(csv_path, "r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        return [r for r in reader]


def group_into_sessions(rows):
    """Group rows by (date, workout name) into sessions containing exercises->sets."""
    sessions = defaultdict(lambda: {"date": None, "name": None, "duration": None,
                                    "notes": "", "exercises": defaultdict(list)})

    for r in rows:
        date_raw = r.get("Date") or r.get("date") or ""
        workout = r.get("Workout Name") or r.get("workout_name") or "Workout"
        key = (date_raw, workout)
        s = sessions[key]
        s["date"] = date_raw
        s["name"] = workout
        s["duration"] = r.get("Duration") or s["duration"]
        if r.get("Workout Notes"):
            s["notes"] = r["Workout Notes"]

        exercise = r.get("Exercise Name") or "Unknown"
        set_entry = {
            "set_order": r.get("Set Order"),
            "weight_kg": parse_float(r.get("Weight")),
            "reps": parse_float(r.get("Reps")),
            "distance": parse_float(r.get("Distance")),
            "seconds": parse_float(r.get("Seconds")),
            "rpe": parse_float(r.get("RPE")),
            "notes": r.get("Notes", ""),
        }
        s["exercises"][exercise].append(set_entry)

    out = []
    for (date_raw, _), s in sessions.items():
        try:
            dt = datetime.fromisoformat(date_raw.replace(" ", "T"))
            iso = dt.isoformat()
        except ValueError:
            iso = date_raw
        out.append({
            "date": iso,
            "name": s["name"],
            "duration": s["duration"],
            "notes": s["notes"],
            "exercises": {ex: sets for ex, sets in s["exercises"].items()},
        })
    out.sort(key=lambda x: x["date"], reverse=True)
    return out


def estimate_1rm(weight, reps):
    """Epley formula, capped at reps<=15."""
    if weight is None or reps is None or reps <= 0 or reps > 15:
        return None
    return round(weight * (1 + reps / 30.0), 1)


def session_top_set(sets):
    best = None
    for s in sets:
        e1rm = estimate_1rm(s["weight_kg"], s["reps"])
        if e1rm is not None and (best is None or e1rm > best["e1rm"]):
            best = {"weight": s["weight_kg"], "reps": s["reps"], "e1rm": e1rm, "rpe": s["rpe"]}
    return best


def write_markdown(sessions, path):
    lines = ["# Gym Sessions Log", "", f"_Auto-generated from Strong export. {len(sessions)} sessions._", ""]
    for s in sessions:
        lines.append(f"## {s['date']} — {s['name']}")
        if s.get("duration"):
            lines.append(f"_Duration: {s['duration']}_")
        if s.get("notes"):
            lines.append(f"> {s['notes']}")
        lines.append("")
        for ex, sets in s["exercises"].items():
            top = session_top_set(sets)
            top_str = f" (top e1RM ~{top['e1rm']}kg)" if top else ""
            lines.append(f"**{ex}**{top_str}")
            for st in sets:
                parts = []
                if st["weight_kg"] is not None and st["reps"] is not None:
                    parts.append(f"{st['weight_kg']}kg x {int(st['reps']) if st['reps'] == int(st['reps']) else st['reps']}")
                elif st["reps"] is not None:
                    parts.append(f"BW x {int(st['reps'])}")
                if st["distance"]:
                    parts.append(f"{st['distance']}")
                if st["seconds"]:
                    parts.append(f"{st['seconds']}s")
                if st["rpe"]:
                    parts.append(f"@RPE{st['rpe']}")
                if st["notes"]:
                    parts.append(f"({st['notes']})")
                lines.append(f"- {'  '.join(parts)}")
            lines.append("")
        lines.append("---")
        lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


def main():
    csv_path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_CSV
    if not csv_path.exists():
        sys.exit(f"CSV not found: {csv_path}\nExport from Strong > Settings > Export Data and place at {DEFAULT_CSV}")

    SESSIONS_JSON.parent.mkdir(parents=True, exist_ok=True)
    rows = load_rows(csv_path)
    sessions = group_into_sessions(rows)

    SESSIONS_JSON.write_text(json.dumps(sessions, indent=2), encoding="utf-8")
    write_markdown(sessions, SESSIONS_MD)

    print(f"Parsed {len(rows)} rows into {len(sessions)} sessions.")
    print(f"  JSON: {SESSIONS_JSON}")
    print(f"  MD:   {SESSIONS_MD}")


if __name__ == "__main__":
    main()
