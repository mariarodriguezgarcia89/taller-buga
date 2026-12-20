"""Fictional demo data for the seed_demo command.

Every person, company, phone, email and tax ID here is invented. Street names
are real Vigo streets so the demo feels local, but the addresses are made up.
"""

from decimal import Decimal as D

# name, phone, email, discount %
INSURERS = [
    ("Mutua Ría de Vigo", "986 100 200", "siniestros@mutuaria.example", D("15")),
    ("Seguros Atlántico Galego", "981 300 400", "talleres@atlanticogalego.example", D("10")),
    ("Aseguradora Illas Cíes", "986 500 600", "peritos@illascies.example", D("12")),
]

# code, description, category, unit price
CATALOG = [
    ("MO-01", "Mano de obra (hora)", "labour", D("45.00")),
    ("MO-02", "Diagnosis electrónica", "labour", D("39.00")),
    ("MO-03", "Alineado de dirección", "labour", D("49.90")),
    ("MO-04", "Equilibrado de ruedas (4)", "labour", D("24.00")),
    ("MO-05", "Carga de aire acondicionado", "labour", D("69.00")),
    ("MO-06", "Pre-ITV y revisión general", "labour", D("35.00")),
    ("ACE-01", "Cambio de aceite y filtro", "part", D("79.90")),
    ("ACE-02", "Filtro de aire", "part", D("18.50")),
    ("ACE-03", "Filtro de habitáculo", "part", D("16.90")),
    ("ACE-04", "Filtro de combustible", "part", D("32.00")),
    ("FRE-01", "Pastillas de freno delanteras", "part", D("64.90")),
    ("FRE-02", "Discos de freno delanteros (par)", "part", D("98.00")),
    ("FRE-03", "Líquido de frenos", "part", D("21.50")),
    ("NEU-01", "Neumático 205/55 R16", "part", D("82.00")),
    ("BAT-01", "Batería 60 Ah", "part", D("119.00")),
    ("DIS-01", "Kit de distribución con bomba de agua", "part", D("289.00")),
    ("EMB-01", "Kit de embrague", "part", D("345.00")),
    ("AMO-01", "Amortiguador delantero", "part", D("87.50")),
    ("ESC-01", "Escobillas limpiaparabrisas (par)", "part", D("24.90")),
    ("LUZ-01", "Lámpara H7", "part", D("9.90")),
]

# Typical jobs: catalog code and quantity per line.
JOBS = [
    [("ACE-01", 1), ("ACE-02", 1), ("ACE-03", 1), ("MO-01", D("0.5"))],
    [("ACE-01", 1), ("MO-01", D("0.5"))],
    [("FRE-01", 1), ("FRE-02", 1), ("FRE-03", 1), ("MO-01", D("1.5"))],
    [("FRE-01", 1), ("MO-01", 1)],
    [("NEU-01", 4), ("MO-04", 1), ("MO-03", 1)],
    [("NEU-01", 2), ("MO-04", 1)],
    [("DIS-01", 1), ("MO-01", 4)],
    [("EMB-01", 1), ("MO-01", 5)],
    [("BAT-01", 1), ("MO-02", 1)],
    [("MO-05", 1), ("ACE-03", 1)],
    [("AMO-01", 2), ("MO-01", 2), ("MO-03", 1)],
    [("MO-06", 1), ("LUZ-01", 2), ("ESC-01", 1)],
    [("MO-02", 1), ("ACE-04", 1), ("MO-01", 1)],
]

# Short description for the imported (pre-app) service history.
HISTORY_JOBS = [
    ("Revisión y cambio de aceite", D("95")),
    ("Cambio de pastillas de freno", D("140")),
    ("Cambio de neumáticos delanteros", D("190")),
    ("Cambio de batería", D("150")),
    ("Carga de aire acondicionado", D("70")),
    ("Cambio de correa de distribución", D("480")),
    ("Pre-ITV", D("45")),
]

# Individuals: first name, last name, phone, city, insurer index or None, vehicles.
# Vehicles: plate, make, model, year, mileage.
INDIVIDUALS = [
    ("Lucía", "Otero Fernández", "600 123 456", "Vigo", 0, [("1234BCD", "Seat", "Ibiza", 2017, 98000)]),
    ("Xoán", "Comesaña Pereira", "611 204 388", "Vigo", None, [("4821FHK", "Volkswagen", "Golf", 2015, 154000)]),
    ("Antía", "Lorenzo Dávila", "622 318 907", "Cangas", 1, [("7315GJL", "Peugeot", "208", 2020, 42000)]),
    ("Brais", "Martínez Soliño", "633 410 552", "Vigo", None, [
        ("2096DKS", "Renault", "Clio", 2012, 188000),
        ("5531LMP", "Dacia", "Duster", 2022, 31000),
    ]),
    ("Uxía", "Figueroa Alonso", "644 527 019", "Redondela", 2, [("9087HRT", "Citroën", "C3", 2019, 67000)]),
    ("Manuel", "Estévez Pazos", "655 631 274", "Vigo", None, [("3348CBN", "Ford", "Focus", 2010, 231000)]),
    ("Carme", "Rial Bouzón", "666 742 830", "Baiona", 0, [("6612JKV", "Toyota", "Corolla", 2021, 45000)]),
    ("Iago", "Fernández Riobó", "677 853 146", "Vigo", None, [("8173KPW", "Kia", "Ceed", 2023, 18000)]),
    ("Noa", "Vázquez Lago", "688 964 581", "Nigrán", None, [("1459GTZ", "Opel", "Corsa", 2018, 76000)]),
    ("Ramón", "Gil Freire", "699 175 623", "Vigo", 1, [
        ("5720FBX", "Audi", "A4", 2016, 142000),
        ("2268LDR", "Mini", "Cooper", 2022, 22000),
    ]),
    ("Sabela", "Domínguez Costas", "610 286 734", "Moaña", None, [("6935HMS", "Hyundai", "i30", 2019, 58000)]),
    ("Diego", "Pérez Barreiro", "620 397 845", "Vigo", None, [("4107DRW", "BMW", "Serie 1", 2013, 167000)]),
    ("Rosa", "Iglesias Carballo", "630 408 956", "Vigo", 2, [("3876KBL", "Nissan", "Qashqai", 2021, 39000)]),
    ("Pablo", "Abalde Rey", "640 519 067", "O Porriño", None, [("7742JSF", "Skoda", "Octavia", 2020, 88000)]),
    ("Marta", "Castro Villar", "650 620 178", "Vigo", None, [("9351CZP", "Fiat", "500", 2011, 121000)]),
    ("Andrés", "Sobrino Lema", "660 731 289", "Vigo", 0, [("2584GHN", "Mazda", "CX-5", 2018, 99000)]),
]

# Companies: name, phone, city, insurer index or None, vehicles.
COMPANIES = [
    ("Transportes Bouzas S.L.", "986 234 567", "Vigo", 0, [
        ("5678XYZ", "Renault", "Master", 2016, 286000),
        ("3190KTV", "Iveco", "Daily", 2021, 142000),
        ("8045LBC", "Ford", "Transit", 2023, 61000),
    ]),
    ("Pescados O Berbés S.L.", "986 345 678", "Vigo", None, [
        ("4462HZD", "Citroën", "Jumpy", 2019, 173000),
        ("7703JWB", "Peugeot", "Partner", 2020, 128000),
    ]),
    ("Taxis Areal S.L.", "986 456 789", "Vigo", 1, [
        ("1185LFG", "Toyota", "Prius+", 2022, 210000),
        ("6627KZR", "Skoda", "Superb", 2021, 265000),
    ]),
    ("Reformas Teis S.L.", "986 567 890", "Vigo", None, [("2913GPB", "Volkswagen", "Caddy", 2017, 199000)]),
    ("Panadería O Calvario S.L.", "986 678 901", "Vigo", None, [("8854FTL", "Renault", "Kangoo", 2014, 236000)]),
    ("Mensaxería Coia Express S.L.", "986 789 012", "Vigo", 2, [
        ("3527KJM", "Nissan", "NV200", 2021, 117000),
        ("9960LGS", "Fiat", "Doblò", 2023, 49000),
    ]),
]

STREETS = [
    "Rúa do Príncipe", "Avenida de Castelao", "Rúa Urzaiz", "Gran Vía", "Rúa de Pi i Margall",
    "Avenida de Samil", "Rúa Toledo", "Rúa de López Mora", "Avenida da Florida", "Rúa Jacinto Benavente",
]

POSTAL_CODES = {
    "Vigo": "362{:02d}", "Cangas": "36940", "Redondela": "36800", "Baiona": "36300",
    "Nigrán": "36350", "Moaña": "36950", "O Porriño": "36400",
}

NOTES = [
    "Cliente pide aviso por WhatsApp cuando esté listo.",
    "Recoge el coche por la tarde.",
    "Revisar también ruido en la suspensión trasera.",
    "Pieza pedida al proveedor, llega en 48 h.",
    "Vehículo de sustitución no necesario.",
]
