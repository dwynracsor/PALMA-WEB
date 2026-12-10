# POTS — Backlog priorizado del PMV

> **Propósito:** convertir la definición de la Fase 0 en un backlog ejecutable, con prioridad, criterios de aceptación y dependencias.
> **Fecha:** 2026-12-09
> **Regla:** el alcance se congela al iniciar la Fase 2. Las ideas nuevas se registran al final, no se implementan.

---

## 1. Prioridades

| Prioridad | Significado |
|---|---|
| **P0** | Bloquea la operación o la seguridad; se corrige antes de avanzar |
| **P1** | Necesario para el PMV; entra en las fases 1–5 |
| **P2** | Mejora el PMV, pero puede esperar al cierre |
| **P3** | Post-MVP; no se implementa en las 15 jornadas |

---

## 2. Backlog por fases

### Fase 0 — Alineación y base técnica (cerrada)

| ID | Entregable | Criterio de aceptación | Estado |
|---|---|---|---|
| F0-01 | Definición del PMV y reglas de negocio | Documento `POTS_Fase0_Definicion_PMV.md` revisado | Hecho |
| F0-02 | Inventario técnico y convenciones | Documento `POTS_Fase0_Inventario_Tecnico.md` con endpoints, modelos y brechas | Hecho |
| F0-03 | Checklist de pruebas y evidencias | Documento `POTS_Fase0_Checklist_Pruebas.md` con los 8 flujos demo | Hecho |
| F0-04 | Baseline de pruebas en verde | `python -m pytest tests -q` sin fallos | Hecho |
| F0-05 | Corrección de hallazgos HT-01/HT-02 | Test de merma alineado a Q10 y `permisos_de()` corregido | Hecho |

---

### Fase 1 — Estabilizar núcleo operativo (P0/P1)

**Objetivo:** que POS, inventario, compras y permisos sean confiables antes de agregar el canal digital.

| ID | Historia / tarea | Criterio de aceptación | Prioridad | Est. |
|---|---|---|---|---|
| F1-01 | Aplicar permisos granulares en endpoints sensibles | Cajero sin permiso recibe 403 en ajustes, aprobación de mermas, compras y anulaciones fuera de plazo | P0 | 1 d |
| F1-02 | Validar `Producto.clean()` al crear/editar desde la API | No se aceptan combinaciones inválidas tipo/unidad; error claro | P1 | 0.5 d |
| F1-03 | Completar navegación del dashboard admin | “Inventarios”, “Compras” y “Cuenta” navegan a sus vistas | P1 | 0.5 d |
| F1-04 | CRUD real de usuarios | Admin puede listar, crear, editar y desactivar usuarios; `cuenta.html` consume la API | P1 | 1–2 d |
| F1-05 | Revisar idempotencia y transacciones | Reintentos no duplican ventas/compras/movimientos; pruebas de concurrencia básicas | P0 | 1 d |
| F1-06 | Pruebas de regresión del núcleo | Cobertura de venta, stock insuficiente, merma, ajuste, compra, permisos y anulación | P1 | 1 d |
| F1-07 | Mensajes de error consistentes | Todos los errores de negocio responden en español y con estado HTTP adecuado | P2 | 0.5 d |

**Riesgo principal:** cambiar permisos puede romper flujos existentes. Mitigación: pruebas por rol y despliegue incremental.

> **Estado:** Fase 1 cerrada el 2026-12-09. Permisos aplicados, validación de productos, navegación completa, CRUD de usuarios, idempotencia y pruebas de regresión en verde.

---

### Fase 2 — Catálogo público y QR (P1)

**Objetivo:** consulta digital de solo lectura usando la misma fuente de datos del POS.

| ID | Historia / tarea | Criterio de aceptación | Prioridad | Est. |
|---|---|---|---|---|
| F2-01 | Endpoint público de catálogo | `GET /api/public/catalogo` devuelve productos activos con precio, unidad y disponibilidad; no requiere login | P1 | 1 d |
| F2-02 | Endpoint público por SKU/QR | `GET /api/public/productos/{sku}` devuelve ficha o 404 | P1 | 0.5 d |
| F2-03 | Página pública de catálogo | Búsqueda/filtro, precio, disponibilidad y promo vigente | P1 | 1 d |
| F2-04 | Ficha por QR | URL estable por SKU; abre el producto correcto | P1 | 0.5 d |
| F2-05 | Imagen opcional por URL | Campo opcional en producto; la web lo muestra si existe | P2 | 0.5 d |
| F2-06 | Pruebas de consistencia POS/web | Mismo precio y stock en ambos canales | P1 | 0.5 d |

**Dependencia:** Fase 1 estable; precio vigente compartido (se adelanta la función de precio de Fase 3 si es necesario).

> **Estado:** Fase 2 cerrada el 2026-12-09. Catálogo público y ficha por SKU disponibles sin login, QR con URL estable, imagen opcional por producto y pruebas de consistencia POS/web en verde. La promoción vigente queda preparada para la Fase 3 (hoy `promocion = null`).

---

### Fase 3 — Promociones simples (P1)

**Objetivo:** precio promocional consistente en POS y canal digital.

| ID | Historia / tarea | Criterio de aceptación | Prioridad | Est. |
|---|---|---|---|---|
| F3-01 | Modelo `Promocion` | Producto, tipo (% o precio especial), vigencia, activa, creada_por | P1 | 0.5 d |
| F3-02 | Servicio de precio vigente | Función única usada por POS y catálogo; promo vencida no aplica | P1 | 1 d |
| F3-03 | CRUD admin de promociones | Crear/editar/desactivar con validaciones | P1 | 1 d |
| F3-04 | Mostrar promoción en POS y web | Precio y condiciones visibles en ambos canales | P1 | 1 d |
| F3-05 | Registrar promoción aplicada en la venta | La venta conserva promo y valor descontado | P2 | 0.5 d |
| F3-06 | Pruebas de promo | Vigente, vencida y conflicto de promo | P1 | 0.5 d |

**Decisión:** el PMV implementa una promo simple por producto y no acumula (Q29 completa queda post-MVP).

> **Estado:** Fase 3 cerrada el 2026-12-09. Modelo `Promocion`, servicio único `calcular_precio_vigente` (POS + catálogo), CRUD admin en `/promociones/`, precio promocional visible en POS/web y detalle de venta con promoción/descuento registrado. Si hay conflicto, se aplica la promoción de mayor beneficio.

---

### Fase 4 — Pedidos digitales y reservas (P1)

**Objetivo:** flujo de pedido con reserva transaccional y panel interno.

| ID | Historia / tarea | Criterio de aceptación | Prioridad | Est. |
|---|---|---|---|---|
| F4-01 | Modelos `Pedido` y `DetallePedido` | Cliente, canal, estado, totales, fechas, observaciones | P1 | 1 d |
| F4-02 | Modelo de reserva de inventario | Cantidad reservada por producto/pedido, con vencimiento (60 min) | P1 | 1 d |
| F4-03 | Servicio de creación de pedido | Valida disponibilidad, calcula precio vigente, reserva y registra | P1 | 1.5 d |
| F4-04 | API pública de pedido | Crear pedido sin login con datos básicos del cliente | P1 | 0.5 d |
| F4-05 | Panel interno de pedidos | Listar, filtrar, ver detalle y cambiar estado | P1 | 1 d |
| F4-06 | Transiciones de estado | Creado → Pago pendiente → Pagado → En preparación → Listo → Entregado; Cancelado/Vencido | P1 | 1 d |
| F4-07 | Liberación por cancelación/vencimiento | Reserva liberada; pedido pagado/en preparación no se cancela automáticamente | P1 | 1 d |
| F4-08 | Comando de expiración | `python manage.py expirar_reservas` libera reservas vencidas | P1 | 0.5 d |
| F4-09 | Pruebas de concurrencia | Dos pedidos no comprometen más stock del disponible | P0 | 1 d |

**Dependencia:** Fase 3 (precio vigente) y Fase 1 (permisos/transacciones).

> **Estado:** Fase 4 cerrada el 2026-12-09. Pedido público (`POST /api/public/pedidos`) con reserva transaccional de 60 min, panel interno `/pedidos/` con estados, expiración por comando/verificación perezosa y descuento de stock al entregar. La disponibilidad pública/POS considera reservas activas. La prueba de concurrencia real queda marcada para motor con bloqueo por fila (MySQL/Postgres); en SQLite se omite.

---

### Fase 5 — Pago de prueba y entrega (P1)

**Objetivo:** validar el flujo de pago simulado sin procesar dinero real.

| ID | Historia / tarea | Criterio de aceptación | Prioridad | Est. |
|---|---|---|---|---|
| F5-01 | Modelo de pago de pedido | Estado `PENDIENTE`/`APROBADO`/`RECHAZADO`, `es_prueba=True`, referencia | P1 | 0.5 d |
| F5-02 | Endpoint para simular pago | Permite elegir resultado; no captura datos de tarjeta | P1 | 0.5 d |
| F5-03 | Reglas de negocio del pago | Rechazado no habilita entrega y libera reserva; aprobado habilita preparación | P1 | 1 d |
| F5-04 | UI de pago de prueba | Etiqueta “SIMULADO” visible y estados claros | P1 | 0.5 d |
| F5-05 | Registro de entrega | Fecha, empleado responsable y estado `ENTREGADO` | P1 | 0.5 d |
| F5-06 | Pruebas de pago/entrega | Aprobado, rechazado, pendiente y entrega | P1 | 0.5 d |

---

### Fase 6 — Reportes, pruebas E2E y documentación (P1/P2)

**Objetivo:** cerrar el PMV con evidencia y documentación.

| ID | Historia / tarea | Criterio de aceptación | Prioridad | Est. |
|---|---|---|---|---|
| F6-01 | Reporte de ventas | Filtro por rango; totales y número de facturas | P1 | 0.5 d |
| F6-02 | Reporte de inventario | Stock bajo/sin stock y valor estimado | P1 | 0.5 d |
| F6-03 | Reporte de mermas | Filtro por fecha/estado/motivo | P2 | 0.5 d |
| F6-04 | Reporte de pedidos | Pedidos por estado y rango | P2 | 0.5 d |
| F6-05 | UI de reportes | Pantalla admin simple con filtros | P2 | 1 d |
| F6-06 | Pruebas E2E de los 8 flujos | DF-01 a DF-08 en `OK` con evidencias | P1 | 1 d |
| F6-07 | Documentación final | Manual admin/empleado, arquitectura, modelo de datos y limitaciones | P1 | 1 d |
| F6-08 | Cierre y demostración | Checklist firmado y demo reproducible | P1 | 0.5 d |

> **Estado:** Fase 6 cerrada (base técnica) el 2026-12-09. Reportes admin implementados: ventas (rango/totales/método), inventario (stock bajo/sin stock/valor estimado, considera reservas), mermas (fecha/estado/motivo) y pedidos (estado/rango). UI `/reportes/` (admin) + API `/api/reportes/*` con permiso `REPORTES:VER`. Pruebas automatizadas F6 agregadas y suite completa en verde. Pendiente operativo (manual): ejecutar DF-01..DF-08 con evidencias y firmar checklist/demo.

---

## 3. Sprint 1 sugerido (Fase 1 en detalle)

**Duración:** 2–3 días.
**Meta:** dejar el núcleo actual estable y seguro, sin agregar funcionalidad nueva del canal digital.

| Orden | Tarea | Archivos principales |
|---|---|---|
| 1 | Revisar y aplicar permisos granulares | `backend/apps/*/api.py`, `backend/apps/usuarios/services.py` |
| 2 | Validar producto en API | `backend/apps/productos/api.py`, `models.py` |
| 3 | Corregir navegación de dashboards | `frontend/templates/dashboard_admin.html` |
| 4 | CRUD de usuarios + conectar `cuenta.html` | `backend/apps/usuarios/api.py`, `frontend/templates/cuenta.html`, `frontend/static/js/` |
| 5 | Pruebas de regresión | `tests/` |
| 6 | Revisión de transacciones/idempotencia | `backend/apps/ventas/services.py`, `compras/services.py`, `inventario/services.py` |

**Criterio de salida del sprint:**

- [x] Todas las pruebas pasan.
- [x] Cajero sin permiso recibe 403 en operaciones sensibles.
- [x] Admin puede gestionar usuarios desde la UI.
- [x] La navegación del dashboard llega a todas las vistas del PMV.
- [x] No hay regresiones en venta, compra, merma ni ajuste.

---

## 4. Dependencias entre fases

```
Fase 0 (definición)
   ↓
Fase 1 (núcleo estable + permisos)
   ↓
Fase 2 (catálogo público) ──→ Fase 3 (promociones)
                                   ↓
                              Fase 4 (pedidos + reservas)
                                   ↓
                              Fase 5 (pago prueba + entrega)
                                   ↓
                              Fase 6 (reportes + E2E + docs)
```

**Regla:** no iniciar Fase 4 sin Fase 3, porque el pedido debe congelar el precio vigente. No iniciar Fase 3 sin la función de precio compartida.

---

## 5. Definición de Ready (DoR)

Una historia entra a desarrollo solo si:

- Tiene criterio de aceptación verificable.
- Tiene diseño de datos o contrato de API acordado.
- Tiene dependencia identificada.
- Tiene caso de prueba asociado.
- Está dentro del alcance del PMV.

## 6. Definición de Done (DoD)

- Código implementado y revisado.
- Prueba automatizada o manual documentada.
- Permisos y validaciones en servidor.
- Mensajes de error claros.
- Documentación actualizada.
- Evidencia registrada.

---

## 7. Post-MVP (no implementar en las 15 jornadas)

| ID | Mejora | Motivo |
|---|---|---|
| PM-01 | Recepciones parciales de compra (Q9) | Complejidad logística |
| PM-02 | Historial de precios (Q27) | No bloquea el PMV |
| PM-03 | Acumulación de promociones (Q29) | Se simplifica a una promo |
| PM-04 | Costos de domicilio (Q37) | Fuera del alcance logístico |
| PM-05 | Facturación electrónica (Q18) | Requiere integración externa |
| PM-06 | Múltiples tiendas/bodegas | Fuera del piloto |
| PM-07 | Lotes/FEFO | Fuera del piloto |
| PM-08 | Exportación Excel/PDF | Reportes básicos primero |
| PM-09 | Pasarela real | Riesgo financiero |
| PM-10 | Apps nativas / autoservicio | Fuera del piloto |

---

## 8. Próximo paso

La Fase 6 quedó cerrada a nivel técnico (reportes + pruebas automatizadas + docs base). Para cierre formal del PMV falta la validación operativa manual: ejecutar los 8 flujos DF-01..DF-08 con evidencias, completar checklist de aceptación y realizar demo reproducible (ver `POTS_Fase0_Checklist_Pruebas.md`). Post-MVP: ítems PM-01..PM-10.
