# Taller Buga en el Berbés

Aplicación de gestión para un taller mecánico de Vigo (ficticio). Lleva los clientes y sus vehículos, los presupuestos y las facturas en PDF, un panel con la facturación y la importación del historial que venía del sistema antiguo.

Hecha con Django 6, Bootstrap 5 y WeasyPrint. Todo se pinta en el servidor, sin framework de JavaScript.

![Panel](docs/img/panel.webp)

## Qué hace

- **Clientes y vehículos.** Particulares o empresas, cada uno con sus vehículos y su aseguradora. La ficha del vehículo junta en un solo historial sus facturas y las reparaciones importadas.
- **Presupuestos.** Líneas libres o sacadas del catálogo, descuento de la aseguradora y estados (borrador, enviado, aceptado, rechazado). Un presupuesto aceptado se convierte en factura con un clic.
- **Facturas.** Vencimiento a 30 días, marca de cobro con fecha y aviso de las vencidas. Presupuestos y facturas se descargan en PDF.
- **Panel.** Facturación de los últimos 12 meses, lo cobrado frente a lo pendiente y la lista de facturas vencidas.
- **Importación de historial.** Sube un CSV del sistema antiguo, limpia los datos y enseña un informe línea a línea. Se puede probar sin guardar nada.

## Capturas

| | |
|---|---|
| ![Inicio de sesión](docs/img/login.webp) | ![Lista de presupuestos](docs/img/presupuestos.webp) |
| Inicio de sesión | Presupuestos con filtro por estado |
| ![Presupuesto](docs/img/presupuesto.webp) | ![Factura](docs/img/factura.webp) |
| Presupuesto con descuento de aseguradora | Factura pendiente de cobro |
| ![Vehículo](docs/img/vehiculo.webp) | ![Importación](docs/img/importacion.webp) |
| Ficha de vehículo con su historial | Informe de una importación de prueba |

## Ponerlo en marcha en local

Hace falta Python 3.12 o superior. Los pasos están probados en Ubuntu (también vale WSL).

### 1. Dependencias

```bash
git clone https://github.com/mariarodriguezgarcia89/taller-buga.git
cd taller-buga
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

WeasyPrint necesita Pango para generar los PDF:

```bash
sudo apt install libpango-1.0-0 libpangoft2-1.0-0
```

### 2. Variables de entorno

```bash
cp .env.example .env
```

| Variable | Para qué sirve |
|---|---|
| `DEBUG` | `True` en local. |
| `SECRET_KEY` | Clave de Django. En local vale cualquier texto largo. |
| `ALLOWED_HOSTS` | Hosts permitidos, separados por comas. |
| `DATABASE_URL` | Base de datos. Si no la defines, usa SQLite (`db.sqlite3`). |
| `DEMO_USERNAME`, `DEMO_PASSWORD` | Opcionales. Cuenta de demo que aparece en la pantalla de inicio de sesión. |

### 3. Base de datos

Sin tocar nada, la aplicación usa SQLite y no hay que instalar nada más.

Para usar PostgreSQL, crea la base y apunta `DATABASE_URL` a ella:

```bash
sudo -u postgres createuser --pwprompt taller
sudo -u postgres createdb --owner taller taller_buga
```

```ini
# .env
DATABASE_URL=postgres://taller:tu-contraseña@localhost:5432/taller_buga
```

### 4. Migraciones y datos de ejemplo

```bash
python manage.py migrate
python manage.py seed_demo         # clientes, vehículos, catálogo, presupuestos y facturas
python manage.py createsuperuser   # tu usuario para entrar
python manage.py runserver
```

La aplicación queda en http://127.0.0.1:8000.

`seed_demo` siempre genera los mismos datos, así que la demo se ve igual cada vez. Si la base ya tiene datos no hace nada; con `--reset` los borra y los vuelve a crear (los usuarios se mantienen).

Si has rellenado `DEMO_USERNAME` y `DEMO_PASSWORD`, crea esa cuenta con:

```bash
python manage.py ensure_demo_user
```

### 5. Importar el historial antiguo

Hay un CSV de ejemplo en [`demo/historial_taller_antiguo.csv`](demo/historial_taller_antiguo.csv), con errores puestos a propósito. Se puede subir desde **Clientes → Importar historial** o desde la terminal:

```bash
python manage.py import_history demo/historial_taller_antiguo.csv --dry-run   # solo comprueba
python manage.py import_history demo/historial_taller_antiguo.csv             # guarda
```

### 6. Tests

```bash
pytest
```

Hay 137 tests: modelos, cálculos, vistas, PDF, importación y comandos.

## Decisiones técnicas

### Modelo de datos

```
Insurer ─┐
         ├─< Customer ─< Vehicle ─< ServiceRecord   (historial importado)
         │                  │
         └──────────── Quote ─< QuoteLine >─ CatalogItem
                         │ 1:1
                       Invoice ─< InvoiceLine
```

- **Presupuesto y factura comparten una clase base abstracta** (`BillingDocument`): número, fechas, cliente, vehículo, aseguradora, descuento, IVA y el cálculo de totales. Cada uno añade solo lo suyo: estados y validez en el presupuesto; vencimiento y cobro en la factura. Son dos tablas distintas porque tienen ciclos de vida diferentes y una factura no debe cambiar aunque se toque el presupuesto.
- **La factura copia los datos del presupuesto**, también las líneas. Así el documento emitido no depende de cambios posteriores en el catálogo ni en la aseguradora. La relación es 1:1 (`OneToOneField` con `PROTECT`): un presupuesto solo se factura una vez y no se puede borrar si tiene factura.
- **Las líneas del presupuesto guardan descripción y precio**, aunque vengan del catálogo. El catálogo solo sirve para rellenarlas.
- **El descuento de la aseguradora se copia al presupuesto** al guardarlo, en lugar de leerse siempre de la aseguradora. Si mañana cambia su porcentaje, los documentos antiguos no se mueven.
- **Los estados tienen transiciones explícitas** (`ALLOWED_TRANSITIONS`). Un presupuesto aceptado o rechazado ya no cambia, y solo se editan los borradores.
- **El historial importado va en su propia tabla** (`ServiceRecord`) y no se convierte en facturas falsas. Son datos de otro sistema, sin líneas ni IVA desglosado.

### Cálculo de totales

Los totales no se guardan: se calculan como propiedades a partir de las líneas, así nunca hay un total desincronizado.

```
importe de línea = cantidad × precio unitario            (redondeado)
subtotal         = suma de importes de línea
descuento        = subtotal × % descuento                (redondeado)
base imponible   = subtotal − descuento
IVA              = base imponible × % IVA                (redondeado)
total            = base imponible + IVA
```

Todo es `Decimal`, nunca `float`, y se redondea a céntimos con `ROUND_HALF_UP` (el redondeo comercial de toda la vida) en cada paso donde aparece un importe nuevo. Así lo que se ve en pantalla y en el PDF cuadra al céntimo con la suma de las líneas.

### Numeración

Cada documento recibe un número correlativo por año y tipo al guardarse por primera vez: `P-2026-0001` para presupuestos y `F-2026-0001` para facturas. El número no se puede editar.

### Importación

El importador limpia teléfonos, matrículas, fechas, importes y estados, y reconoce clientes por email o teléfono y vehículos por matrícula, así que subir el mismo archivo dos veces no duplica nada. Cada fila va en su propio *savepoint*: una fila mala se rechaza con su motivo sin tumbar las demás. El modo de prueba hace la importación entera dentro de una transacción y la deshace al final, de modo que el informe es exactamente lo que pasaría de verdad.

### Otras

- **Sin React.** Son pantallas de gestión con formularios y tablas, y las vistas basadas en clases de Django lo resuelven con menos piezas. La aplicación entera exige inicio de sesión (`LoginRequiredMiddleware`).
- **PDF con WeasyPrint**, a partir de una plantilla de Django con su CSS dentro: se maqueta con HTML y CSS como el resto de la aplicación, sin otra herramienta de informes.
- **Configuración por variables de entorno** con `django-environ`. Ningún secreto vive en el repositorio.

## Limitaciones conocidas

- **Numeración y concurrencia.** El siguiente número se calcula a partir del último guardado. Si dos personas guardan una factura en el mismo instante, podrían recibir el mismo número; la restricción `unique` de la base de datos lo frena con un error, pero no lo reintenta. Para varios usuarios a la vez haría falta un contador con bloqueo (`select_for_update`) o una secuencia de PostgreSQL.
- **Sin facturas rectificativas.** Una factura emitida no se puede corregir. El modelo contempla el estado «anulada» (y el panel no la cuenta), pero no hay pantalla para anular ni rectificativas que la sustituyan con su propia serie, como pide la normativa.
- **Descuento al editar un borrador.** Al guardar un presupuesto se vuelve a copiar el descuento actual de la aseguradora, así que si este cambió entre medias, el borrador se actualiza con el nuevo.
- **Sin Verifactu ni envío por email.** Los PDF se descargan; no se envían ni se registran en la Agencia Tributaria.
- **Un solo taller y un solo tipo de usuario.** No hay roles ni permisos por pantalla.

## Despliegue

El proyecto está preparado para publicarse, aunque todavía no hay una demo online.

- **Imagen:** `Dockerfile`, servida con gunicorn. WhiteNoise sirve los estáticos.
- **Arranque:** `bin/start.sh` aplica las migraciones, carga los datos de ejemplo si la base está vacía y crea la cuenta de demo.
- **Infraestructura:** `render.yaml` define el servicio web en Render. La base de datos es Postgres en Neon.
- **Reseteo nocturno:** `.github/workflows/reset-demo.yml` restaura los datos de la demo. De momento solo se lanza a mano; la programación nocturna se activa cuando la demo esté online.
