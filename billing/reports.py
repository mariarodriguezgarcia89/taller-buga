"""Revenue figures for the dashboard.

Totals are computed in Python from the invoice lines, using the same rounding as
the invoices themselves, so the dashboard always matches the PDFs. A garage has
a few hundred invoices a year, which is cheap to load.
"""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from .models import Invoice

ZERO = Decimal("0.00")


@dataclass
class MonthRevenue:
    month: date  # first day of the month
    total: Decimal
    count: int


@dataclass
class RevenueSummary:
    months: list
    period_total: Decimal
    paid_total: Decimal
    outstanding_total: Decimal
    overdue_total: Decimal
    overdue_count: int
    this_month: Decimal
    previous_month: Decimal

    @property
    def max_month(self):
        return max((month.total for month in self.months), default=ZERO)


def month_start(day, months_back=0):
    """First day of the month `months_back` months before `day`'s month."""
    index = day.year * 12 + day.month - 1 - months_back
    return date(index // 12, index % 12 + 1, 1)


def revenue_summary(today, months=12):
    """Invoiced revenue (VAT included) per month for the last `months` months, and what is still owed.

    Cancelled invoices count nowhere. Paid and outstanding cover the same period
    as the chart, while overdue covers every pending invoice past its due date.
    """
    first_month = month_start(today, months - 1)
    by_month = {month_start(today, back): MonthRevenue(month_start(today, back), ZERO, 0) for back in range(months)}

    invoices = (
        Invoice.objects.exclude(status=Invoice.Status.CANCELLED)
        .filter(issue_date__gte=first_month, issue_date__lte=today)
        .prefetch_related("lines")
    )
    paid = outstanding = ZERO
    for invoice in invoices:
        bucket = by_month[month_start(invoice.issue_date)]
        bucket.total += invoice.total
        bucket.count += 1
        if invoice.status == Invoice.Status.PAID:
            paid += invoice.total
        else:
            outstanding += invoice.total

    overdue = [
        invoice
        for invoice in Invoice.objects.filter(status=Invoice.Status.PENDING, due_date__lt=today).prefetch_related("lines")
    ]
    ordered = sorted(by_month.values(), key=lambda month: month.month)
    return RevenueSummary(
        months=ordered,
        period_total=paid + outstanding,
        paid_total=paid,
        outstanding_total=outstanding,
        overdue_total=sum((invoice.total for invoice in overdue), ZERO),
        overdue_count=len(overdue),
        this_month=ordered[-1].total,
        previous_month=ordered[-2].total if months > 1 else ZERO,
    )
