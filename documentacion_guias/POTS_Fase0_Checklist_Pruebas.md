# POTS — Fase 0: Checklist de pruebas y evidencias

> **Propósito:** tener un guion único para demostrar el PMV y evitar que las pruebas queden en la memoria de cada desarrollador.
> **Fecha:** 2026-12-09
> **Uso:** marcar cada caso al ejecutarlo, guardar captura o registro y anotar el resultado real.

---

## 1. Preparación del entorno

### 1.1 Opción SQLite (rápida, sin MySQL)

```powershell
$env:DB_ENGINE='sqlite'
$env:DJANGO_SETTINGS_MODULE='backend.config.settings'
python manage.py migrate
python manage.py seed_palma
python manage.py runserver
```

### 1.2 Opción MySQL

1. Configurar `.env` con `DB_ENGINE=mysql`, base, usuario y contraseña.
2. Ejecutar `python manage.py migrate`.
3. Ejecutar `python manage.py seed_palma`.
4. Ejecutar `python manage.py runserver`.

### 1.3 Usuarios y datos demo

| Recurso | Valor |
|---|---|
| Administrador | `admin` / `admin123` |
| Cajero | `cajero` / `cajero123` |
| Producto por peso | `FRU-001` Tomate chonto (precio por KG, stock en gramos) |
| Producto por unidad | `EMP-001` Arroz 400g (precio por UND) |
| Proveedor | Proveedor General Fruver |

### 1.4 Pruebas automatizadas

```powershell
python -m pytest tests
```

El `pytest.ini` de la raíz configura `backend.config.settings` y SQLite para pruebas. También se puede forzar el entorno:

```powershell
$env:DB_ENGINE='sqlite'
$env:DJANGO_SETTINGS_MODULE='backend.config.settings'
python -m pytest tests -q
```

**Resultado esperado de la Fase 0:** todas las pruebas pasan.

**Baseline registrado:**

| Fecha | Resultado | Observación |
|---|---|---|
| 2026-12-09 | 3 pasan / 1 falla antes de la corrección | `test_merma_solo_admin` desactualizado frente a Q10 |
| 2026-12-09 | 6 pasan después de la corrección | Merma pendiente + aprobación admin y permisos de usuario no admin |

---

## 2. Flujos demo del PMV

> **Estados:** `Pendiente`, `En progreso`, `OK`, `Falló`.
> **Evidencia:** captura de pantalla, respuesta de API, registro en BD o video corto.

### DF-01 — Compra y recepción de mercancía

| # | Paso | Resultado esperado | Evidencia | Estado |
|---|---|---|---|---|
| 1 | Iniciar sesión como `admin` | Entra al dashboard | Captura | Pendiente |
| 2 | Ir a Compras y registrar proveedor (si no existe) | Proveedor creado | Captura | Pendiente |
| 3 | Registrar compra con `FRU-001`, 2 KG y costo unitario | Compra guardada | Captura | Pendiente |
| 4 | Consultar inventario de `FRU-001` | Stock aumentó en 2000 g | Captura antes/después | Pendiente |
| 5 | Consultar movimientos de inventario | Movimiento `COMPRA` con stock antes/después | Captura de Kardex | Pendiente |

### DF-02 — Venta POS mixta (peso + unidad)

| # | Paso | Resultado esperado | Evidencia | Estado |
|---|---|---|---|---|
| 1 | Iniciar sesión como `cajero` | Entra al dashboard | Captura | Pendiente |
| 2 | Abrir caja con monto inicial | Caja abierta | Captura | Pendiente |
| 3 | Buscar/escanear `FRU-001` e ingresar 350 g | Línea con subtotal correcto | Captura | Pendiente |
| 4 | Agregar `EMP-001` por 1 unidad | Línea con subtotal correcto | Captura | Pendiente |
| 5 | Cobrar en efectivo con monto suficiente | Ticket con total y cambio | Captura | Pendiente |
| 6 | Consultar stock de ambos productos | Descuento exacto (350 g y 1 UND) | Captura | Pendiente |
| 7 | Consultar movimientos | Dos movimientos `VENTA` asociados a la factura | Captura | Pendiente |

### DF-03 — Merma con aprobación

| # | Paso | Resultado esperado | Evidencia | Estado |
|---|---|---|---|---|
| 1 | Iniciar sesión como `cajero` | Sesión activa | Captura | Pendiente |
| 2 | Registrar merma de `FRU-001` por 100 g, motivo `DANO` | Merma en estado `PENDIENTE` | Captura | Pendiente |
| 3 | Consultar stock | **No cambia** todavía | Captura | Pendiente |
| 4 | Iniciar sesión como `admin` y aprobar la merma | Merma `APROBADA` | Captura | Pendiente |
| 5 | Consultar stock y movimientos | Descuento de 100 g + movimiento `MERMA` | Captura | Pendiente |
| 6 | Intentar que el cajero apruebe una merma | Debe recibir 403 | Captura de error | Pendiente |

### DF-04 — Ajuste de inventario

| # | Paso | Resultado esperado | Evidencia | Estado |
|---|---|---|---|---|
| 1 | Iniciar sesión como `admin` | Sesión activa | Captura | Pendiente |
| 2 | Ir a Inventario y ajustar `EMP-001` a un stock nuevo | Ajuste aplicado | Captura | Pendiente |
| 3 | Consultar movimientos | Movimiento `AJUSTE` con stock antes/después | Captura | Pendiente |
| 4 | Intentar ajustar como `cajero` | Debe recibir 403 | Captura de error | Pendiente |

### DF-05 — Catálogo público y QR

> **Implementado en Fase 2.** El catálogo está en `/catalogo/` y la ficha estable en `/producto/{sku}/`.

| # | Paso | Resultado esperado | Evidencia | Estado |
|---|---|---|---|---|
| 1 | Abrir la URL pública del catálogo sin iniciar sesión | Se listan productos activos con precio y disponibilidad | Captura | Cubierto (`test_catalogo_publico_no_requiere_login`) |
| 2 | Comparar precio/stock con el POS | Mismos valores | Captura comparativa | Cubierto (`test_precio_y_stock_coinciden_entre_pos_y_catalogo`) |
| 3 | Abrir la URL de QR de `FRU-001` | Ficha correcta del producto | Captura | Cubierto (`test_detalle_publico_por_sku_y_404`, `test_paginas_publicas_de_catalogo_y_ficha`) |
| 4 | Desactivar un producto en admin y recargar la web | El producto no aparece | Captura | Cubierto (`test_catalogo_excluye_productos_inactivos`) |
| 5 | Registrar una venta y recargar la ficha | El stock público refleja la venta | Captura | Cubierto (`test_venta_actualiza_el_stock_del_catalogo_publico`) |

### DF-06 — Promoción vigente

> **Disponible a partir de la Fase 3.**

| # | Paso | Resultado esperado | Evidencia | Estado |
|---|---|---|---|---|
| 1 | Crear promoción del 10% para `FRU-001` con vigencia futura | Promoción guardada | Captura | Pendiente (Fase 3) |
| 2 | Consultar web y POS antes de la vigencia | Precio normal | Captura | Pendiente (Fase 3) |
| 3 | Activar la vigencia y consultar web/POS | Precio con descuento en ambos | Captura comparativa | Pendiente (Fase 3) |
| 4 | Vender el producto promocionado | Total usa precio promocional y registra la promo aplicada | Captura de ticket | Pendiente (Fase 3) |

### DF-07 — Pedido digital con reserva

> **Disponible a partir de la Fase 4.**

| # | Paso | Resultado esperado | Evidencia | Estado |
|---|---|---|---|---|
| 1 | Crear pedido desde el canal digital con datos del cliente | Pedido creado y visible en panel interno | Captura | Pendiente (Fase 4) |
| 2 | Verificar disponibilidad del producto | Stock disponible disminuye por la reserva | Captura antes/después | Pendiente (Fase 4) |
| 3 | Intentar vender por POS la cantidad reservada | El sistema no permite sobreventa | Captura de error | Pendiente (Fase 4) |
| 4 | Cancelar el pedido | Reserva liberada y stock disponible de nuevo | Captura | Pendiente (Fase 4) |
| 5 | Dejar vencer una reserva (60 min o simulación) | Reserva liberada; pedido `VENCIDO` | Captura | Pendiente (Fase 4) |

### DF-08 — Pago de prueba y entrega

> **Disponible a partir de la Fase 5.**

| # | Paso | Resultado esperado | Evidencia | Estado |
|---|---|---|---|---|
| 1 | Elegir “Pago de prueba” y simular `RECHAZADO` | Pedido no pasa a pagado; no se habilita entrega | Captura | Pendiente (Fase 5) |
| 2 | Verificar que la reserva se libera | Stock disponible nuevamente | Captura | Pendiente (Fase 5) |
| 3 | Crear otro pedido y simular `APROBADO` | Pedido pasa a pagado y habilita preparación | Captura | Pendiente (Fase 5) |
| 4 | Marcar pedido como listo y registrar entrega | Estado `ENTREGADO`, fecha y responsable | Captura | Pendiente (Fase 5) |
| 5 | Verificar stock final | Reserva convertida en salida definitiva | Captura | Pendiente (Fase 5) |

---

## 3. Pruebas de regresión y seguridad

| ID | Caso | Resultado esperado | Estado |
|---|---|---|---|
| RG-01 | Venta sin caja abierta | Error claro, no se crea factura | Pendiente |
| RG-02 | Venta con stock insuficiente | Error claro, no se descuenta stock | Cubierto (`test_stock_insuficiente`) |
| RG-03 | Venta con pago que no suma el total | Error claro, no se crea factura | Pendiente |
| RG-04 | Anulación dentro de 5 minutos por cajero | Venta anulada y stock repuesto | Pendiente |
| RG-05 | Anulación fuera de 5 minutos por cajero | Requiere administrador | Cubierto (`test_anulacion_fuera_de_plazo_requiere_autorizacion`) |
| RG-06 | Devolución de producto vendible | Stock reingresa | Pendiente |
| RG-07 | Devolución de producto no vendible | Stock no reingresa; queda registrado | Pendiente |
| RG-08 | Cajero intenta ajustar inventario | 403 | Cubierto (`test_cajero_sin_permisos_sensibles_recibe_403`) |
| RG-09 | Cajero intenta aprobar merma | 403 | Cubierto (`test_cajero_no_puede_aprobar_merma`) |
| RG-10 | Usuario no autenticado llama endpoint privado | 401 | Cubierto (`test_endpoint_privado_sin_sesion_devuelve_401`) |
| RG-11 | Mutación sin CSRF | Rechazada | Pendiente |
| RG-12 | Reintento de venta/pedido no duplica movimientos | Idempotencia respetada | Cubierto para ventas/compras (`test_venta_idempotente...`, `test_compra_idempotente...`) |

---

## 4. Evidencias del cierre

Guardar en una carpeta local o en el repositorio (sin datos sensibles) con esta convención:

```
evidencias/
  DF-01_compra_YYYY-MM-DD.png
  DF-02_venta_YYYY-MM-DD.png
  ...
  RG-01_venta_sin_caja_YYYY-MM-DD.txt
```

Registrar en la tabla:

| Flujo | Fecha | Ejecutó | Resultado | Enlace/archivo | Observaciones |
|---|---|---|---|---|---|
| DF-01 | | | | | |
| DF-02 | | | | | |
| DF-03 | | | | | |
| DF-04 | | | | | |
| DF-05 | | | | | |
| DF-06 | | | | | |
| DF-07 | | | | | |
| DF-08 | | | | | |

### Evidencia automatizada Fase 1

| Fecha | Comando | Resultado | Cobertura |
|---|---|---|---|
| 2026-12-09 | `python -m pytest tests` | 17 pasan | Permisos 403/401, validación de productos, CRUD de usuarios, protección del último admin, anulación fuera de plazo, idempotencia de venta/compra, regresiones POS |

### Evidencia automatizada Fase 2

| Fecha | Comando | Resultado | Cobertura |
|---|---|---|---|
| 2026-12-09 | `python -m pytest tests` | 26 pasan | Catálogo público sin login, filtros, productos inactivos, disponibilidad, ficha por SKU, consistencia precio/stock POS-web, actualización de stock tras venta, imagen opcional y páginas públicas |

---

## 5. Criterio de aceptación del PMV

El PMV se considera demostrable cuando:

- [ ] DF-01 a DF-04 están en `OK` y sus evidencias están registradas.
- [ ] DF-05 a DF-08 están en `OK` al cierre de sus fases.
- [ ] Las pruebas automatizadas pasan en SQLite.
- [ ] No hay diferencias de stock sin explicación en el Kardex.
- [ ] Los permisos críticos fueron probados con respuestas 401/403.
- [ ] El pago de prueba está etiquetado como simulado y no procesa dinero real.
- [ ] La documentación de uso y limitaciones está actualizada.
