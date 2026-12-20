import random
from datetime import timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from billing.models import CatalogItem, Invoice, InvoiceLine, Quote, QuoteLine
from customers.models import Customer, Insurer, ServiceRecord, Vehicle

from . import _demo_data as data

DNI_LETTERS = "TRWAGMYFPDXBNJZSQVHLCKE"


class Command(BaseCommand):
    help = "Fill the database with fictional demo data. Use --reset to wipe and reseed."

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset",
            action="store_true",
            help="Delete customers, vehicles, quotes, invoices and catalog first. Users are kept.",
        )

    def handle(self, *args, **options):
        if Customer.objects.exists() and not options["reset"]:
            self.stdout.write(
                self.style.WARNING("The database already has data. Run with --reset to replace it.")
            )
            return

        # Same seed every run, so the demo looks the same after each nightly reset.
        self.rng = random.Random(2026)
        self.today = timezone.localdate()

        with transaction.atomic():
            if options["reset"]:
                self.wipe()
            insurers = self.create_insurers()
            self.catalog = self.create_catalog()
            vehicles = self.create_customers(insurers)
            self.create_history(vehicles)
            self.create_quotes_and_invoices(vehicles)

        self.stdout.write(self.style.SUCCESS(self.summary()))

    def wipe(self):
        for model in (InvoiceLine, Invoice, QuoteLine, Quote, ServiceRecord, Vehicle, Customer, Insurer, CatalogItem):
            model.objects.all().delete()

    def create_insurers(self):
        return [
            Insurer.objects.create(name=name, phone=phone, email=email, discount_percent=discount)
            for name, phone, email, discount in data.INSURERS
        ]

    def create_catalog(self):
        return {
            code: CatalogItem.objects.create(
                code=code, description=description, category=category, unit_price=price
            )
            for code, description, category, price in data.CATALOG
        }

    def create_customers(self, insurers):
        vehicles = []
        for first, last, phone, city, insurer, cars in data.INDIVIDUALS:
            email = f"{self.slug(first)}.{self.slug(last.split()[0])}@example.com"
            customer = Customer.objects.create(
                first_name=first, last_name=last, tax_id=self.fake_dni(), phone=phone, email=email,
                insurer=insurers[insurer] if insurer is not None else None, **self.fake_address(city),
            )
            vehicles += self.create_vehicles(customer, cars)
        for name, phone, city, insurer, cars in data.COMPANIES:
            customer = Customer.objects.create(
                customer_type=Customer.CustomerType.COMPANY, company_name=name,
                tax_id=f"B{self.rng.randint(10_000_000, 99_999_999)}", phone=phone,
                email=f"administracion@{self.slug(name.split(' S.L.')[0]).replace('.', '')}.example",
                insurer=insurers[insurer] if insurer is not None else None, **self.fake_address(city),
            )
            vehicles += self.create_vehicles(customer, cars)
        return vehicles

    def create_vehicles(self, customer, cars):
        return [
            Vehicle.objects.create(
                customer=customer, plate=plate, make=make, model=model, year=year, mileage=mileage
            )
            for plate, make, model, year, mileage in cars
        ]

    def create_history(self, vehicles):
        """Old repairs from before the app, as if imported from the paper records."""
        records = []
        for vehicle in vehicles:
            for _ in range(self.rng.randint(0, 3)):
                description, base = self.rng.choice(data.HISTORY_JOBS)
                records.append(ServiceRecord(
                    vehicle=vehicle,
                    date=self.today - timedelta(days=self.rng.randint(400, 1500)),
                    description=description,
                    amount=(base * Decimal(self.rng.uniform(0.85, 1.25))).quantize(Decimal("0.01")),
                    status=ServiceRecord.Status.PENDING if self.rng.random() < 0.05 else ServiceRecord.Status.PAID,
                ))
        ServiceRecord.objects.bulk_create(records)

    def create_quotes_and_invoices(self, vehicles):
        # Quotes and invoices are numbered in creation order, so create each
        # kind sorted by date to keep numbers and dates in step.
        jobs = []
        for vehicle in vehicles:
            company = vehicle.customer.customer_type == Customer.CustomerType.COMPANY
            for _ in range(self.rng.randint(3, 6) if company else self.rng.randint(1, 4)):
                jobs.append((self.today - timedelta(days=self.rng.randint(0, 365)), vehicle))
        # A few extra recent jobs, so the current month has drafts and pending quotes.
        jobs += [(self.today - timedelta(days=self.rng.randint(0, 20)), self.rng.choice(vehicles)) for _ in range(8)]
        jobs.sort(key=lambda job: (job[0], job[1].plate))

        to_invoice = []
        for issue_date, vehicle in jobs:
            quote = self.create_quote(vehicle, issue_date)
            # Some recent accepted quotes stay uninvoiced, waiting for the repair to finish.
            age = (self.today - issue_date).days
            if quote.status == Quote.Status.ACCEPTED and (age > 21 or self.rng.random() < 0.4):
                invoice_date = min(issue_date + timedelta(days=self.rng.randint(0, 4)), self.today)
                to_invoice.append((invoice_date, quote))

        to_invoice.sort(key=lambda item: (item[0], item[1].number))
        invoices = [self.create_invoice(quote, invoice_date) for invoice_date, quote in to_invoice]
        self.ensure_every_invoice_state(invoices)

    def ensure_every_invoice_state(self, invoices):
        """Random states may miss one, but the demo must show a cancelled and an overdue invoice."""
        old = [invoice for invoice in invoices if (self.today - invoice.issue_date).days > 60]
        if not any(invoice.status == Invoice.Status.CANCELLED for invoice in invoices):
            cancelled = old[len(old) // 3]
            cancelled.status, cancelled.paid_date = Invoice.Status.CANCELLED, None
            cancelled.notes = "Anulada por error en los datos fiscales del cliente."
            cancelled.save()
        if not any(invoice.is_overdue for invoice in invoices):
            overdue = old[-1]
            overdue.status, overdue.paid_date = Invoice.Status.PENDING, None
            overdue.save()

    def create_quote(self, vehicle, issue_date):
        age = (self.today - issue_date).days
        if age > 21:
            status = self.pick({Quote.Status.ACCEPTED: 85, Quote.Status.REJECTED: 12, Quote.Status.SENT: 3})
        else:
            status = self.pick({
                Quote.Status.DRAFT: 25, Quote.Status.SENT: 25, Quote.Status.ACCEPTED: 45, Quote.Status.REJECTED: 5,
            })
        quote = Quote(
            customer=vehicle.customer, vehicle=vehicle, issue_date=issue_date, status=status,
            valid_until=issue_date + timedelta(days=30),
            notes=self.rng.choice(data.NOTES) if self.rng.random() < 0.2 else "",
        )
        quote.apply_customer_insurer()
        quote.save()

        lines = []
        for code, quantity in self.rng.choice(data.JOBS):
            item = self.catalog[code]
            lines.append(QuoteLine(
                quote=quote, catalog_item=item, description=item.description,
                quantity=Decimal(quantity), unit_price=item.unit_price,
            ))
        QuoteLine.objects.bulk_create(lines)
        return quote

    def create_invoice(self, quote, invoice_date):
        age = (self.today - invoice_date).days
        if age > 60:
            status = self.pick({Invoice.Status.PAID: 94, Invoice.Status.PENDING: 4, Invoice.Status.CANCELLED: 2})
        else:
            status = self.pick({Invoice.Status.PAID: 55, Invoice.Status.PENDING: 45})

        paid_date = None
        if status == Invoice.Status.PAID:
            paid_date = min(invoice_date + timedelta(days=self.rng.randint(0, 35)), self.today)

        invoice = Invoice.objects.create(
            quote=quote, customer=quote.customer, vehicle=quote.vehicle, insurer=quote.insurer,
            issue_date=invoice_date, discount_percent=quote.discount_percent, vat_rate=quote.vat_rate,
            due_date=invoice_date + timedelta(days=Quote.PAYMENT_TERM_DAYS),
            status=status, paid_date=paid_date, notes=quote.notes,
        )
        InvoiceLine.objects.bulk_create(
            InvoiceLine(invoice=invoice, description=line.description, quantity=line.quantity, unit_price=line.unit_price)
            for line in quote.lines.all()
        )
        return invoice

    # Helpers

    def pick(self, weights):
        return self.rng.choices(list(weights), weights=list(weights.values()))[0]

    def fake_dni(self):
        number = self.rng.randint(10_000_000, 79_999_999)
        return f"{number}{DNI_LETTERS[number % 23]}"

    def fake_address(self, city):
        postal_code = data.POSTAL_CODES[city]
        if "{" in postal_code:
            postal_code = postal_code.format(self.rng.randint(1, 16))
        street = self.rng.choice(data.STREETS)
        return {"address": f"{street}, {self.rng.randint(1, 120)}", "postal_code": postal_code, "city": city}

    @staticmethod
    def slug(text):
        replacements = str.maketrans("áéíóúüñÁÉÍÓÚÑ ", "aeiouunAEIOUN-")
        return text.translate(replacements).lower()

    def summary(self):
        quotes = {label: Quote.objects.filter(status=value).count() for value, label in Quote.Status.choices}
        invoices = {label: Invoice.objects.filter(status=value).count() for value, label in Invoice.Status.choices}
        overdue = sum(1 for invoice in Invoice.objects.filter(status=Invoice.Status.PENDING) if invoice.is_overdue)
        return (
            f"Demo data ready: {Customer.objects.count()} customers, {Vehicle.objects.count()} vehicles, "
            f"{ServiceRecord.objects.count()} history records, {CatalogItem.objects.count()} catalog items.\n"
            f"Quotes: {quotes}\nInvoices: {invoices} ({overdue} overdue)"
        )
