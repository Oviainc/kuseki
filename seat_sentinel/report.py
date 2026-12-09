"""Outputs: the dated savings register (Markdown + JSON) and the
reclaim pack draft (Markdown, EN with an FR section) for one firm.

Every number in these files comes from the input CSV or from the
flag logic in analyze.py. A value the input does not contain is
rendered as "unknown" — never filled in.
"""

from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path

from .analyze import FirmReport, Flag

FLAG_LABELS = {
    "idle_30": "Idle 30–59 days",
    "idle_60": "Idle 60–89 days",
    "idle_90": "Idle 90+ days",
    "wrong_tier": "Wrong tier (free-tier use on a paid tier)",
    "leaver": "Leaver seat never reclaimed",
    "duplicate": "Duplicate tool for the same holder",
}
FLAG_ORDER = ["leaver", "idle_90", "idle_60", "idle_30",
              "wrong_tier", "duplicate"]
ACTION_LABELS = {
    "leaver": "RECLAIM",
    "idle_90": "RECLAIM",
    "idle_60": "RECLAIM",
    "idle_30": "REVIEW THEN RECLAIM",
    "wrong_tier": "DOWNGRADE TO FREE TIER",
    "duplicate": "REMOVE DUPLICATE",
}


def slugify(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return slug or "firm"


def _money(value: float | None) -> str:
    return f"${value:,.2f}" if value is not None else "unknown"


def _seat_line(flag: Flag) -> str:
    s = flag.seat
    return (f"{s.seat_holder} — {s.vendor} {s.product} ({s.tier}) — "
            f"{flag.detail} — {_money(flag.reclaimable)}/month")


def register_dict(report: FirmReport, run_date: date) -> dict:
    by_kind = {}
    for kind in FLAG_ORDER:
        flags = report.flags_of(kind)
        if flags:
            by_kind[kind] = {
                "seats": len({id(f.seat) for f in flags}),
                "reclaimable_monthly": round(
                    sum(f.reclaimable for f in flags
                        if f.reclaimable is not None), 2),
            }
    monthly = report.reclaimable_monthly()
    return {
        "firm": report.firm,
        "register_date": run_date.isoformat(),
        "seats_watched": len(report.seats),
        "seats_flagged": len(report.flagged_seats()),
        "flags_by_type": by_kind,
        "reclaimable_monthly": monthly,
        "reclaimable_annual": round(monthly * 12, 2),
        "flagged_seats_unknown_cost": report.unknown_cost_flagged(),
        "flags": [
            {"kind": f.kind, "seat_holder": f.seat.seat_holder,
             "vendor": f.seat.vendor, "product": f.seat.product,
             "tier": f.seat.tier, "detail": f.detail,
             "reclaimable_monthly": f.reclaimable}
            for f in report.flags
        ],
        "renewals": [
            {"vendor": r.vendor, "product": r.product,
             "renewal_date": r.renewal_date.isoformat(),
             "days_left": r.days_left, "seats": r.seats,
             "flagged_seats": r.flagged_seats,
             "reclaimable_attached": r.reclaimable_attached}
            for r in report.renewals
        ],
    }


def register_markdown(report: FirmReport, run_date: date) -> str:
    data = register_dict(report, run_date)
    lines = [
        f"# Savings register — {report.firm}",
        f"Dated: {run_date.isoformat()} · Seats watched: "
        f"{data['seats_watched']} · Seats flagged: {data['seats_flagged']}",
        "",
        "## Summary",
        f"- Reclaimable if every action is approved: "
        f"**{_money(data['reclaimable_monthly'])}/month "
        f"({_money(data['reclaimable_annual'])}/year)**",
    ]
    if data["flagged_seats_unknown_cost"]:
        lines.append(
            f"- {data['flagged_seats_unknown_cost']} flagged seat(s) have "
            f"no cost in the input and are excluded from the totals.")
    lines += ["", "## Flags by type",
              "| Type | Seats | Reclaimable / month |",
              "|---|---|---|"]
    for kind in FLAG_ORDER:
        if kind in data["flags_by_type"]:
            row = data["flags_by_type"][kind]
            lines.append(f"| {FLAG_LABELS[kind]} | {row['seats']} | "
                         f"{_money(row['reclaimable_monthly'])} |")
    lines += ["", "## Flagged seats"]
    for kind in FLAG_ORDER:
        flags = report.flags_of(kind)
        if not flags:
            continue
        lines.append(f"### {FLAG_LABELS[kind]}")
        lines += [f"- {_seat_line(f)}" for f in flags]
    if report.renewals:
        lines += ["", "## Renewal countdown",
                  "| Contract | Renews | In | Seats | Flagged | "
                  "Reclaimable attached |",
                  "|---|---|---|---|---|---|"]
        for r in report.renewals:
            lines.append(
                f"| {r.vendor} {r.product} | {r.renewal_date.isoformat()} "
                f"| {r.days_left} days | {r.seats} | {r.flagged_seats} | "
                f"{_money(r.reclaimable_attached)}/month |")
    lines += ["",
              "Register rule: a seat carrying several flags is counted "
              "once in the totals. Amounts are the firm's own per-seat "
              "costs as given in the input; nothing here is estimated."]
    return "\n".join(lines) + "\n"


def _pack_actions(report: FirmReport) -> list[tuple[str, Flag]]:
    """One action per flagged seat: the strongest flag wins
    (leaver > idle_90 > idle_60 > wrong_tier > duplicate > idle_30)."""
    priority = {kind: i for i, kind in enumerate(
        ["leaver", "idle_90", "idle_60", "wrong_tier", "duplicate",
         "idle_30"])}
    best: dict[int, Flag] = {}
    for flag in report.flags:
        key = id(flag.seat)
        if key not in best or priority[flag.kind] < priority[best[key].kind]:
            best[key] = flag
    return sorted(
        ((ACTION_LABELS[f.kind], f) for f in best.values()),
        key=lambda pair: (pair[1].seat.vendor, pair[1].seat.product,
                          pair[1].seat.seat_holder))


def reclaim_pack_markdown(report: FirmReport, run_date: date) -> str:
    actions = _pack_actions(report)
    monthly = report.reclaimable_monthly()
    lines = [
        f"# Reclaim pack (draft) — {report.firm}",
        f"Dated: {run_date.isoformat()} · Internal draft for one-tap "
        f"approval · Total if all actions are approved: "
        f"{_money(monthly)}/month",
        "",
        "Each line is one action in a vendor-neutral format. Tick the "
        "box to approve; the purchasing and staffing decisions stay "
        "with the firm.",
        "",
    ]
    for action, flag in actions:
        s = flag.seat
        lines.append(
            f"- [ ] **{action}** — {s.seat_holder} — "
            f"{s.vendor} {s.product} ({s.tier}) — "
            f"saves {_money(flag.reclaimable)}/month — {flag.detail}")
    if not actions:
        lines.append("- No actions: no seat was flagged in this run.")
    lines += [
        "",
        "---",
        "",
        "## Section en français — brouillon interne",
        "",
        f"Registre d'économies pour {report.firm}, en date du "
        f"{run_date.isoformat()}. Chaque ligne ci-dessus est une "
        f"action proposée : récupérer un siège inutilisé, rétrograder "
        f"un siège au palier gratuit, ou retirer un outil en double. "
        f"Total si toutes les actions sont approuvées : "
        f"{_money(monthly)} par mois. Les décisions d'achat et de "
        f"personnel restent à l'entreprise; ce document est un "
        f"brouillon interne, rien n'a été envoyé.",
    ]
    return "\n".join(lines) + "\n"


def write_outputs(report: FirmReport, out_dir: Path,
                  run_date: date) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    slug = slugify(report.firm)
    stamp = run_date.isoformat()
    paths = []
    md = out_dir / f"register-{slug}-{stamp}.md"
    md.write_text(register_markdown(report, run_date), encoding="utf-8")
    paths.append(md)
    js = out_dir / f"register-{slug}-{stamp}.json"
    js.write_text(json.dumps(register_dict(report, run_date), indent=2,
                             ensure_ascii=False), encoding="utf-8")
    paths.append(js)
    pack = out_dir / f"reclaim-pack-{slug}-{stamp}.md"
    pack.write_text(reclaim_pack_markdown(report, run_date),
                    encoding="utf-8")
    paths.append(pack)
    return paths
