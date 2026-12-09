# Kuseki — Sièges Dormants

![Kuseki](docs/banner.svg)

A SaaS seat-waste sentinel for mid-size employers (IDEA #31
in the OVIA income-ideas programme). Firms pay per seat, every month,
for software whose seats were assigned once and never looked at
again. Kuseki reads a firm's seat list, flags the waste seat
by seat against actual use, and produces the two artifacts a firm
needs at a quarterly software review: a **dated savings register** and
a **reclaim pack draft** ready for one-tap approval.

Pure Python standard library. Local only — CSV in, files out,
nothing is sent anywhere.

## What it flags

| Flag | Rule |
|---|---|
| Idle 30 / 60 / 90 | No sign-in for 30+, 60+, 90+ days (one flag per seat, highest band) |
| Wrong tier | Paid-tier seat whose used features are entirely covered by the product's free tier |
| Leaver | Seat holder marked `left`, seat still on the bill |
| Duplicate | Same holder, two or more different products in the same category |

The free-tier feature set is derived from the input itself — the
`tier_features` of the firm's free-tier rows for that product. If a
product has no free-tier row in the input, wrong-tier is never
guessed for it. Duplicate detection needs the optional `category`
column; without it, duplicates are never guessed either.

Dollar rule: a flag's reclaimable amount is the seat's own monthly
cost from the input. A seat carrying several flags is counted **once**
in the firm total — flags overlap, dollars do not double-count.

## Input format

CSV with a header row. Required columns:

```
firm, vendor, product, tier, seat_holder, last_sign_in_days_ago,
features_used, tier_features, monthly_cost_per_seat,
contract_renewal_date, status
```

Optional: `category` (the job the tool does — `chat`, `design`,
`crm`, …) enables duplicate detection.

- `features_used` / `tier_features`: semicolon-separated lists in
  the cell, e.g. `messaging; huddles`.
- `last_sign_in_days_ago`: integer days since the seat last signed
  in. Blank = unknown, and the seat gets no idle flag.
- `monthly_cost_per_seat`: the firm's own per-seat cost. Blank =
  the seat is still flagged, but excluded from every dollar total.
- `contract_renewal_date`: `YYYY-MM-DD`. Blank = no renewal entry.
- `status`: `active` or `left`; anything else is treated as unknown.

**No-invention rule:** a field the CSV leaves blank stays unknown
in every output. Nothing is estimated, assumed, or filled in.

See `samples/seats-sample.csv` — two fictional firms, 42 seats,
every flag type represented, a few fields deliberately blank.

## Run

```bash
python -m seat_sentinel samples/seats-sample.csv --out out
python -m seat_sentinel seats.csv --out out --today 2026-11-24
```

`--today` fixes the reference date for the renewal countdown
(default: the real current date).

Per firm, three files land in the output directory:

- `register-<firm>-<date>.md` — the dated savings register: seats
  watched, flags by type, reclaimable dollars, renewal countdown
  with the reclaimable total attached to each contract.
- `register-<firm>-<date>.json` — the same register, structured.
- `reclaim-pack-<firm>-<date>.md` — one approval line per flagged
  seat (RECLAIM / DOWNGRADE TO FREE TIER / REMOVE DUPLICATE) in a
  vendor-neutral format, EN with an FR section. Internal draft;
  the dollar figures are the firm's own input costs.

## Tests

```bash
python -m pytest tests/ -q
```

Covers each flag type, the band thresholds, the deduped dollar
math, the renewal countdown, and the no-invention rule.

## Honest limits

- **Prototype.** CSV input only — no live vendor admin APIs yet.
  The production build spec (IDEAS.md #31) scopes Go connectors
  against two vendor admin sources first; this prototype proves
  the flag logic, the register, and the pack on exported data.
- Sign-in and feature data are only as good as the export that
  produced the CSV; the sentinel reads, it does not verify.
- A 30-day idle flag is a prompt to review, not proof a seat is
  unused forever (seasonal staff, parental leave) — that is why
  the pack separates REVIEW THEN RECLAIM from RECLAIM, and why
  every action waits for a human tick.
- Purchasing, vendor, and staffing decisions stay with the firm,
  never with the machine.
