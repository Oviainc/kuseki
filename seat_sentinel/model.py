"""Seat records: CSV rows in, typed Seat objects out. Pure stdlib.

Expected columns (header row required):

    firm, vendor, product, tier, seat_holder, last_sign_in_days_ago,
    features_used, tier_features, monthly_cost_per_seat,
    contract_renewal_date, status

One optional column is honoured when present:

    category — the job the tool does (e.g. "chat", "design", "crm").
    Duplicate detection needs it; without it, duplicates are never
    guessed and never flagged.

`features_used` and `tier_features` are semicolon-separated lists
inside the cell (e.g. "messaging; file-sharing; huddles").

No-invention rule, same discipline as the receipt digitizer: a field
the CSV leaves blank stays None / empty on the record. Analysis never
fills a gap with an assumed value.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

REQUIRED_COLUMNS = [
    "firm", "vendor", "product", "tier", "seat_holder",
    "last_sign_in_days_ago", "features_used", "tier_features",
    "monthly_cost_per_seat", "contract_renewal_date", "status",
]


def _clean(value: str | None) -> str:
    return (value or "").strip()


def _int_or_none(value: str | None) -> int | None:
    raw = _clean(value)
    if not raw:
        return None
    try:
        return int(float(raw))
    except ValueError:
        return None


def _money_or_none(value: str | None) -> float | None:
    raw = _clean(value).replace("$", "").replace(",", "")
    if not raw:
        return None
    try:
        return round(float(raw), 2)
    except ValueError:
        return None


def _date_or_none(value: str | None) -> date | None:
    raw = _clean(value)
    if not raw:
        return None
    try:
        return date.fromisoformat(raw)
    except ValueError:
        return None


def _feature_set(value: str | None) -> frozenset[str]:
    parts = [_clean(p).lower() for p in _clean(value).split(";")]
    return frozenset(p for p in parts if p)


@dataclass
class Seat:
    firm: str
    vendor: str
    product: str
    tier: str
    seat_holder: str
    last_sign_in_days_ago: int | None = None
    features_used: frozenset[str] = field(default_factory=frozenset)
    tier_features: frozenset[str] = field(default_factory=frozenset)
    monthly_cost_per_seat: float | None = None
    contract_renewal_date: date | None = None
    status: str = ""  # "active", "left", or "" when the input says nothing
    category: str = ""  # optional input column; "" means unknown

    @property
    def is_free_tier(self) -> bool:
        return self.tier.strip().lower() in ("free", "gratuit", "basic-free")

    @property
    def has_left(self) -> bool:
        return self.status.strip().lower() == "left"


def seat_from_row(row: dict) -> Seat:
    return Seat(
        firm=_clean(row.get("firm")),
        vendor=_clean(row.get("vendor")),
        product=_clean(row.get("product")),
        tier=_clean(row.get("tier")),
        seat_holder=_clean(row.get("seat_holder")),
        last_sign_in_days_ago=_int_or_none(row.get("last_sign_in_days_ago")),
        features_used=_feature_set(row.get("features_used")),
        tier_features=_feature_set(row.get("tier_features")),
        monthly_cost_per_seat=_money_or_none(row.get("monthly_cost_per_seat")),
        contract_renewal_date=_date_or_none(row.get("contract_renewal_date")),
        status=_clean(row.get("status")).lower(),
        category=_clean(row.get("category")).lower(),
    )


def load_seats(path: Path) -> list[Seat]:
    with open(path, newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        missing = [c for c in REQUIRED_COLUMNS
                   if c not in (reader.fieldnames or [])]
        if missing:
            raise ValueError(
                f"{path.name}: missing required column(s): {', '.join(missing)}")
        return [seat_from_row(row) for row in reader if any(row.values())]
