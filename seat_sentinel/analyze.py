"""Flag logic: seats in, waste flags and renewal countdowns out.

Flag types:
  idle_30 / idle_60 / idle_90 — no sign-in for 30+, 60+, 90+ days
      (one idle flag per seat: its highest band).
  wrong_tier — a paid-tier seat whose used features are entirely
      covered by the free tier of the same product. The free feature
      set is derived from the input itself: the tier_features of the
      firm's free-tier rows for that vendor + product. If the input
      has no free-tier row for a product, wrong_tier is never
      guessed for that product.
  leaver — status is "left" and the seat is still on the bill.
  duplicate — the same holder holds seats in two or more different
      products of the same category (input column). Within a group,
      the seat with the most recent sign-in is kept; the rest are
      flagged. No category in the input, no duplicate flags.

Dollar rule: a flag's reclaimable amount is the seat's own monthly
cost from the input (reclaim the seat, or downgrade a wrong-tier
seat to the free tier — either way that line leaves the bill).
A seat carrying several flags is counted ONCE in the firm's total:
flags overlap, dollars do not double-count. A seat whose cost the
input leaves blank is still flagged, with reclaimable None, and is
excluded from every dollar total.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from .model import Seat

IDLE_BANDS = [(90, "idle_90"), (60, "idle_60"), (30, "idle_30")]
RENEWAL_ALERT_DAYS = (90, 30, 7)


@dataclass
class Flag:
    seat: Seat
    kind: str
    detail: str
    reclaimable: float | None  # the seat's own monthly cost, or None


@dataclass
class Renewal:
    vendor: str
    product: str
    renewal_date: date
    days_left: int
    seats: int
    flagged_seats: int
    reclaimable_attached: float  # deduped dollars under this contract


@dataclass
class FirmReport:
    firm: str
    seats: list[Seat]
    flags: list[Flag] = field(default_factory=list)
    renewals: list[Renewal] = field(default_factory=list)

    def flags_of(self, kind: str) -> list[Flag]:
        return [f for f in self.flags if f.kind == kind]

    def flagged_seats(self) -> list[Seat]:
        seen, out = set(), []
        for flag in self.flags:
            if id(flag.seat) not in seen:
                seen.add(id(flag.seat))
                out.append(flag.seat)
        return out

    def reclaimable_monthly(self) -> float:
        """Deduped monthly dollars: each flagged seat counted once,
        and only when the input actually states its cost."""
        return round(sum(s.monthly_cost_per_seat
                         for s in self.flagged_seats()
                         if s.monthly_cost_per_seat is not None), 2)

    def unknown_cost_flagged(self) -> int:
        return sum(1 for s in self.flagged_seats()
                   if s.monthly_cost_per_seat is None)


def _free_feature_map(seats: list[Seat]) -> dict[tuple[str, str], frozenset[str]]:
    free: dict[tuple[str, str], set[str]] = {}
    for seat in seats:
        if seat.is_free_tier and seat.tier_features:
            key = (seat.vendor.lower(), seat.product.lower())
            free.setdefault(key, set()).update(seat.tier_features)
    return {k: frozenset(v) for k, v in free.items()}


def _idle_flag(seat: Seat) -> Flag | None:
    days = seat.last_sign_in_days_ago
    if days is None:
        return None
    for threshold, kind in IDLE_BANDS:
        if days >= threshold:
            return Flag(seat, kind,
                        f"no sign-in for {days} days",
                        seat.monthly_cost_per_seat)
    return None


def _wrong_tier_flag(seat: Seat,
                     free_map: dict[tuple[str, str], frozenset[str]]
                     ) -> Flag | None:
    if seat.is_free_tier or not seat.tier or not seat.features_used:
        return None
    free_features = free_map.get((seat.vendor.lower(), seat.product.lower()))
    if not free_features:
        return None
    if seat.features_used <= free_features:
        return Flag(seat, "wrong_tier",
                    f"paid tier '{seat.tier}' but only free-tier features "
                    f"used ({'; '.join(sorted(seat.features_used))})",
                    seat.monthly_cost_per_seat)
    return None


def _duplicate_flags(seats: list[Seat]) -> list[Flag]:
    groups: dict[tuple[str, str], list[Seat]] = {}
    for seat in seats:
        if seat.category:
            groups.setdefault((seat.seat_holder.lower(), seat.category),
                              []).append(seat)
    flags = []
    for (holder, category), group in groups.items():
        products = {s.product.lower() for s in group}
        if len(group) < 2 or len(products) < 2:
            continue
        # Keep the seat with the most recent sign-in (unknown sign-in
        # sorts last: it is the weakest evidence of use).
        ordered = sorted(
            group,
            key=lambda s: (s.last_sign_in_days_ago is None,
                           s.last_sign_in_days_ago or 0))
        keeper = ordered[0]
        for seat in ordered[1:]:
            flags.append(Flag(
                seat, "duplicate",
                f"same holder also holds {keeper.product} "
                f"in category '{category}'",
                seat.monthly_cost_per_seat))
    return flags


def analyze_firm(firm: str, seats: list[Seat], today: date) -> FirmReport:
    report = FirmReport(firm=firm, seats=list(seats))
    free_map = _free_feature_map(seats)

    for seat in seats:
        if seat.has_left:
            report.flags.append(Flag(
                seat, "leaver", "seat holder marked as left",
                seat.monthly_cost_per_seat))
        idle = _idle_flag(seat)
        if idle:
            report.flags.append(idle)
        wrong = _wrong_tier_flag(seat, free_map)
        if wrong:
            report.flags.append(wrong)
    report.flags.extend(_duplicate_flags(seats))

    report.renewals = _renewals(report, today)
    return report


def _renewals(report: FirmReport, today: date) -> list[Renewal]:
    flagged_ids = {id(s) for s in report.flagged_seats()}
    groups: dict[tuple[str, str, date], list[Seat]] = {}
    for seat in report.seats:
        if seat.contract_renewal_date is not None:
            key = (seat.vendor, seat.product, seat.contract_renewal_date)
            groups.setdefault(key, []).append(seat)
    renewals = []
    for (vendor, product, when), group in sorted(groups.items(),
                                                 key=lambda kv: kv[0][2]):
        flagged = [s for s in group if id(s) in flagged_ids]
        renewals.append(Renewal(
            vendor=vendor, product=product, renewal_date=when,
            days_left=(when - today).days,
            seats=len(group), flagged_seats=len(flagged),
            reclaimable_attached=round(
                sum(s.monthly_cost_per_seat for s in flagged
                    if s.monthly_cost_per_seat is not None), 2)))
    return renewals
