# Taller Buga en el Berbés

Aplicación de gestión para un taller mecánico (ficticio) de Vigo: clientes, vehículos, presupuestos, facturas en PDF, panel de facturación e importación de historiales en CSV.

Hecha con Django 6, Bootstrap 5 y WeasyPrint.

## Ejecutarlo en local

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python manage.py migrate
python manage.py seed_demo          # clientes, vehículos, presupuestos y facturas de ejemplo
python manage.py createsuperuser
python manage.py runserver
```

Para generar los PDF, WeasyPrint necesita Pango (en Ubuntu: `sudo apt install libpango-1.0-0 libpangoft2-1.0-0`).

Para lanzar los tests:

```bash
pytest
```

Si defines `DEMO_USERNAME` y `DEMO_PASSWORD` en `.env` y ejecutas `python manage.py ensure_demo_user`, la pantalla de inicio de sesión muestra esa cuenta con un botón para entrar.

## Despliegue

El proyecto está preparado para publicarse, aunque todavía no hay una demo online.

- **Imagen:** `Dockerfile`, servida con gunicorn. WhiteNoise sirve los estáticos.
- **Arranque:** `bin/start.sh` aplica las migraciones, carga los datos de ejemplo si la base está vacía y crea la cuenta de demo.
- **Infraestructura:** `render.yaml` define el servicio web en Render. La base de datos es Postgres en Neon.
- **Reseteo nocturno:** `.github/workflows/reset-demo.yml` restaura los datos de la demo. De momento solo se lanza a mano; la programación nocturna se activa cuando la demo esté online.
