from datetime import timedelta

import pytest
from django.core.exceptions import ValidationError
from django.urls import reverse
from django.utils import timezone

from billing.models import Invoice, Quote
from customers.models import Customer, Vehicle


@pytest.fixture
def invoice(quote):
    quote.status = Quote.Status.ACCEPTED
    quote.save()
    return quote.create_invoice()


@pytest.fixture
def other_invoice(db):
    customer = Customer.objects.create(company_name="Transportes Bouzas S.L.", phone="986000000")
    vehicle = Vehicle.objects.create(customer=customer, plate="5678XYZ", make="Renault")
    invoice = Invoice.objects.create(customer=customer, vehicle=vehicle)
    invoice.lines.create(description="Revisión", unit_price=50)
    return invoice


# --- Model -------------------------------------------------------------------


def test_new_invoice_is_due_in_30_days(invoice):
    assert invoice.due_date == timezone.localdate() + timedelta(days=30)
    assert not invoice.is_overdue


def test_pending_invoice_past_due_date_is_overdue(invoice):
    invoice.due_date = timezone.localdate() - timedelta(days=1)
    assert invoice.is_overdue
    invoice.status = Invoice.Status.PAID
    assert not invoice.is_overdue


def test_mark_as_paid_defaults_to_today(invoice):
    invoice.mark_as_paid()
    invoice.refresh_from_db()
    assert invoice.status == Invoice.Status.PAID
    assert invoice.paid_date == timezone.localdate()


def test_paid_invoice_cannot_be_paid_again(invoice):
    invoice.mark_as_paid()
    with pytest.raises(ValidationError):
        invoice.mark_as_paid()


def test_paid_date_cannot_be_before_issue_or_in_the_future(invoice):
    with pytest.raises(ValidationError):
        invoice.mark_as_paid(invoice.issue_date - timedelta(days=1))
    with pytest.raises(ValidationError):
        invoice.mark_as_paid(timezone.localdate() + timedelta(days=1))


# --- Views -------------------------------------------------------------------


def test_invoice_list_shows_all_invoices(logged_client, invoice, other_invoice):
    response = logged_client.get(reverse("billing:invoice_list"))
    assert response.status_code == 200
    assert set(response.context["invoice_list"]) == {invoice, other_invoice}


def test_invoice_list_filters_by_status(logged_client, invoice, other_invoice):
    invoice.mark_as_paid()
    response = logged_client.get(reverse("billing:invoice_list"), {"status": "paid"})
    assert list(response.context["invoice_list"]) == [invoice]


@pytest.mark.parametrize("query", ["bouzas", "5678 xyz", "F-"])
def test_invoice_list_search(logged_client, invoice, other_invoice, query):
    response = logged_client.get(reverse("billing:invoice_list"), {"q": query})
    results = set(response.context["invoice_list"])
    assert other_invoice in results
    if query != "F-":
        assert invoice not in results


def test_invoice_detail_shows_lines_and_totals(logged_client, invoice):
    response = logged_client.get(invoice.get_absolute_url())
    content = response.content.decode()
    assert response.status_code == 200
    assert "Pastillas de freno delanteras" in content
    assert "Descuento (10 %)" in content
    assert "168,69 €" in content
    assert "Marcar como cobrada" in content


def test_mark_paid_view_stores_payment_date(logged_client, invoice):
    yesterday = timezone.localdate() - timedelta(days=1)
    invoice.issue_date = yesterday
    invoice.save()

    response = logged_client.post(
        reverse("billing:invoice_mark_paid", args=[invoice.pk]), {"paid_date": yesterday.isoformat()}
    )

    assert response.status_code == 302
    invoice.refresh_from_db()
    assert invoice.status == Invoice.Status.PAID
    assert invoice.paid_date == yesterday


def test_paid_invoice_hides_mark_paid_button(logged_client, invoice):
    invoice.mark_as_paid()
    response = logged_client.get(invoice.get_absolute_url())
    assert "Marcar como cobrada" not in response.content.decode()


def test_mark_paid_view_rejects_already_paid(logged_client, invoice):
    invoice.mark_as_paid()
    response = logged_client.post(reverse("billing:invoice_mark_paid", args=[invoice.pk]), follow=True)
    assert "Solo se pueden cobrar facturas pendientes." in response.content.decode()


def test_mark_paid_view_is_post_only(logged_client, invoice):
    response = logged_client.get(reverse("billing:invoice_mark_paid", args=[invoice.pk]))
    assert response.status_code == 405
