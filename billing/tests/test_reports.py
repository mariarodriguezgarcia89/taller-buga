from datetime import date
from decimal import Decimal

import pytest
from django.urls import reverse
from django.utils import timezone

from billing.models import Invoice
from billing.reports import month_start, revenue_summary

TODAY = date(2026, 12, 20)


@pytest.fixture
def make_invoice(customer, vehicle):
    """Invoice with a single 100 € line and 21 % VAT: total 121.00."""

    def make(issue_date, status=Invoice.Status.PENDING, due_date=None, amount="100"):
        invoice = Invoice.objects.create(
            customer=customer, vehicle=vehicle, issue_date=issue_date, status=status,
            due_date=due_date, paid_date=issue_date if status == Invoice.Status.PAID else None,
        )
        invoice.lines.create(description="Trabajo", quantity=1, unit_price=Decimal(amount))
        return invoice

    return make


@pytest.mark.parametrize(
    "day, back, expected",
    [
        (date(2026, 12, 20), 0, date(2026, 12, 1)),
        (date(2026, 12, 20), 11, date(2026, 1, 1)),
        (date(2026, 3, 31), 3, date(2025, 12, 1)),
        (date(2026, 1, 1), 1, date(2025, 12, 1)),
    ],
)
def test_month_start(day, back, expected):
    assert month_start(day, back) == expected


def test_twelve_months_ending_this_month_even_without_invoices(db):
    summary = revenue_summary(TODAY)

    assert [month.month for month in summary.months] == [date(2026, m, 1) for m in range(1, 13)]
    assert summary.period_total == Decimal("0")
    assert summary.max_month == Decimal("0")


def test_revenue_is_grouped_by_month_with_vat(make_invoice):
    make_invoice(date(2026, 12, 1))
    make_invoice(date(2026, 12, 19), amount="50")
    make_invoice(date(2026, 11, 30))

    summary = revenue_summary(TODAY)
    by_month = {month.month: month for month in summary.months}

    assert by_month[date(2026, 12, 1)].total == Decimal("181.50")
    assert by_month[date(2026, 12, 1)].count == 2
    assert by_month[date(2026, 11, 1)].total == Decimal("121.00")
    assert summary.this_month == Decimal("181.50")
    assert summary.previous_month == Decimal("121.00")
    assert summary.max_month == Decimal("181.50")


def test_ignores_cancelled_and_out_of_range_invoices(make_invoice):
    make_invoice(date(2026, 12, 5), status=Invoice.Status.CANCELLED)
    make_invoice(date(2025, 12, 31))  # 13 months ago
    make_invoice(date(2026, 12, 21))  # tomorrow

    summary = revenue_summary(TODAY)

    assert summary.period_total == Decimal("0")


def test_paid_vs_outstanding(make_invoice):
    make_invoice(date(2026, 10, 1), status=Invoice.Status.PAID)
    make_invoice(date(2026, 10, 2), status=Invoice.Status.PAID)
    make_invoice(date(2026, 12, 1), due_date=date(2026, 12, 31))

    summary = revenue_summary(TODAY)

    assert summary.paid_total == Decimal("242.00")
    assert summary.outstanding_total == Decimal("121.00")
    assert summary.period_total == Decimal("363.00")


def test_overdue_counts_every_pending_invoice_past_due(make_invoice):
    make_invoice(date(2025, 6, 1), due_date=date(2025, 7, 1))  # older than the chart, still owed
    make_invoice(date(2026, 11, 1), due_date=date(2026, 12, 1))
    make_invoice(date(2026, 12, 1), due_date=date(2026, 12, 31))  # not due yet
    make_invoice(date(2026, 10, 1), status=Invoice.Status.PAID, due_date=date(2026, 11, 1))

    summary = revenue_summary(TODAY)

    assert summary.overdue_count == 2
    assert summary.overdue_total == Decimal("242.00")


def test_dashboard_shows_revenue(logged_client, make_invoice):
    make_invoice(timezone.localdate(), status=Invoice.Status.PAID)

    html = logged_client.get(reverse("core:dashboard")).content.decode()

    assert "Facturación de los últimos 12 meses" in html
    assert "121,00 €" in html
    assert html.count('class="revenue-col"') == 12
    assert "No hay facturas vencidas" in html
