# Taller Buga en el Berbés

Aplicación de gestión para un taller mecánico (ficticio) de Vigo: clientes, vehículos, presupuestos, facturas en PDF, panel de facturación e importación de historiales en CSV.

Hecha con Django 6, Bootstrap 5 y WeasyPrint.

## Demo

La demo pública se publica en Render. En la pantalla de inicio de sesión hay un botón para entrar con la cuenta de demo:

| Usuario | Contraseña |
|---|---|
| `demo` | `berbes-2026` |

Los datos son ficticios. Se restauran cada noche, así que puedes crear, editar y borrar lo que quieras.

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

## Despliegue

- **Imagen:** `Dockerfile`, servida con gunicorn. WhiteNoise sirve los estáticos.
- **Arranque:** `bin/start.sh` aplica las migraciones, carga los datos de ejemplo si la base está vacía y crea la cuenta de demo.
- **Infraestructura:** `render.yaml` define el servicio web en Render. La base de datos es Postgres en Neon.
- **Reseteo nocturno:** `.github/workflows/reset-demo.yml` restaura los datos cada noche.
