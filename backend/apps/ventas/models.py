from django.conf import settings
from django.db import models


class CajaSesion(models.Model):
    class Estado(models.TextChoices):
        ABIERTA = "ABIERTA", "Abierta"
        CERRADA = "CERRADA", "Cerrada"

    empleado = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="sesiones_caja")
    fecha_apertura = models.DateTimeField(auto_now_add=True)
    fecha_cierre = models.DateTimeField(null=True, blank=True)
    monto_inicial = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    monto_final_esperado = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    monto_final_real = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    estado = models.CharField(max_length=10, choices=Estado.choices, default=Estado.ABIERTA)
    observacion = models.CharField(max_length=255, blank=True, default="")

    class Meta:
        db_table = "caja_sesion"


class MovimientoCaja(models.Model):
    class Tipo(models.TextChoices):
        INGRESO = "INGRESO", "Ingreso"
        RETIRO = "RETIRO", "Retiro"

    sesion_caja = models.ForeignKey(CajaSesion, on_delete=models.CASCADE, related_name="movimientos_caja")
    tipo = models.CharField(max_length=10, choices=Tipo.choices)
    monto = models.DecimalField(max_digits=12, decimal_places=2)
    motivo = models.CharField(max_length=255, blank=True, default="")
    empleado = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="movimientos_caja")
    autorizado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="autorizaciones_caja"
    )
    fecha_movimiento = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "caja_movimiento"
        ordering = ["-fecha_movimiento"]


class Cliente(models.Model):
    nombre_cliente = models.CharField(max_length=150, default="Consumidor final")
    documento_identidad = models.CharField(max_length=20, unique=True, null=True, blank=True)
    telefono = models.CharField(max_length=20, blank=True, default="")
    email = models.EmailField(blank=True, default="")
    direccion = models.CharField(max_length=200, blank=True, default="")

    class Meta:
        db_table = "cliente"

    def __str__(self):
        return self.nombre_cliente


class Factura(models.Model):
    class MetodoPago(models.TextChoices):
        EFECTIVO = "EFECTIVO", "Efectivo"
        TRANSFERENCIA = "TRANSFERENCIA", "Transferencia"
        TARJETA = "TARJETA", "Tarjeta"
        COMBINADO = "COMBINADO", "Pago combinado"

    class Estado(models.TextChoices):
        PAGADA = "PAGADA", "Pagada"
        ANULADA = "ANULADA", "Anulada"

    numero_factura = models.CharField(max_length=30, unique=True)
    sesion_caja = models.ForeignKey(CajaSesion, on_delete=models.PROTECT, related_name="facturas")
    empleado = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    cliente = models.ForeignKey(Cliente, on_delete=models.PROTECT)
    fecha_factura = models.DateTimeField(auto_now_add=True)
    subtotal = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    descuento = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    total = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    metodo_pago = models.CharField(max_length=20, choices=MetodoPago.choices, default=MetodoPago.EFECTIVO)
    monto_recibido = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    cambio = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    estado = models.CharField(max_length=10, choices=Estado.choices, default=Estado.PAGADA)
    idempotency_key = models.CharField(max_length=64, unique=True, null=True, blank=True)
    motivo_anulacion = models.CharField(max_length=255, blank=True, default="")
    fecha_anulacion = models.DateTimeField(null=True, blank=True)
    anulada_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="facturas_anuladas"
    )

    class Meta:
        db_table = "factura"
        ordering = ["-fecha_factura"]


class DetalleFactura(models.Model):
    factura = models.ForeignKey(Factura, on_delete=models.CASCADE, related_name="detalles")
    producto = models.ForeignKey("productos.Producto", on_delete=models.PROTECT)
    cantidad = models.DecimalField(max_digits=12, decimal_places=3)  # g o und
    unidad_medida = models.CharField(max_length=3)
    precio_unitario = models.DecimalField(max_digits=12, decimal_places=2)  # precio aplicado (con promo)
    precio_base = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    promocion = models.ForeignKey(
        "productos.Promocion", on_delete=models.SET_NULL, null=True, blank=True, related_name="detalles_factura"
    )
    descuento_promocion = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    subtotal_linea = models.DecimalField(max_digits=12, decimal_places=2)

    class Meta:
        db_table = "detalle_factura"


class Pago(models.Model):
    class Metodo(models.TextChoices):
        EFECTIVO = "EFECTIVO", "Efectivo"
        TARJETA = "TARJETA", "Tarjeta"
        TRANSFERENCIA = "TRANSFERENCIA", "Transferencia"

    class Estado(models.TextChoices):
        APROBADO = "APROBADO", "Aprobado"
        PENDIENTE = "PENDIENTE", "Pendiente"
        RECHAZADO = "RECHAZADO", "Rechazado"

    factura = models.ForeignKey(Factura, on_delete=models.CASCADE, related_name="pagos")
    metodo = models.CharField(max_length=20, choices=Metodo.choices)
    monto = models.DecimalField(max_digits=12, decimal_places=2)
    estado = models.CharField(max_length=10, choices=Estado.choices, default=Estado.APROBADO)
    referencia = models.CharField(max_length=100, blank=True, default="")
    fecha_pago = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "pago"
        ordering = ["id"]


class Devolucion(models.Model):
    factura = models.ForeignKey(Factura, on_delete=models.PROTECT, related_name="devoluciones")
    empleado = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="devoluciones")
    autorizado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="devoluciones_autorizadas"
    )
    motivo = models.CharField(max_length=255)
    total = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    fecha_devolucion = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "devolucion"
        ordering = ["-fecha_devolucion"]


class DetalleDevolucion(models.Model):
    devolucion = models.ForeignKey(Devolucion, on_delete=models.CASCADE, related_name="detalles")
    producto = models.ForeignKey("productos.Producto", on_delete=models.PROTECT)
    cantidad = models.DecimalField(max_digits=12, decimal_places=3)
    unidad_medida = models.CharField(max_length=3)
    precio_unitario = models.DecimalField(max_digits=12, decimal_places=2)
    subtotal_linea = models.DecimalField(max_digits=12, decimal_places=2)
    vendible = models.BooleanField(default=True)

    class Meta:
        db_table = "devolucion_detalle"
