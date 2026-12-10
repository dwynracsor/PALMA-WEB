# POTS — Fase 0: Inventario técnico y convenciones

> **Propósito:** dejar un mapa verificable de lo que ya existe en el repositorio, lo que falta para el PMV y las convenciones que deben respetar las siguientes fases.
> **Fecha:** 2026-12-09
> **Alcance:** `backend/`, `frontend/`, `tests/` y base de datos.

---

## 1. Stack y estructura

| Elemento | Implementación actual |
|---|---|
| Lenguaje | Python 3.12 / 3.13 |
| Framework | Django 5.2 + Django Ninja |
| Base de datos | MySQL 8.4 en producción; SQLite para pruebas (`DB_ENGINE=sqlite`) |
| Frontend | HTML + Tailwind CDN + JavaScript `fetch` |
| Autenticación | Sesión Django + CSRF |
| Pruebas | pytest + pytest-django |
| Estructura | `backend/apps/*`, `frontend/templates`, `frontend/static`, `tests/`, `documentacion_guias/` |

### 1.1 Apps existentes

| App | Responsabilidad | Estado |
|---|---|---|
| `usuarios` | Empleado, roles, permisos granulares, autorizaciones y auditoría | Implementado con permisos aplicados en endpoints y CRUD de usuarios |
| `productos` | Categorías, proveedores y productos | Implementado |
| `inventario` | Stock, movimientos (Kardex), mermas y ajustes | Implementado |
| `ventas` | Caja, factura, pagos, anulaciones y devoluciones | Implementado |
| `compras` | Proveedores y compras/recepción | Implementado |
| `pedidos` | Pedidos digitales, reservas y pago de prueba | **No existe** |
| `promociones` | Promociones y precio vigente | **No existe** |
| `reportes` | Reportes básicos | **No existe** |

> **Vistas:** la única fuente de templates es `frontend/templates`. Los HTML que estaban en la raíz eran prototipos con JS inline y fueron eliminados; Django nunca los sirvió. Los logos también viven solo en `frontend/static/img`.

---

## 2. Modelo de datos actual

### 2.1 Usuarios y seguridad

| Modelo | Campos clave | Notas |
|---|---|---|
| `Empleado` | `username`, `nombre_completo`, `rol` (`ADMIN`/`CAJERO`), `pin_hash`, intentos fallidos, bloqueo, `session_timeout_minutes` | Extiende `AbstractUser`; `es_admin` es propiedad |
| `Permiso` | `modulo`, `accion` | Catálogo de permisos granulares |
| `UsuarioPermiso` | `usuario`, `permiso`, `concedido_por` | Asignación por usuario |
| `AutorizacionSensible` | solicitante, autorizador, tipo, detalle, valor, motivo, resultado, referencia | Auditoría de autorizaciones |
| `AuditoriaEvento` | usuario, acción, descripción, metadata | Auditoría general |

### 2.2 Catálogo

| Modelo | Campos clave | Notas |
|---|---|---|
| `Categoria` | `nombre_categoria` | Única |
| `Proveedor` | `nombre_empresa`, `nit`, contacto, `activo` | — |
| `Producto` | `sku_codigo_barras`, `nombre_producto`, categoría, proveedor principal, `tipo_venta` (`PESO`/`UNIDAD`), `unidad_medida` (`G`/`KG`/`UND`), `precio_venta`, `imagen_url`, `contenido_neto_g`, `stock_minimo`, `activo` | Precio por KG para peso o por UND para unidad; imagen pública opcional |
| `Promocion` | producto, tipo (`PORCENTAJE`/`PRECIO_ESPECIAL`), valor, fecha_inicio, fecha_fin, activa, creada_por | Promoción simple por producto; vigencia y validación en modelo/servicio |

### 2.3 Inventario

| Modelo | Campos clave | Notas |
|---|---|---|
| `Inventario` | producto (1:1), `stock_actual` | Stock en unidad base: G o UND |
| `MovimientoInventario` | producto, tipo (`VENTA`/`COMPRA`/`MERMA`/`AJUSTE`/`ANULACION`), dirección, cantidad, `stock_antes`, `stock_despues`, motivo, empleado, factura/compra, fecha | Kardex inmutable |
| `Merma` | producto, cantidad, unidad, motivo, estado (`PENDIENTE`/`APROBADA`/`RECHAZADA`), solicitado_por, resuelto_por, movimiento | Flujo de aprobación |

### 2.4 Ventas y caja

| Modelo | Campos clave | Notas |
|---|---|---|
| `CajaSesion` | empleado, apertura/cierre, montos, estado | Una caja abierta por empleado |
| `MovimientoCaja` | sesión, tipo (`INGRESO`/`RETIRO`), monto, motivo, autorizado_por | Retiros requieren autorización |
| `Cliente` | nombre, documento, teléfono, email, dirección | Consumidor final por defecto |
| `Factura` | número, sesión, empleado, cliente, subtotal, descuento, total, método de pago, montos, estado, anulación | — |
| `DetalleFactura` | factura, producto, cantidad, unidad, precio aplicado, `precio_base`, `promocion`, `descuento_promocion`, subtotal | Conserva la promoción aplicada en la venta |
| `Pago` | factura, método, monto, estado, referencia | Estados aprobado/pendiente/rechazado |
| `Devolucion` / `DetalleDevolucion` | factura, motivo, total, productos, `vendible` | Reingresa stock solo si `vendible=True` |

### 2.5 Compras

| Modelo | Campos clave | Notas |
|---|---|---|
| `FacturaCompra` | número proveedor, proveedor, empleado, fecha, total | — |
| `DetalleCompra` | compra, producto, cantidad, unidad, costo, subtotal | Aumenta stock al confirmar |

---

## 3. Inventario de endpoints

Prefijo: `/api/`. Autenticación por sesión; los métodos mutantes requieren CSRF.

### 3.1 Autenticación y usuarios (`/api/auth`)

| Método | Ruta | Acceso | Estado |
|---|---|---|---|
| GET | `/auth/csrf` | Público | Implementado |
| POST | `/auth/login` | Público | Implementado |
| POST | `/auth/logout` | Autenticado | Implementado |
| GET | `/auth/me` | Autenticado | Implementado |
| GET | `/auth/permisos` | `USUARIOS:VER` | Implementado |
| POST | `/auth/permisos` | `USUARIOS:EDITAR` | Implementado |
| GET | `/auth/usuarios` | `USUARIOS:VER` | Implementado |
| POST | `/auth/usuarios` | `USUARIOS:CREAR` | Implementado |
| GET | `/auth/usuarios/{id}` | `USUARIOS:VER` | Implementado |
| PUT | `/auth/usuarios/{id}` | `USUARIOS:EDITAR` | Implementado |
| DELETE | `/auth/usuarios/{id}` | `USUARIOS:ELIMINAR` | Implementado (baja lógica) |
| GET | `/auth/usuarios/{id}/permisos` | Autenticado / `USUARIOS:VER` | Implementado |
| PUT | `/auth/usuarios/{id}/permisos` | `USUARIOS:EDITAR` | Implementado |

> **Fase 1:** `cuenta.html` consume la API real de usuarios; la baja de usuarios es lógica (`is_active=False`) y se protege al último administrador activo.

### 3.2 Productos

| Método | Ruta | Acceso | Estado |
|---|---|---|---|
| GET | `/categorias` | `PRODUCTOS:VER` | Implementado |
| GET | `/productos` | `PRODUCTOS:VER` | Implementado |
| GET | `/productos/barcode/{sku}` | `PRODUCTOS:VER` | Implementado |
| GET | `/productos/{id}` | `PRODUCTOS:VER` | Implementado |
| POST | `/productos` | `PRODUCTOS:CREAR` | Implementado con `full_clean()` |
| PUT | `/productos/{id}` | `PRODUCTOS:EDITAR` | Implementado con `full_clean()` |

### 3.3 Inventario

| Método | Ruta | Acceso | Estado |
|---|---|---|---|
| GET | `/inventario` | `INVENTARIO:VER` | Implementado |
| POST | `/inventario/merma` | `MERMAS:CREAR` | Implementado (pendiente de aprobación salvo `MERMAS:AUTORIZAR`) |
| GET | `/inventario/mermas` | `MERMAS:VER` | Implementado |
| POST | `/inventario/mermas/{id}/aprobar` | `MERMAS:AUTORIZAR` | Implementado |
| POST | `/inventario/mermas/{id}/rechazar` | `MERMAS:AUTORIZAR` | Implementado |
| POST | `/inventario/ajuste` | `INVENTARIO:AUTORIZAR` | Implementado |
| GET | `/inventario/movimientos` | `INVENTARIO:VER` | Implementado |

### 3.4 Ventas y caja

| Método | Ruta | Acceso | Estado |
|---|---|---|---|
| GET | `/caja/actual` | `CAJA:VER` | Implementado |
| POST | `/caja/abrir` | `CAJA:CREAR` | Implementado |
| POST | `/caja/cerrar` | `CAJA:CREAR` | Implementado |
| GET | `/caja/movimientos` | `CAJA:VER` | Implementado |
| POST | `/caja/movimientos` | `CAJA:CREAR` (retiros: `CAJA:AUTORIZAR`) | Implementado |
| POST | `/ventas` | `VENTAS:CREAR` | Implementado con `idempotency_key` |
| GET | `/ventas` | `VENTAS:VER` | Implementado |
| GET | `/ventas/{id}` | `VENTAS:VER` | Implementado |
| POST | `/ventas/{id}/anular` | `VENTAS:EDITAR` (fuera de 5 min: `VENTAS:AUTORIZAR`) | Implementado |
| POST | `/ventas/{id}/devoluciones` | `VENTAS:EDITAR` | Implementado |
| GET | `/ventas/{id}/devoluciones` | `VENTAS:VER` | Implementado |

### 3.5 Compras

| Método | Ruta | Acceso | Estado |
|---|---|---|---|
| GET | `/proveedores` | `COMPRAS:VER` | Implementado |
| POST | `/proveedores` | `COMPRAS:CREAR` | Implementado |
| POST | `/compras` | `COMPRAS:CREAR` | Implementado con `idempotency_key` |
| GET | `/compras` | `COMPRAS:VER` | Implementado |

### 3.6 Catálogo público (sin autenticación)

| Método | Ruta | Acceso | Estado |
|---|---|---|---|
| GET | `/public/catalogo` | Público | Implementado; filtros `q`, `categoria`, `solo_disponibles` |
| GET | `/public/productos/{sku}` | Público | Implementado; 404 si no existe o está inactivo |

> **Fase 2:** ambos endpoints usan la misma fuente de precio (`Producto.precio_venta`) e inventario (`Inventario.stock_actual`) que el POS. La ficha estable es `/producto/{sku}/` y el QR se genera en el navegador apuntando a esa URL.

### 3.7 Endpoints faltantes para el PMV

- Promociones: CRUD admin y precio vigente.
- Pedidos: crear, listar, detalle, cambiar estado, entregar, cancelar.
- Reservas: crear, liberar, expirar.
- Pago de prueba de pedido.
- Reportes: ventas, stock bajo, mermas, pedidos.

---

## 4. Inventario de interfaz (templates y JS)

| Vista | Archivo | Estado | Observaciones |
|---|---|---|---|
| Login | `login.html` + `login.js` | Funcional | Guarda nombre en `sessionStorage` |
| Dashboard admin | `dashboard_admin.html` | Funcional | Menú navega a ventas, inventario, compras y cuenta |
| Dashboard cajero | `dashboard_cajero.html` | Funcional | “VENTAS” → `/caja/`, “INVENTARIOS” → `/inventario/`, “COMPRAS” → `/compras/` |
| POS/Caja | `caja.html` + `caja.js` | Funcional | Carrito mixto, búsqueda/escaneo, efectivo, ticket e idempotencia |
| Inventario | `inventario.html` + `inventario.js` | Funcional | Listado, filtros, alta/edición de producto, merma |
| Compras | `compras.html` + `compras.js` | Funcional | Registro de compra y proveedor, historial e idempotencia |
| Cuenta | `cuenta.html` + `cuenta.js` | Funcional | CRUD de usuarios y permisos contra la API |
| Catálogo público | `catalogo.html` + `catalogo.js` | Funcional | Búsqueda/filtro, disponibilidad, ficha por SKU, QR y URL estable en `/producto/{sku}/` |
| Promociones | — | **No existe** | Fase 3 |
| Pedidos / panel | — | **No existe** | Fase 4 |
| Reportes | — | **No existe** | Fase 6 |

---

## 5. Convenciones técnicas

### 5.1 API

- Prefijo `/api/`.
- Routers Ninja por app; agregados en `backend/config/urls.py`.
- Respuestas JSON; errores con `HttpError(status, "mensaje en español")`.
- Autenticación por sesión; mutaciones requieren `X-CSRFToken` (ya resuelto en `frontend/static/js/api.js`).
- Paginación: los listados actuales recortan a 100/200 registros; para reportes se debe paginar o filtrar.

### 5.2 Permisos

- `require_auth(request)` para operaciones autenticadas.
- `require_permiso(request, modulo, accion)` para permisos granulares; aplicado en todos los endpoints privados de la Fase 1.
- `require_admin(request)` sigue disponible para administración.
- Existe `usuario_tiene_permiso(usuario, modulo, accion)` para reglas adicionales dentro de un flujo.
- Los permisos siempre se validan en el servidor. Los endpoints públicos del catálogo no exponen datos sensibles.

### 5.3 Números y unidades

- Dinero: `DecimalField(max_digits=12, decimal_places=2)`; redondeo a 2 decimales.
- Cantidades: `DecimalField(max_digits=12, decimal_places=3)`.
- Stock base:
  - Producto `PESO`: gramos (`G`); se acepta `KG` en entrada y se normaliza.
  - Producto `UNIDAD`: unidades (`UND`).
- No usar `float` para cálculos monetarios en el backend; el frontend puede formatear, pero el cálculo definitivo es del servidor.

### 5.4 Inventario y transacciones

- Toda modificación de stock pasa por `aplicar_movimiento`.
- Usar `transaction.atomic` y `select_for_update` para ventas, compras, ajustes, reservas y entregas.
- Los movimientos confirmados no se eliminan; se corrigen con movimientos compensatorios.
- Una venta debe validar disponibilidad y descontar en la misma transacción.

### 5.5 Frontend

- `api.js` centraliza `fetch`, CSRF y manejo de errores.
- Reutilizar `money()` y `fmtQty()` para formato consistente.
- Las nuevas vistas deben seguir el patrón de templates + JS separado en `frontend/static/js/`.

---

## 6. Hallazgos y deuda técnica

| ID | Hallazgo | Impacto | Acción |
|---|---|---|---|
| HT-01 | `test_merma_solo_admin` esperaba 403, pero la regla Q10 permite que un empleado registre merma pendiente | Prueba desactualizada | Corregida en Fase 0 |
| HT-02 | `permisos_de()` devolvía tuplas para usuarios no admin y rompía `user_payload`/`permisos_de_usuario` | Error latente al asignar permisos | Corregido en Fase 0 |
| HT-03 | `cuenta.html` es estático y no usa la API | El admin no puede gestionar usuarios reales | Corregido en Fase 1 |
| HT-04 | Los permisos granulares no se validan en todos los endpoints | Riesgo de acceso indebido | Corregido en Fase 1 |
| HT-05 | `Producto.clean()` no se invoca al guardar desde la API | Combinaciones inválidas tipo/unidad | Corregido en Fase 1 |
| HT-06 | No hay endpoints públicos ni app de pedidos/promociones | PMV incompleto | Catálogo público listo en Fase 2; promociones/pedidos en Fases 3–5 |
| HT-07 | No hay reportes | Sin evidencia para OE4 | Fase 6 |
| HT-08 | `dashboard_admin` no enlaza Inventarios/Cuenta | Navegación incompleta | Corregido en Fase 1 |
| HT-09 | POS: UI enfocada en efectivo; API soporta otros métodos | Funcional para PMV | Mantener efectivo como flujo principal |
| HT-10 | Compras no soporta recepciones parciales (Q9) | Fuera del PMV | Post-MVP |
| HT-11 | No hay historial de precios (Q27) | Fuera del PMV | Post-MVP |

---

## 7. Mapa de brechas vs. fases

| Brecha | Fase propuesta |
|---|---|
| Estabilizar POS/inventario/compras y permisos | Fase 1 |
| Catálogo público + QR | Fase 2 (completado) |
| Promociones simples | Fase 3 |
| Pedidos + reservas + panel | Fase 4 |
| Pago de prueba + entrega | Fase 5 |
| Reportes + pruebas E2E + documentación | Fase 6 |
| CRUD de usuarios y navegación | Fase 1 / transversal |

---

## 8. Cómo ejecutar y verificar

```powershell
# Pruebas con SQLite (no requiere MySQL)
python -m pytest tests

# Equivalente explícito
$env:DB_ENGINE='sqlite'
$env:DJANGO_SETTINGS_MODULE='backend.config.settings'
python -m pytest tests -q

# Servidor local con SQLite
$env:DB_ENGINE='sqlite'
python manage.py migrate
python manage.py seed_palma
python manage.py runserver
```

Usuarios demo del seed:

- `admin` / `admin123`
- `cajero` / `cajero123`

> Si se usa MySQL, configurar `.env` y ejecutar `python manage.py migrate` + `python manage.py seed_palma`.
