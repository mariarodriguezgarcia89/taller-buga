from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from customers.importer import import_history

LABELS = {"imported": "IMPORTADA", "skipped": "OMITIDA", "rejected": "RECHAZADA"}


class Command(BaseCommand):
    help = "Import service history from the old system's CSV export (semicolon separated)."

    def add_arguments(self, parser):
        parser.add_argument("path", type=Path)
        parser.add_argument("--dry-run", action="store_true", help="Check the file without saving anything.")

    def handle(self, *args, path, dry_run, **options):
        if not path.is_file():
            raise CommandError(f"File not found: {path}")
        try:
            report = import_history(path.read_bytes(), dry_run=dry_run)
        except ValueError as error:
            raise CommandError(str(error))

        styles = {"imported": self.style.SUCCESS, "skipped": self.style.WARNING, "rejected": self.style.ERROR}
        for row in report.rows:
            label = styles[row.outcome](f"{LABELS[row.outcome]:<10}")
            self.stdout.write(f"Línea {row.line:>3}  {label} {row.summary} — {row.message}")

        self.stdout.write("")
        self.stdout.write(
            f"Importadas: {report.imported} · Omitidas: {report.skipped} · Rechazadas: {report.rejected} "
            f"· Clientes nuevos: {report.created_customers} · Vehículos nuevos: {report.created_vehicles}"
        )
        if dry_run:
            self.stdout.write(self.style.WARNING("Prueba sin guardar: no se ha cambiado nada."))
