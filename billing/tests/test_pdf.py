import pytest
from django.conf import settings
from django.template.loader import render_to_string
from django.urls import reverse

from billing.models import Quote


@pytest.fixture
def invoice(quote):
    quote.status = Quote.Status.ACCEPTED
    quote.save()
    return quote.create_invoice()


def test_quote_pdf_is_a_valid_pdf(logged_client, quote):
    response = logged_client.get(reverse("billing:quote_pdf", args=[quote.pk]))

    assert response.status_code == 200
    assert response["Content-Type"] == "application/pdf"
    assert f'filename="presupuesto-{quote.number}.pdf"' in response["Content-Disposition"]
    assert response.content.startswith(b"%PDF-")


def test_invoice_pdf_is_a_valid_pdf(logged_client, invoice):
    response = logged_client.get(reverse("billing:invoice_pdf", args=[invoice.pk]))

    assert response.status_code == 200
    assert response.content.startswith(b"%PDF-")
    assert f"factura-{invoice.number}.pdf" in response["Content-Disposition"]


def test_pdf_template_includes_customer_vehicle_lines_and_totals(quote):
    """Check the HTML fed to WeasyPrint, since text inside a PDF is compressed."""
    html = render_to_string(
        "billing/pdf/document.html",
        {"doc": quote, "title": "Presupuesto", "garage": settings.GARAGE},
    )

    for text in [
        quote.number,
        "Lucía Otero Fernández",
        "1234ABC",
        "Pastillas de freno delanteras",
        "Descuento aseguradora (10 %)",
        "IVA (21 %)",
        "168,69 €",
    ]:
        assert text in html


def test_pdf_requires_login(client, quote):
    response = client.get(reverse("billing:quote_pdf", args=[quote.pk]))
    assert response.status_code == 302


def test_detail_pages_link_to_pdf(logged_client, invoice):
    quote_page = logged_client.get(invoice.quote.get_absolute_url()).content.decode()
    invoice_page = logged_client.get(invoice.get_absolute_url()).content.decode()

    assert reverse("billing:quote_pdf", args=[invoice.quote.pk]) in quote_page
    assert reverse("billing:invoice_pdf", args=[invoice.pk]) in invoice_page
