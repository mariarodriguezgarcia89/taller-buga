from decimal import Decimal

import pytest
from django.urls import reverse

from billing.models import CatalogItem, Quote
from customers.models import Customer, Insurer, Vehicle

CREATE_URL = reverse("billing:quote_create")


def quote_post_data(customer, vehicle, lines, initial_forms=0):
    """Build the POST body of the quote form, management form included."""
    data = {
        "customer": customer.pk,
        "vehicle": vehicle.pk,
        "issue_date": "2026-12-20",
        "valid_until": "",
        "notes": "",
        "lines-TOTAL_FORMS": len(lines),
        "lines-INITIAL_FORMS": initial_forms,
        "lines-MIN_NUM_FORMS": 1,
        "lines-MAX_NUM_FORMS": 1000,
    }
    for index, line in enumerate(lines):
        for field, value in line.items():
            data[f"lines-{index}-{field}"] = value
    return data


@pytest.fixture
def insured_customer(db):
    insurer = Insurer.objects.create(name="Mutua Viguesa", discount_percent=Decimal("15"))
    return Customer.objects.create(
        first_name="Xoán", last_name="Pereira", phone="600111222", insurer=insurer
    )


@pytest.fixture
def insured_vehicle(insured_customer):
    return Vehicle.objects.create(customer=insured_customer, plate="5678DEF", make="Citroën")


@pytest.fixture
def oil_change(db):
    return CatalogItem.objects.create(
        code="ACE-01", description="Cambio de aceite y filtro", unit_price=Decimal("79.90")
    )


def test_create_page_loads(logged_client, customer):
    response = logged_client.get(CREATE_URL)
    assert response.status_code == 200
    assert response.context["formset"].total_form_count() == 1


def test_create_quote_with_lines_applies_insurer_discount(
    logged_client, insured_customer, insured_vehicle
):
    data = quote_post_data(
        insured_customer,
        insured_vehicle,
        [
            {"description": "Mano de obra", "quantity": "2", "unit_price": "45"},
            {"description": "Escobillas", "quantity": "1", "unit_price": "20"},
        ],
    )
    response = logged_client.post(CREATE_URL, data)

    quote = Quote.objects.get()
    assert response.status_code == 302
    assert response.url == quote.get_absolute_url()
    assert quote.lines.count() == 2
    assert quote.insurer == insured_customer.insurer
    assert quote.discount_percent == Decimal("15")
    assert quote.subtotal == Decimal("110.00")
    assert quote.discount_amount == Decimal("16.50")


def test_customer_without_insurer_gets_no_discount(logged_client, customer, vehicle):
    data = quote_post_data(customer, vehicle, [{"description": "Revisión", "quantity": "1", "unit_price": "50"}])
    logged_client.post(CREATE_URL, data)
    quote = Quote.objects.get()
    assert quote.insurer is None
    assert quote.discount_percent == Decimal("0")


def test_catalog_item_fills_empty_description_and_price(logged_client, customer, vehicle, oil_change):
    data = quote_post_data(
        customer, vehicle, [{"catalog_item": oil_change.pk, "description": "", "quantity": "1", "unit_price": ""}]
    )
    logged_client.post(CREATE_URL, data)
    line = Quote.objects.get().lines.get()
    assert line.catalog_item == oil_change
    assert line.description == "Cambio de aceite y filtro"
    assert line.unit_price == Decimal("79.90")


def test_free_line_needs_description_and_price(logged_client, customer, vehicle):
    data = quote_post_data(customer, vehicle, [{"description": "", "quantity": "1", "unit_price": ""}])
    response = logged_client.post(CREATE_URL, data)
    assert response.status_code == 200
    line_errors = response.context["formset"].forms[0].errors
    assert "description" in line_errors
    assert "unit_price" in line_errors
    assert not Quote.objects.exists()


def test_quote_needs_at_least_one_line(logged_client, customer, vehicle):
    data = quote_post_data(
        customer, vehicle, [{"description": "Revisión", "quantity": "1", "unit_price": "50", "DELETE": "on"}]
    )
    response = logged_client.post(CREATE_URL, data)
    assert response.status_code == 200
    assert response.context["formset"].non_form_errors()
    assert not Quote.objects.exists()


def test_vehicle_must_belong_to_customer(logged_client, customer, insured_vehicle):
    data = quote_post_data(customer, insured_vehicle, [{"description": "Revisión", "quantity": "1", "unit_price": "50"}])
    response = logged_client.post(CREATE_URL, data)
    assert response.status_code == 200
    assert "vehicle" in response.context["form"].errors
    assert not Quote.objects.exists()


def test_update_edits_deletes_and_adds_lines(logged_client, quote):
    labour, pads = quote.lines.all()
    data = quote_post_data(
        quote.customer,
        quote.vehicle,
        [
            {"id": labour.pk, "description": "Mano de obra", "quantity": "3", "unit_price": "45"},
            {"id": pads.pk, "description": pads.description, "quantity": "1", "unit_price": "64.90", "DELETE": "on"},
            {"description": "Líquido de frenos", "quantity": "1", "unit_price": "12"},
        ],
        initial_forms=2,
    )
    response = logged_client.post(reverse("billing:quote_update", args=[quote.pk]), data)

    assert response.status_code == 302
    descriptions = list(quote.lines.values_list("description", "quantity"))
    assert descriptions == [("Mano de obra", Decimal("3.00")), ("Líquido de frenos", Decimal("1.00"))]


def test_update_refreshes_discount_from_customer(logged_client, quote):
    # The fixture quote has a 10% discount but its customer has no insurer.
    labour, pads = quote.lines.all()
    data = quote_post_data(
        quote.customer,
        quote.vehicle,
        [
            {"id": labour.pk, "description": labour.description, "quantity": "2", "unit_price": "45"},
            {"id": pads.pk, "description": pads.description, "quantity": "1", "unit_price": "64.90"},
        ],
        initial_forms=2,
    )
    logged_client.post(reverse("billing:quote_update", args=[quote.pk]), data)
    quote.refresh_from_db()
    assert quote.discount_percent == Decimal("0")


def test_only_draft_quotes_can_be_edited(logged_client, quote):
    quote.change_status(Quote.Status.SENT)
    url = reverse("billing:quote_update", args=[quote.pk])

    response = logged_client.get(url)
    assert response.status_code == 302
    assert response.url == quote.get_absolute_url()

    data = quote_post_data(quote.customer, quote.vehicle, [{"description": "Otra", "quantity": "1", "unit_price": "1"}])
    logged_client.post(url, data)
    assert quote.lines.count() == 2
