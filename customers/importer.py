"""Import the workshop's old service history from a CSV export.

The old system let people type anything, so every field is cleaned before it
is saved. Customers are matched by email or phone and vehicles by plate, so
importing the same file twice creates nothing new.
"""

import csv
import io
import re
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal, InvalidOperation

from django.db import transaction
from django.utils import timezone

from .models import Customer, ServiceRecord, Vehicle, normalize_plate

COLUMNS = ["Cliente", "Teléfono", "Email", "Matrícula", "Marca", "Modelo", "Fecha", "Trabajo", "Importe", "Estado"]

DATE_FORMATS = ["%d/%m/%Y", "%Y-%m-%d", "%d/%m/%y"]

STATUSES = {
    "pagado": ServiceRecord.Status.PAID,
    "pagada": ServiceRecord.Status.PAID,
    "cobrado": ServiceRecord.Status.PAID,
    "cobrada": ServiceRecord.Status.PAID,
    "ok": ServiceRecord.Status.PAID,
    "pendiente": ServiceRecord.Status.PENDING,
    "pendiente de pago": ServiceRecord.Status.PENDING,
    "pendiente de cobro": ServiceRecord.Status.PENDING,
    "pte cobro": ServiceRecord.Status.PENDING,
    "pte": ServiceRecord.Status.PENDING,
}

MAKES = {"vw": "Volkswagen", "seat": "Seat", "bmw": "BMW", "mercedes": "Mercedes-Benz"}

COMPANY_SUFFIX = re.compile(r"\s+(S\.?\s?L\.?U?|S\.?\s?A\.?)$", re.IGNORECASE)


class RowError(Exception):
    """A row that cannot be imported; the message is shown to the user."""


# --- Field cleaning -------------------------------------------------------


def phone_digits(value):
    """Digits of a Spanish phone without the country prefix, or '' if it is not one."""
    digits = re.sub(r"\D", "", value or "")
    for prefix in ("0034", "34"):
        if len(digits) == 9 + len(prefix) and digits.startswith(prefix):
            digits = digits[len(prefix):]
    return digits if re.fullmatch(r"[6789]\d{8}", digits) else ""


def normalize_phone(value):
    """'+34 600123456', '600-12-34-56' and '0034 600 12 34 56' all become '600 123 456'."""
    digits = phone_digits(value)
    if not digits:
        return ""
    return f"{digits[:3]} {digits[3:6]} {digits[6:]}"


def parse_date(value):
    value = value.strip()
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            continue
    raise RowError(f"Fecha no válida: «{value}»" if value else "Falta la fecha")


def parse_amount(value):
    """Accept '95,00', '149.90', '1.240,00 €' and stray spaces."""
    text = value.replace("€", "").replace(" ", "").strip()
    if not text:
        raise RowError("Falta el importe")
    if "," in text:
        text = text.replace(".", "").replace(",", ".")
    try:
        amount = Decimal(text)
    except InvalidOperation:
        raise RowError(f"Importe no válido: «{value.strip()}»")
    if amount < 0:
        raise RowError(f"Importe negativo: {value.strip()}")
    return amount.quantize(Decimal("0.01"))


def parse_status(value):
    key = " ".join(value.lower().split())
    if key not in STATUSES:
        raise RowError(f"Estado desconocido: «{value.strip()}»")
    return STATUSES[key]


def clean_make(value):
    value = value.strip()
    return MAKES.get(value.lower(), value.title() if value.isupper() or value.islower() else value)


def clean_model(value):
    value = value.strip()
    return value.title() if value.isalpha() and value.islower() else value


def clean_name(value):
    value = " ".join(value.split())
    return value.title() if value.isupper() else value


# --- Report ---------------------------------------------------------------


@dataclass
class RowResult:
    line: int
    outcome: str  # "imported", "skipped" or "rejected"
    summary: str
    message: str


@dataclass
class ImportReport:
    rows: list = field(default_factory=list)
    created_customers: int = 0
    created_vehicles: int = 0
    dry_run: bool = False

    def _count(self, outcome):
        return sum(1 for row in self.rows if row.outcome == outcome)

    @property
    def imported(self):
        return self._count("imported")

    @property
    def skipped(self):
        return self._count("skipped")

    @property
    def rejected(self):
        return self._count("rejected")


# --- Import ---------------------------------------------------------------


class HistoryImporter:
    def __init__(self):
        self.report = ImportReport()
        # Lookups built once, so phones stored in any format still match.
        self.by_phone = {}
        self.by_email = {}
        for customer in Customer.objects.all():
            self.remember(customer)

    def remember(self, customer):
        if phone_digits(customer.phone):
            self.by_phone.setdefault(phone_digits(customer.phone), customer)
        if customer.email:
            self.by_email.setdefault(customer.email.lower(), customer)

    def run(self, text, dry_run=False):
        self.report.dry_run = dry_run
        reader = csv.DictReader(io.StringIO(text), delimiter=";")
        missing = [column for column in COLUMNS if column not in (reader.fieldnames or [])]
        if missing:
            raise ValueError(f"Faltan columnas en el archivo: {', '.join(missing)}")

        with transaction.atomic():
            for row in reader:
                if not any((value or "").strip() for value in row.values()):
                    continue
                line = reader.line_num
                summary = f"{(row['Cliente'] or '').strip()} · {(row['Matrícula'] or '').strip()}".strip(" ·")
                try:
                    with transaction.atomic():
                        outcome, message = self.import_row(row)
                except RowError as error:
                    outcome, message = "rejected", str(error)
                self.report.rows.append(RowResult(line, outcome, summary, message))
            if dry_run:
                transaction.set_rollback(True)
        return self.report

    def import_row(self, row):
        name = clean_name(row["Cliente"] or "")
        raw_phone = (row["Teléfono"] or "").strip()
        phone = normalize_phone(raw_phone)
        email = (row["Email"] or "").strip().lower()
        plate = normalize_plate(row["Matrícula"] or "")

        errors = []
        if not name:
            errors.append("Falta el nombre del cliente")
        if raw_phone and not phone:
            errors.append(f"Teléfono no válido: «{raw_phone}»")
        if not phone and not email:
            errors.append("Sin teléfono ni email para identificar al cliente")
        if not plate:
            errors.append("Falta la matrícula")
        values = {}
        for key, parser, column in (
            ("date", parse_date, "Fecha"),
            ("amount", parse_amount, "Importe"),
            ("status", parse_status, "Estado"),
        ):
            try:
                values[key] = parser(row[column] or "")
            except RowError as error:
                errors.append(str(error))
        description = " ".join((row["Trabajo"] or "").split())
        if not description:
            errors.append("Falta la descripción del trabajo")
        if errors:
            raise RowError("; ".join(errors))
        if values["date"] > timezone.localdate():
            raise RowError(f"Fecha futura: {values['date']:%d/%m/%Y}")

        notes = []
        vehicle = Vehicle.objects.filter(plate=plate).select_related("customer").first()
        if vehicle:
            customer = vehicle.customer
            notes.append("vehículo existente")
        else:
            customer, how = self.find_or_create_customer(name, phone, email)
            notes.append(how)
            vehicle = Vehicle.objects.create(
                customer=customer, plate=plate,
                make=clean_make(row["Marca"] or "") or "Desconocida", model=clean_model(row["Modelo"] or ""),
            )
            self.report.created_vehicles += 1
            notes.append("vehículo nuevo")
        self.complete_contact(customer, phone, email)

        duplicate = ServiceRecord.objects.filter(
            vehicle=vehicle, date=values["date"], description__iexact=description, amount=values["amount"]
        ).exists()
        if duplicate:
            return "skipped", "Ya estaba importada"

        ServiceRecord.objects.create(
            vehicle=vehicle, date=values["date"], description=description,
            amount=values["amount"], status=values["status"], notes="Importada del sistema antiguo",
        )
        return "imported", ", ".join(notes).capitalize()

    def find_or_create_customer(self, name, phone, email):
        if email and email in self.by_email:
            return self.by_email[email], "cliente existente (por email)"
        if phone and phone_digits(phone) in self.by_phone:
            return self.by_phone[phone_digits(phone)], "cliente existente (por teléfono)"

        customer = Customer(phone=phone, email=email)
        suffix = COMPANY_SUFFIX.search(name)
        if suffix:
            kind = "S.A." if "A" in suffix.group(1).upper() else "S.L."
            customer.customer_type = Customer.CustomerType.COMPANY
            customer.company_name = f"{name[:suffix.start()]} {kind}"
        else:
            first, _, last = name.partition(" ")
            if not last:
                raise RowError(f"Falta el apellido: «{name}»")
            customer.first_name, customer.last_name = first, last
        customer.full_clean()
        customer.save()
        self.remember(customer)
        self.report.created_customers += 1
        return customer, "cliente nuevo"

    def complete_contact(self, customer, phone, email):
        """Fill in a phone or email the customer did not have yet."""
        changed = []
        if phone and not customer.phone:
            customer.phone = phone
            changed.append("phone")
        if email and not customer.email:
            customer.email = email
            changed.append("email")
        if changed:
            customer.save(update_fields=changed + ["updated_at"])
            self.remember(customer)


def decode(raw):
    """Old exports may be UTF-8 (with or without BOM) or Windows-1252."""
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return raw.decode("cp1252")


def import_history(raw, dry_run=False):
    text = decode(raw) if isinstance(raw, bytes) else raw
    return HistoryImporter().run(text, dry_run=dry_run)
