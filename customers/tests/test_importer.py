from datetime import date
from decimal import Decimal
from io import StringIO
from pathlib import Path

import pytest
from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.urls import reverse

from customers.importer import (
    RowError,
    import_history,
    normalize_phone,
    parse_amount,
    parse_date,
    parse_status,
)
from customers.models import Customer, ServiceRecord, Vehicle

HEADER = "Cliente;Teléfono;Email;Matrícula;Marca;Modelo;Fecha;Trabajo;Importe;Estado\n"
DEMO_CSV = Path(settings.BASE_DIR) / "demo" / "historial_taller_antiguo.csv"


def csv(*rows):
    return HEADER + "\n".join(rows) + "\n"


@pytest.mark.parametrize(
    "raw",
    ["+34 600123456", "600-12-34-56", "0034 600 12 34 56", "600123456", " 600 123 456 "],
)
def test_phones_get_one_format(raw):
    assert normalize_phone(raw) == "600 123 456"


@pytest.mark.parametrize("raw", ["12345", "500123456", "", "abc"])
def test_invalid_phones_are_empty(raw):
    assert normalize_phone(raw) == ""


@pytest.mark.parametrize(
    "raw, expected",
    [("12/03/2022", date(2022, 3, 12)), ("2023-04-02", date(2023, 4, 2)), ("5/7/22", date(2022, 7, 5))],
)
def test_dates_in_several_formats(raw, expected):
    assert parse_date(raw) == expected


@pytest.mark.parametrize("raw", ["31/02/2023", "mañana", ""])
def test_bad_dates_are_rejected(raw):
    with pytest.raises(RowError):
        parse_date(raw)


@pytest.mark.parametrize(
    "raw, expected",
    [("95,00", "95.00"), ("149.90", "149.90"), ("1.240,00 €", "1240.00"), ("  480 ", "480.00"), ("120,00€", "120.00")],
)
def test_amounts_in_several_formats(raw, expected):
    assert parse_amount(raw) == Decimal(expected)


@pytest.mark.parametrize("raw", ["", "-40", "gratis"])
def test_bad_amounts_are_rejected(raw):
    with pytest.raises(RowError):
        parse_amount(raw)


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("Pagado", ServiceRecord.Status.PAID),
        ("COBRADO", ServiceRecord.Status.PAID),
        ("ok", ServiceRecord.Status.PAID),
        ("pte cobro", ServiceRecord.Status.PENDING),
        ("Pendiente de  pago", ServiceRecord.Status.PENDING),
    ],
)
def test_free_text_statuses_are_mapped(raw, expected):
    assert parse_status(raw) == expected


def test_unknown_status_is_rejected():
    with pytest.raises(RowError, match="en curso"):
        parse_status("en curso")


def test_creates_customer_vehicle_and_record(db):
    report = import_history(csv("MARTA PAZ;+34 611 22 33 44;;4455 kgb;vw;golf;12/03/2022;Revisión;95,00;Pagado"))

    assert (report.imported, report.created_customers, report.created_vehicles) == (1, 1, 1)
    customer = Customer.objects.get()
    assert (customer.first_name, customer.last_name, customer.phone) == ("Marta", "Paz", "611 223 344")
    vehicle = Vehicle.objects.get()
    assert (vehicle.plate, vehicle.make, vehicle.model) == ("4455KGB", "Volkswagen", "Golf")
    record = ServiceRecord.objects.get()
    assert (record.date, record.amount, record.status) == (date(2022, 3, 12), Decimal("95.00"), "paid")


def test_companies_are_detected(db):
    import_history(csv("Talleres Coia SL;986 11 22 33;;1111 AAA;Seat;León;01/01/2023;Embrague;600;ok"))

    customer = Customer.objects.get()
    assert customer.customer_type == Customer.CustomerType.COMPANY
    assert customer.company_name == "Talleres Coia S.L."


def test_matches_existing_customer_by_phone_in_any_format(customer):
    # The fixture customer stores the phone as "600123456".
    report = import_history(csv("Lucía Otero;600-12-34-56;;9999 ZZZ;Seat;Ibiza;12/03/2022;Revisión;95;pagado"))

    assert report.created_customers == 0
    assert Vehicle.objects.get(plate="9999ZZZ").customer == customer
    assert "por teléfono" in report.rows[0].message


def test_matches_existing_customer_by_email_and_fills_missing_phone(db):
    customer = Customer.objects.create(first_name="Ana", last_name="Pérez", email="ana@example.com")

    import_history(csv("Ana P.;622 33 44 55;ANA@EXAMPLE.COM;2222 BBB;Opel;Corsa;01/02/2023;Aceite;60;pagado"))

    customer.refresh_from_db()
    assert Customer.objects.count() == 1
    assert customer.phone == "622 334 455"


def test_matches_vehicle_by_plate(vehicle):
    report = import_history(csv("Otra Persona;699 00 00 00;;1234-abc;Seat;Ibiza;01/02/2023;Aceite;60;pagado"))

    assert (report.created_customers, report.created_vehicles) == (0, 0)
    assert vehicle.service_records.count() == 1


def test_duplicates_are_skipped_and_reimport_creates_nothing(db):
    row = "Brais Martínez;633410552;;2096-dks;Renault;Clio;03/11/2021;Correa;480;ok"

    first = import_history(csv(row, row))
    second = import_history(csv(row))

    assert (first.imported, first.skipped) == (1, 1)
    assert (second.imported, second.skipped) == (0, 1)
    assert ServiceRecord.objects.count() == 1


def test_rejected_rows_explain_every_problem(db):
    report = import_history(csv("Sin Datos;;;;Opel;Astra;31/02/2023;Revisión;-5;en curso"))

    message = report.rows[0].message
    assert report.rejected == 1
    for reason in ["teléfono ni email", "matrícula", "Fecha no válida", "negativo", "Estado desconocido"]:
        assert reason in message
    assert not Customer.objects.exists()


def test_dry_run_saves_nothing(db):
    report = import_history(csv("Marta Paz;611223344;;4455KGB;Seat;Ibiza;12/03/2022;Revisión;95;pagado"), dry_run=True)

    assert report.imported == 1
    assert not Customer.objects.exists()
    assert not ServiceRecord.objects.exists()


def test_missing_columns_are_reported(db):
    with pytest.raises(ValueError, match="Matrícula"):
        import_history("Cliente;Teléfono\nAna;600123456\n")


def test_demo_file(db):
    report = import_history(DEMO_CSV.read_bytes())

    assert (report.imported, report.skipped, report.rejected) == (10, 1, 7)
    rejected = {row.line for row in report.rows if row.outcome == "rejected"}
    assert rejected == {14, 15, 16, 17, 18, 19, 20}


def test_command_prints_report(db):
    out = StringIO()
    call_command("import_history", str(DEMO_CSV), "--dry-run", stdout=out)

    assert "Importadas: 10 · Omitidas: 1 · Rechazadas: 7" in out.getvalue()
    assert not ServiceRecord.objects.exists()


def test_upload_page_shows_report(logged_client):
    upload = SimpleUploadedFile("historial.csv", DEMO_CSV.read_bytes(), content_type="text/csv")

    response = logged_client.post(reverse("customers:history_import"), {"file": upload})

    html = response.content.decode()
    assert response.status_code == 200
    assert "Informe de importación" in html
    assert "Estado desconocido: «en curso»" in html
    assert ServiceRecord.objects.count() == 10
