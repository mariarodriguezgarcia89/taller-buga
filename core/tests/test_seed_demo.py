import csv
from io import StringIO
from pathlib import Path

import pytest
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management import call_command

from billing.models import CatalogItem, Invoice, Quote
from customers.models import Customer, Insurer, ServiceRecord, Vehicle

COUNTED = [Customer, Vehicle, Insurer, CatalogItem, ServiceRecord, Quote, Invoice]


def seed(*args):
    out = StringIO()
    call_command("seed_demo", *args, stdout=out)
    return out.getvalue()


def counts():
    return {model.__name__: model.objects.count() for model in COUNTED}


@pytest.fixture
def seeded(db):
    seed()


def test_seed_creates_data(seeded):
    assert all(count > 0 for count in counts().values())


def test_running_twice_does_not_duplicate(seeded):
    before = counts()

    output = seed()

    assert "--reset" in output
    assert counts() == before


def test_reset_replaces_data_with_the_same_amount(seeded):
    before = counts()

    seed("--reset")

    assert counts() == before


def test_reset_keeps_users(seeded):
    get_user_model().objects.create_user(username="maria", password="test-pass-123")

    seed("--reset")

    assert get_user_model().objects.filter(username="maria").exists()


def test_does_not_touch_an_existing_database(customer):
    seed()

    assert list(Customer.objects.all()) == [customer]


def test_covers_every_state(seeded):
    assert set(Quote.objects.values_list("status", flat=True)) == set(Quote.Status.values)
    assert set(Invoice.objects.values_list("status", flat=True)) == set(Invoice.Status.values)
    assert any(invoice.is_overdue for invoice in Invoice.objects.all())
    assert Quote.objects.filter(status=Quote.Status.ACCEPTED, invoice__isnull=True).exists()


def test_documents_are_consistent(seeded):
    for invoice in Invoice.objects.select_related("quote", "vehicle"):
        assert invoice.vehicle.customer_id == invoice.customer_id
        assert invoice.total == invoice.quote.total
        assert invoice.issue_date >= invoice.quote.issue_date
        if invoice.status == Invoice.Status.PAID:
            assert invoice.issue_date <= invoice.paid_date
        else:
            assert invoice.paid_date is None


def test_numbers_follow_dates(seeded):
    for model in (Quote, Invoice):
        dates = list(model.objects.order_by("number").values_list("issue_date", flat=True))
        assert dates == sorted(dates)


def test_customers_pass_model_validation(seeded):
    for customer in Customer.objects.all():
        customer.full_clean()
    for vehicle in Vehicle.objects.all():
        vehicle.full_clean()


def test_messy_csv_is_shipped():
    path = Path(settings.BASE_DIR) / "demo" / "historial_taller_antiguo.csv"
    with path.open(encoding="utf-8") as f:
        rows = list(csv.DictReader(f, delimiter=";"))

    assert rows[0].keys() >= {"Cliente", "Teléfono", "Email", "Matrícula", "Fecha", "Importe", "Estado"}
    assert len(rows) > 10
