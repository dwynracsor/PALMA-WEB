# PALMA WEB (POS Fruver)

MVP web de punto de venta para fruver (frutas/verduras) con inventario y compras, basado en Django + MySQL.

## Stack
- Python 3.13 / 3.12
- Django 5.2 LTS + Django Ninja
- MySQL 8.4 (InnoDB, utf8mb4)
- Frontend: HTML + Tailwind CDN + JavaScript (fetch API)

## Módulos implementados (base)
- Auth por sesión con roles (`ADMIN`, `CAJERO`)
- POS/Caja: apertura/cierre de caja, búsqueda de productos, escaneo por código de barras (HID), venta por peso (g/kg) y por unidad, carrito mixto, cobro en efectivo, cambio, ticket en pantalla
- Inventario: consulta de stock/alertas, merma (solo admin), movimientos
- Compras/proveedores: registro básico de proveedores y compras (entrada de stock)
- Seed de datos demo

## Requisitos
- Python 3.12+
- MySQL 8.4+ (o usar SQLite solo para pruebas locales)

## Instalación (Windows / PowerShell)
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

Configura `.env` con tu MySQL:
```env
DB_ENGINE=mysql
DB_NAME=palma_db
DB_USER=root
DB_PASSWORD=tu_password
DB_HOST=127.0.0.1
DB_PORT=3306
```

Crea la base de datos en MySQL:
```sql
CREATE DATABASE palma_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
```

Ejecuta migraciones y seed:
```powershell
python manage.py migrate
python manage.py seed_palma
python manage.py runserver
```

Abrir: http://127.0.0.1:8000/

## Usuarios demo (seed)
- Admin: `admin` / `admin123`
- Cajero: `cajero` / `cajero123`

## Prueba rápida (SQLite, sin MySQL)
```powershell
$env:DB_ENGINE='sqlite'
python manage.py migrate
python manage.py seed_palma
python manage.py runserver
```

## Flujo POS
1. Iniciar sesión (cajero/admin).
2. Abrir caja con monto inicial.
3. Escanear código de barras o buscar producto.
4. Si es producto por peso: ingresar gramos/kg (báscula HID o manual).
5. Si es unidad: se agrega al carrito.
6. Ingresar efectivo recibido y cobrar.
7. Se registra factura + detalle + movimiento de inventario y se muestra ticket.

## Notas de hardware
- Lector de barras: modo teclado/HID (enfocar campo "Código de barras").
- Báscula: MVP por ingreso manual o báscula en modo teclado; Web Serial como mejora futura.

## Estructura
- `backend/` Django apps (usuarios, productos, inventario, ventas, compras)
- `frontend/templates` vistas HTML
- `frontend/static` JS/CSS/imágenes
- `db/` referencia SQL
