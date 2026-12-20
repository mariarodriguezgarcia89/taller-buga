# Demo data

`python manage.py seed_demo` fills the database with fictional customers, vehicles, quotes and invoices. Use `--reset` to wipe that data and seed again. Users are not touched.

`historial_taller_antiguo.csv` is a deliberately messy export of the garage's old records, for trying the importer. Every row is fictional. It contains:

- Phones in several formats: `+34 600123456`, `600-12-34-56`, `0034 677 55 44 33`.
- Plates with spaces, hyphens and lowercase letters, and makes written in different ways (`VW` / `Volkswagen`).
- Dates as `dd/mm/yyyy`, `yyyy-mm-dd` and `d/m/yy`.
- Amounts as `95,00`, `149.90`, `1.240,00 €` and with extra spaces.
- Free-text statuses: `Pagado`, `COBRADO`, `ok`, `pte cobro`, `Pendiente de pago`.
- Customers who are already in the demo (matched by phone or email), and an exact duplicate row.
- Rows that should be rejected: an impossible date, a date that is not a date, a missing plate, a missing or negative amount, no phone or email, and an unknown status. There is also a blank line.

Import it from **Clientes → Importar historial**, or from the shell:

```bash
python manage.py import_history demo/historial_taller_antiguo.csv --dry-run
```

Leave out `--dry-run` to save. Importing the same file again creates nothing new.
