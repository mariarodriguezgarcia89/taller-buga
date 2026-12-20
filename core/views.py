from django.shortcuts import render
from django.utils import timezone

from billing.models import Invoice, Quote
from billing.reports import revenue_summary
from customers.models import Customer, Vehicle


def dashboard(request):
    today = timezone.localdate()
    revenue = revenue_summary(today)
    peak = revenue.max_month
    paid_percent = round(revenue.paid_total / revenue.period_total * 100) if revenue.period_total else 0

    context = {
        "customer_count": Customer.objects.count(),
        "vehicle_count": Vehicle.objects.count(),
        "open_quote_count": Quote.objects.filter(
            status__in=[Quote.Status.DRAFT, Quote.Status.SENT]
        ).count(),
        "unpaid_invoice_count": Invoice.objects.filter(status=Invoice.Status.PENDING).count(),
        "revenue": revenue,
        # Bar heights as a percentage of the best month, for the CSS chart.
        "bars": [
            {"month": month, "height": round(month.total / peak * 100) if peak else 0, "current": index == len(revenue.months) - 1}
            for index, month in enumerate(revenue.months)
        ],
        "paid_percent": paid_percent,
        "pending_percent": 100 - paid_percent if revenue.period_total else 0,
        "overdue_invoices": Invoice.objects.filter(status=Invoice.Status.PENDING, due_date__lt=today)
        .select_related("customer")
        .prefetch_related("lines")
        .order_by("due_date")[:5],
    }
    return render(request, "core/dashboard.html", context)
