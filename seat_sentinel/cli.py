"""CLI: a seats CSV in, one savings register + reclaim pack per firm out.

    python -m seat_sentinel seats.csv --out ./out
    python -m seat_sentinel seats.csv --out ./out --today 2026-11-24

--today fixes the reference date for the renewal countdown
(default: the real current date). Local only — nothing is sent
anywhere.
"""

from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path

from .analyze import analyze_firm
from .model import load_seats
from .report import write_outputs


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="seat_sentinel")
    ap.add_argument("seats_csv", help="CSV of seats (see README for format)")
    ap.add_argument("--out", default="seat-sentinel-out",
                    help="output directory for registers and packs")
    ap.add_argument("--today", default=None,
                    help="reference date YYYY-MM-DD (default: today)")
    args = ap.parse_args(argv)

    if args.today:
        try:
            today = date.fromisoformat(args.today)
        except ValueError:
            print(f"invalid --today date: {args.today}", file=sys.stderr)
            return 2
    else:
        today = date.today()

    try:
        seats = load_seats(Path(args.seats_csv))
    except (OSError, ValueError) as exc:
        print(f"cannot read seats: {exc}", file=sys.stderr)
        return 2
    if not seats:
        print("no seats in input", file=sys.stderr)
        return 2

    by_firm: dict[str, list] = {}
    for seat in seats:
        by_firm.setdefault(seat.firm, []).append(seat)

    out_dir = Path(args.out)
    for firm, firm_seats in sorted(by_firm.items()):
        report = analyze_firm(firm, firm_seats, today)
        write_outputs(report, out_dir, today)
        print(f"{firm}: {len(firm_seats)} seat(s) watched, "
              f"{len(report.flagged_seats())} flagged, "
              f"${report.reclaimable_monthly():,.2f}/month reclaimable "
              f"-> {out_dir}")
    return 0
