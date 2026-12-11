from datetime import date, datetime, timezone
from decimal import Decimal

import pytest

from app.services.schedule import business_date, calculate_installment_schedule, due_date_for


@pytest.mark.parametrize("rate,first,last,total", [
    ("0.00", 0, 0, 0), ("0.12", 120_000, 10_000, 780_000),
])
def test_equal_principal_seed_terms(rate, first, last, total):
    schedule = calculate_installment_schedule(12_000_000, 12, Decimal(rate), date(2026, 1, 31))
    assert all(row.principal_due == 1_000_000 for row in schedule)
    assert schedule[0].interest_due == first and schedule[-1].interest_due == last
    assert sum(row.interest_due for row in schedule) == total
    assert sum(row.principal_due for row in schedule) == 12_000_000
    assert schedule[-1].opening_principal == schedule[-1].principal_due


def test_spec_reference_120m_twelve_months():
    schedule = calculate_installment_schedule(120_000_000, 12, Decimal("0.12"), date(2026, 1, 31))
    assert schedule[0].total_due == 11_200_000
    assert schedule[-1].total_due == 10_100_000
    assert sum(row.interest_due for row in schedule) == 7_800_000


def test_half_up_and_last_installment_correction():
    rows = calculate_installment_schedule(150, 4, Decimal("0.12"), date(2026, 1, 1))
    assert [row.principal_due for row in rows] == [38, 38, 38, 36]
    assert [row.opening_principal for row in rows] == [150, 112, 74, 36]
    assert rows[0].interest_due == 2
    assert sum(row.principal_due for row in rows) == 150


@pytest.mark.parametrize("year,day,feb_day", [(2024, 31, 29), (2025, 29, 28), (2026, 30, 28), (2026, 31, 28)])
def test_month_anchors(year, day, feb_day):
    assert due_date_for(date(year, 1, day), 1) == date(year, 2, feb_day)
    assert due_date_for(date(year, 1, day), 2) == date(year, 3, day)


def test_utc_to_vietnam_and_year_boundary():
    now = datetime(2026, 12, 31, 17, 0, tzinfo=timezone.utc)
    assert business_date(now) == date(2027, 1, 1)
    assert due_date_for(date(2026, 12, 31), 2) == date(2027, 2, 28)


@pytest.mark.parametrize("principal,term,rate", [
    (0, 1, "0"), (4, 0, "0"), (100, 2, "-0.01"),
    (4, 8, "0"), (2**63 - 1, 1, "0.12"), (10, 2**31 - 1, "0"),
])
def test_invalid_schedule_rejected(principal, term, rate):
    with pytest.raises(ValueError):
        calculate_installment_schedule(principal, term, Decimal(rate), date(2026, 1, 1))
