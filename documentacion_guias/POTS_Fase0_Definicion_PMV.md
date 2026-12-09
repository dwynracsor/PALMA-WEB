# POTS — Fase 0: Definición del PMV y reglas de negocio

> **Proyecto:** PALMA WEB / POTS (Punto de Orden y Transacciones para la Tienda)
> **Fuente principal:** `documentacion_guias/PalmaSoftware_POTS_Planificación_Avance_Implementación.html`
> **Documentos integrados:** plan del PMV en 15 días, avance/requerimientos (Q1–Q55) y protocolos de inventario.
> **Fecha de cierre de fase:** 2026-12-09
> **Estado:** vigente para el PMV. Cualquier cambio de alcance debe registrarse aquí antes de programarse.

---

## 1. Alcance del PMV

El PMV es una **aplicación web** para **una tienda**, con **un inventario central** compartido por el POS y el canal digital. Las tareas físicas (contar, pesar, recibir, empacar, verificar pagos) las realiza el personal; POTS las registra, valida y concilia.

### 1.1 Incluido en el PMV

| Módulo | Capacidad mínima | Evidencia esperada |
|---|---|---|
| Usuarios y roles | Administrador y empleado/cajero; login por sesión | Login funcional y permisos básicos |
| Catálogo | Categorías, proveedores y productos por peso/unidad con precio y stock mínimo | CRUD de productos y consulta |
| Compras y recepción | Registrar compra y confirmar recepción para aumentar existencias | Movimiento de entrada en Kardex |
| Inventario | Stock actual, alertas, mermas, ajustes y movimientos trazables | Kardex y reporte de stock |
| POS | Carrito mixto (peso/unidad), cálculo de total, pago y ticket | Venta con descuento de stock |
| Canal digital | Catálogo público de solo lectura y consulta por QR | Página pública y ficha por SKU |
| Promociones | Promoción simple vigente (porcentaje o precio especial) | Precio promocional visible en web/POS |
| Pedidos | Crear pedido digital, panel interno, estados y entrega | Pedido con reserva y trazabilidad |
| Pago de prueba | Simulación aprobado/rechazado/pendiente, sin pasarela real | Pedido bloqueado o habilitado según pago |
| Reportes | Ventas, stock bajo/sin stock, mermas y pedidos | Consulta básica para el administrador |
| Pruebas y documentación | Casos ejecutados, evidencias y manual breve | Checklist y documentación del cierre |

### 1.2 Excluido explícitamente del PMV

- Aplicaciones nativas Android/iOS.
- Integración automática con básculas, impresoras o terminales de pago.
- Pasarela bancaria real, conciliación financiera y facturación electrónica.
- Autoservicio sin supervisión de empleados.
- RFID, torniquetes, cámaras inteligentes o analítica predictiva.
- Integración con plataformas externas de domicilios.
- Múltiples tiendas, bodegas o inventarios separados.
- Trazabilidad avanzada por lotes/FEFO.
- Acumulación avanzada de promociones (Q29 completa).

### 1.3 Límites del piloto

- **Una tienda** y **un inventario central**; no se admite un inventario aparte para la web.
- Catálogo pequeño y representativo: productos por peso y por unidad.
- Pesaje, conteo, inspección y verificación de pagos son **manuales**.
- Moneda COP y precisión definida en la sección de reglas.
- El canal digital es web responsive; no hay app instalable.

---

## 2. Actores y responsabilidades

| Actor | Puede | No puede |
|---|---|---|
| **Administrador** | Gestionar catálogo, proveedores, compras, promociones, usuarios y reportes; autorizar ajustes, mermas y anulaciones fuera de plazo; configurar la tienda | Ejecutar pagos reales desde el PMV |
| **Empleado / cajero** | Operar el POS, consultar inventario, registrar mermas (quedan pendientes), preparar pedidos y registrar entregas según permisos | Aprobar sus propias mermas, ajustar stock o modificar precios sin autorización |
| **Cliente digital** | Consultar catálogo, ver promociones, crear pedido y pagar en modo prueba | Ver costos internos, datos de otros clientes o modificar inventario |
| **Desarrollador / soporte** | Mantener infraestructura, respaldos, auditoría técnica y despliegues | Tomar decisiones comerciales o aprobar operaciones del negocio |

> **Regla de oro:** los permisos se validan en el servidor. Ocultar un botón en la interfaz no es una medida de seguridad suficiente.

---

## 3. Reglas de negocio confirmadas

| ID | Tema | Regla adoptada | Fuente | PMV |
|---|---|---|---|---|
| BR-01 | Inventario único | POS, compras, mermas, ajustes y canal digital leen y escriben la misma fuente de inventario | Plan 15 días; OE2.4 | Sí |
| BR-02 | Reserva de pedido | Al confirmar un pedido digital se valida disponibilidad y se reservan las cantidades | Q4 | Sí |
| BR-03 | Vigencia de reserva | La reserva dura **60 minutos** desde la confirmación del pedido | Q28 | Sí |
| BR-04 | Stock reservado | Las cantidades reservadas **no pueden venderse** por otro canal | Q4 | Sí |
| BR-05 | Conversión de reserva | Al entregar/completar el pedido, la reserva se convierte en salida definitiva de inventario | Q4 / Q38 | Sí |
| BR-06 | Liberación | Si el pedido se cancela o la reserva vence, las cantidades se liberan y vuelven a estar disponibles | Q4 / Q28 | Sí |
| BR-07 | Pedido pagado/en preparación | El vencimiento de la reserva **no cancela automáticamente** un pedido pagado o en preparación | Q28 | Sí |
| BR-08 | Estados del pedido | Creado/Confirmado → Pago pendiente → Pagado → En preparación → Listo/En camino → Entregado; alternos: Cancelado y Vencido | Q38 | Sí |
| BR-09 | Pago de prueba | Solo se simulan estados `PENDIENTE`, `APROBADO` y `RECHAZADO`; no se capturan datos de tarjeta ni se conecta un banco | Plan 15 días; Q3/Q20 | Sí |
| BR-10 | Pago rechazado | Un pago rechazado no marca el pedido como pagado ni habilita la entrega; la reserva se libera | Q38; plan 15 días | Sí |
| BR-11 | Mermas | El administrador registra y confirma directamente; un empleado autorizado registra y queda **pendiente** de aprobación. Solo la merma aprobada descuenta stock | Q10 / Q30 | Sí |
| BR-12 | Ajustes de inventario | Solo el administrador ajusta; todo ajuste genera movimiento y auditoría | Q11 / Q30 | Sí |
| BR-13 | Anulación de venta | El cajero puede anular dentro de los primeros **5 minutos**; fuera de ese plazo requiere administrador | Q13 / Q30 | Sí |
| BR-14 | Trazabilidad | Los movimientos confirmados no se borran silenciosamente; las correcciones se hacen con movimientos compensatorios | Protocolos de inventario | Sí |
| BR-15 | Precisión numérica | Dinero con 2 decimales; cantidades con 3 decimales; stock base en **G** (peso) o **UND** (unidad) | OE2.4 / código actual | Sí |
| BR-16 | Precio vigente | POS y canal digital usan la misma función de precio vigente; la promoción se calcula una sola vez y se registra | Q8 / Q27 | Sí |
| BR-17 | Promociones del PMV | Se implementa **una promoción simple por producto** (porcentaje o precio especial) con vigencia; la acumulación Q29 queda para después | Plan 15 días | Sí |
| BR-18 | Operaciones sensibles | Ajustes, aprobación de mermas, modificaciones de precio, descuentos especiales y retiros extraordinarios requieren autorización y auditoría | Q30 | Sí |
| BR-19 | Una sola tienda | No se modelan sucursales, bodegas múltiples ni transferencias entre tiendas | Plan 15 días | Sí |
| BR-20 | Actividades físicas | Pesar, contar, recibir, empacar y verificar pagos los hace el empleado; POTS no automatiza esos equipos | Plan 15 días | Sí |

### 3.1 Decisiones de implementación del PMV

| ID | Decisión | Justificación |
|---|---|---|
| DI-01 | La reserva se modela como cantidad comprometida por pedido, no como salida inmediata de stock | Permite liberar sin revertir una venta y mantiene el Kardex limpio |
| DI-02 | La expiración se resuelve con un comando de gestión y una verificación perezosa al consultar disponibilidad | Evita depender de un worker/cron en el PMV |
| DI-03 | El pago de prueba se etiqueta visiblemente como **SIMULADO** y no usa datos de tarjeta | Cumple el límite del plan y evita riesgos |
| DI-04 | El PMV soporta retiro en tienda y domicilio simple; el costo de domicilio (Q37) queda fuera | Mantiene el flujo de pedido sin abrir configuración logística |
| DI-05 | Las imágenes de producto son opcionales mediante URL; no hay carga/gestión de archivos en el PMV | Reduce alcance sin bloquear el catálogo |
| DI-06 | La facturación electrónica y los comprobantes fiscales quedan fuera; el ticket es digital/pantalla | El plan solo exige reportes y evidencia |
| DI-07 | La promoción del PMV no se acumula con otras; se elige la de mayor beneficio si hay conflicto | Simplifica Q29 sin romper la lógica de precio |

---

## 4. Matriz de flujos demo (criterio de aceptación del PMV)

Estos ocho recorridos son la definición operativa de “PMV terminado”. El detalle paso a paso está en `POTS_Fase0_Checklist_Pruebas.md`.

| ID | Flujo | Precondición | Resultado esperado | Evidencia |
|---|---|---|---|---|
| DF-01 | Compra y recepción | Proveedor y producto existen; usuario administrador | La compra queda registrada y el stock aumenta con movimiento de entrada | Captura de compra + Kardex |
| DF-02 | Venta POS mixta | Caja abierta; producto por peso y por unidad con stock | Venta calcula total, descuenta stock y emite ticket | Captura de ticket + stock antes/después |
| DF-03 | Merma con aprobación | Empleado autorizado y producto con stock | Merma queda pendiente; al aprobar el admin, descuenta stock | Captura de merma + movimiento |
| DF-04 | Ajuste de inventario | Usuario administrador | El stock cambia y queda movimiento de ajuste auditado | Captura de ajuste + Kardex |
| DF-05 | Catálogo público y QR | Producto activo con precio y stock | La web muestra el mismo precio/disponibilidad que el POS; el QR abre la ficha correcta | Captura web + ficha QR |
| DF-06 | Promoción vigente | Promoción activa dentro de vigencia | Web y POS muestran el mismo precio promocional; promo vencida no aplica | Captura web + POS |
| DF-07 | Pedido digital con reserva | Cliente con datos básicos; stock disponible | Pedido creado, aparece en panel y reserva impide sobreventa | Captura de pedido + disponibilidad |
| DF-08 | Pago de prueba y entrega | Pedido en estado pagable | Aprobado habilita preparación/entrega; rechazado bloquea y libera reserva; entrega registra fecha/responsable | Captura de estados + entrega |

---

## 5. Definición de Terminado (DoD) del PMV

Un flujo se considera terminado solo si cumple **todo** lo siguiente:

- [ ] El flujo funciona de punta a punta con datos reales de la BD (no solo mockups).
- [ ] El stock queda consistente y explicable por movimientos (Kardex).
- [ ] El canal digital y el POS muestran el mismo precio y disponibilidad.
- [ ] Las operaciones sensibles quedan auditadas (usuario, fecha, motivo, resultado).
- [ ] Los permisos se validan en el servidor.
- [ ] El pago está etiquetado como prueba/simulado y no procesa dinero real.
- [ ] Existe al menos una prueba automatizada o manual documentada del flujo.
- [ ] La interfaz muestra mensajes claros en español para errores y estados.
- [ ] La documentación de uso y las limitaciones conocidas están actualizadas.
- [ ] No se agregaron funciones fuera del alcance de la sección 1.2.

### 5.1 Criterios de calidad transversales

- **Consistencia:** toda salida de stock valida disponibilidad dentro de una transacción.
- **Concurrencia:** las operaciones que modifican stock usan bloqueo de fila (`select_for_update`).
- **Idempotencia:** reintentos de red no deben duplicar ventas, compras, pedidos ni movimientos.
- **Auditoría:** los cambios de estado de pedido y las autorizaciones registran responsable y fecha.
- **Recuperación:** existe respaldo de la BD y el procedimiento de restauración está documentado.

---

## 6. Riesgos y mitigaciones

| Riesgo | Impacto | Mitigación |
|---|---|---|
| Sobreventa entre POS y web | Alto | Reserva transaccional + validación de disponibilidad al confirmar pedido |
| Precio distinto entre canales | Alto | Función única de precio vigente y pruebas comparativas |
| Pago “real” accidental | Alto | UI y modelo con etiqueta SIMULADO; prohibido capturar tarjetas |
| Pérdida de trazabilidad | Alto | Movimientos inmutables y ajustes compensatorios |
| Permisos solo en la UI | Alto | Validación en servidor y pruebas de acceso denegado |
| Alcance creep | Medio | Congelar alcance al iniciar la fase 2; nuevas ideas al backlog posterior |
| Reservas vencidas sin liberar | Medio | Comando de expiración + verificación al consultar disponibilidad |

---

## 7. Fuera de alcance y mejoras futuras

- Pasarela de pago real y conciliación bancaria.
- Facturación electrónica DIAN.
- Integración con básculas/impresoras por hardware.
- Múltiples tiendas/bodegas y transferencias.
- Lotes, vencimientos y FEFO.
- Promociones acumulables avanzadas y cupones.
- Analítica predictiva, reportes avanzados y exportación Excel/PDF.
- Apps móviles nativas y autoservicio.
