# PALMA WEB (POS Fruver)

MVP web de punto de venta para fruver (frutas/verduras) con inventario y compras, basado en Django + MySQL.

## Stack
- Python 3.13 / 3.12
- Django 5.2 LTS + Django Ninja
- MySQL 8.4 (InnoDB, utf8mb4)
- Frontend: HTML + Tailwind CDN + JavaScript (fetch API)

## Módulos implementados (base)
- Auth por sesión con roles (`ADMIN`, `CAJERO`) y permisos granulares por módulo/acción
- POS/Caja: apertura/cierre de caja, búsqueda de productos, escaneo por código de barras (HID), venta por peso (g/kg) y por unidad, carrito mixto, cobro en efectivo, cambio, ticket en pantalla
- Inventario: consulta de stock/alertas, merma (el admin descuenta directo; el empleado deja la merma pendiente de aprobación), movimientos
- Compras/proveedores: registro básico de proveedores y compras (entrada de stock)
- Usuarios: listado, creación, edición, cambio de contraseña y desactivación (baja lógica) desde `cuenta.html`
- Catálogo público: `/catalogo/` con búsqueda, filtros, precio y disponibilidad; ficha estable por SKU en `/producto/{sku}/` con QR e imagen opcional
- Promociones simples: CRUD admin en `/promociones/` (porcentaje o precio especial, vigencia), precio vigente único compartido por POS y catálogo, y promoción aplicada registrada en la venta
- Pedidos digitales: API pública para crear pedidos con reserva transaccional (60 min), panel interno `/pedidos/` con cambio de estado, expiración automática (`expirar_reservas`) y descuento de stock al entregar
- Pago de prueba (simulado): endpoint interno para marcar pago APROBADO/PENDIENTE/RECHAZADO (`es_prueba=true`, sin datos reales); rechazado cancela y libera reserva
- Reportes admin: `/reportes/` con ventas por rango, inventario (bajo/sin stock y valor estimado), mermas y pedidos por estado
- Seed de datos demo y catálogo completo de permisos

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
- `frontend/templates` vistas HTML canónicas (Django las sirve desde aquí)
- `frontend/static` JS/CSS/imágenes
- `db/schema.sql` referencia SQL del modelo
- `db.sqlite3` base local de desarrollo (ignorada por git)
- `tests/` pruebas automatizadas
- `documentacion_guias/` documentación de planificación y requerimientos

> Los prototipos HTML que estaban en la raíz (`caja.html`, `login.html`, etc.) fueron eliminados: no se usaban en runtime. La única fuente de vistas es `frontend/templates`.

## Documentación de planificación (Fase 0)
- `documentacion_guias/POTS_Fase0_Definicion_PMV.md` — alcance, reglas de negocio, flujos demo y definición de terminado.
- `documentacion_guias/POTS_Fase0_Inventario_Tecnico.md` — modelos, endpoints, interfaces, convenciones y brechas.
- `documentacion_guias/POTS_Fase0_Checklist_Pruebas.md` — guion de pruebas manuales y evidencias.
- `documentacion_guias/POTS_Backlog_Priorizado.md` — backlog por fases, dependencias y sprint 1.

## Pruebas automatizadas
```powershell
python -m pytest tests
```

El `pytest.ini` de la raíz configura `backend.config.settings` y SQLite para las pruebas.

## Estado del PMV
Implementado (Fases 1–6, base técnica): auth/roles, permisos granulares por endpoint, compras, inventario/Kardex, POS/caja, mermas y ajustes, CRUD real de usuarios, validación de productos, idempotencia en ventas/compras, catálogo público con ficha por SKU/QR, promociones simples con precio vigente compartido, pedidos digitales con reserva de inventario, pago de prueba simulado y reportes admin (ventas, inventario, mermas, pedidos).

Pendiente operativo para cierre formal: ejecutar DF-01..DF-08 con evidencias, completar checklist de aceptación y demo reproducible.

