import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from seat_sentinel.analyze import analyze_firm
from seat_sentinel.model import Seat, load_seats
from seat_sentinel.report import reclaim_pack_markdown, register_dict

TODAY = date(2026, 11, 24)
SAMPLE = Path(__file__).resolve().parent.parent / "samples" / "seats-sample.csv"


def seat(**overrides) -> Seat:
    base = dict(firm="Firm", vendor="Vend", product="Prod", tier="Pro",
                seat_holder="Holder", last_sign_in_days_ago=1,
                monthly_cost_per_seat=10.00, status="active")
    base.update(overrides)
    return Seat(**base)


def kinds(report):
    return sorted(f.kind for f in report.flags)


# --- idle bands -----------------------------------------------------------

def test_idle_thresholds_and_bands():
    seats = [seat(seat_holder="a", last_sign_in_days_ago=29),
             seat(seat_holder="b", last_sign_in_days_ago=30),
             seat(seat_holder="c", last_sign_in_days_ago=65),
             seat(seat_holder="d", last_sign_in_days_ago=120)]
    report = analyze_firm("Firm", seats, TODAY)
    assert kinds(report) == ["idle_30", "idle_60", "idle_90"]
    # one idle flag per seat, highest band only
    assert len(report.flags_of("idle_90")) == 1


# --- wrong tier -----------------------------------------------------------

def _tier_seats():
    free = seat(tier="Free", seat_holder="free",
                tier_features=frozenset({"messaging", "history"}),
                features_used=frozenset({"messaging"}),
                monthly_cost_per_seat=0.00)
    return free


def test_wrong_tier_flagged_when_only_free_features_used():
    paid = seat(tier="Pro", seat_holder="paid",
                tier_features=frozenset({"messaging", "history", "huddles"}),
                features_used=frozenset({"messaging", "history"}))
    report = analyze_firm("Firm", [_tier_seats(), paid], TODAY)
    assert kinds(report) == ["wrong_tier"]
    assert report.flags[0].reclaimable == 10.00


def test_wrong_tier_not_flagged_when_a_paid_feature_is_used():
    paid = seat(tier="Pro", seat_holder="paid",
                tier_features=frozenset({"messaging", "history", "huddles"}),
                features_used=frozenset({"messaging", "huddles"}))
    report = analyze_firm("Firm", [_tier_seats(), paid], TODAY)
    assert report.flags == []


def test_wrong_tier_never_guessed_without_a_free_tier_row():
    paid = seat(tier="Pro", seat_holder="paid",
                features_used=frozenset({"messaging"}))
    report = analyze_firm("Firm", [paid], TODAY)
    assert report.flags == []


# --- leaver ---------------------------------------------------------------

def test_leaver_flagged_even_with_recent_sign_in():
    gone = seat(seat_holder="gone", status="left", last_sign_in_days_ago=1)
    report = analyze_firm("Firm", [gone], TODAY)
    assert kinds(report) == ["leaver"]


# --- duplicates -----------------------------------------------------------

def test_duplicate_flags_the_less_recently_used_seat():
    keeper = seat(product="ToolA", category="design", seat_holder="sam",
                  last_sign_in_days_ago=3)
    extra = seat(product="ToolB", category="design", seat_holder="sam",
                 last_sign_in_days_ago=25)
    report = analyze_firm("Firm", [keeper, extra], TODAY)
    assert kinds(report) == ["duplicate"]
    assert report.flags[0].seat.product == "ToolB"


def test_no_duplicate_across_categories_or_without_category():
    a = seat(product="ToolA", category="design", seat_holder="sam")
    b = seat(product="ToolB", category="chat", seat_holder="sam")
    c = seat(product="ToolC", category="", seat_holder="sam")
    report = analyze_firm("Firm", [a, b, c], TODAY)
    assert report.flags_of("duplicate") == []


# --- dollar math ----------------------------------------------------------

def test_total_dedupes_a_seat_with_overlapping_flags():
    # leaver AND idle_90: two flags, one seat, dollars counted once
    gone = seat(seat_holder="gone", status="left",
                last_sign_in_days_ago=200, monthly_cost_per_seat=16.00)
    report = analyze_firm("Firm", [gone], TODAY)
    assert len(report.flags) == 2
    assert len(report.flagged_seats()) == 1
    assert report.reclaimable_monthly() == 16.00


def test_flag_level_dollars_use_the_seats_own_cost():
    idle = seat(seat_holder="idle", last_sign_in_days_ago=95,
                monthly_cost_per_seat=14.50)
    report = analyze_firm("Firm", [idle], TODAY)
    data = register_dict(report, TODAY)
    assert data["flags_by_type"]["idle_90"]["reclaimable_monthly"] == 14.50
    assert data["reclaimable_annual"] == 14.50 * 12


# --- no-invention rule ----------------------------------------------------

def test_missing_fields_produce_no_flags_and_no_dollars():
    blank = seat(seat_holder="blank", last_sign_in_days_ago=None,
                 features_used=frozenset(), monthly_cost_per_seat=None,
                 contract_renewal_date=None)
    report = analyze_firm("Firm", [blank], TODAY)
    assert report.flags == []
    assert report.renewals == []
    assert report.reclaimable_monthly() == 0.00


def test_flagged_seat_with_unknown_cost_is_excluded_from_totals():
    gone = seat(seat_holder="gone", status="left",
                monthly_cost_per_seat=None)
    report = analyze_firm("Firm", [gone], TODAY)
    assert kinds(report) == ["leaver"]
    assert report.flags[0].reclaimable is None
    assert report.reclaimable_monthly() == 0.00
    assert report.unknown_cost_flagged() == 1


# --- renewal countdown ----------------------------------------------------

def test_renewal_countdown_days_and_attached_dollars():
    idle = seat(seat_holder="idle", last_sign_in_days_ago=100,
                monthly_cost_per_seat=20.00,
                contract_renewal_date=date(2026, 12, 24))
    busy = seat(seat_holder="busy", last_sign_in_days_ago=1,
                contract_renewal_date=date(2026, 12, 24))
    report = analyze_firm("Firm", [idle, busy], TODAY)
    assert len(report.renewals) == 1
    r = report.renewals[0]
    assert r.days_left == 30 and r.seats == 2 and r.flagged_seats == 1
    assert r.reclaimable_attached == 20.00


# --- sample data end to end ----------------------------------------------

def test_sample_loads_and_flags_every_type():
    seats = load_seats(SAMPLE)
    assert len(seats) == 42
    by_firm = {}
    for s in seats:
        by_firm.setdefault(s.firm, []).append(s)
    assert sorted(by_firm) == ["Atelier Nordwind", "Clinique Boreale Sante"]
    all_kinds = set()
    for firm, firm_seats in by_firm.items():
        report = analyze_firm(firm, firm_seats, TODAY)
        all_kinds.update(f.kind for f in report.flags)
        pack = reclaim_pack_markdown(report, TODAY)
        assert "Section en français" in pack
    assert all_kinds == {"idle_30", "idle_60", "idle_90",
                         "wrong_tier", "leaver", "duplicate"}
