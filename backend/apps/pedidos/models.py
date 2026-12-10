from django.conf import settings
from django.db import models
from django.utils import timezone


class Pedido(models.Model):
    class Estado(models.TextChoices):
        CREADO = "CREADO", "Creado"
        PAGO_PENDIENTE = "PAGO_PENDIENTE", "Pago pendiente"
        PAGADO = "PAGADO", "Pagado"
        EN_PREPARACION = "EN_PREPARACION", "En preparación"
        LISTO = "LISTO", "Listo / en camino"
        ENTREGADO = "ENTREGADO", "Entregado"
        CANCELADO = "CANCELADO", "Cancelado"
        VENCIDO = "VENCIDO", "Vencido"

    class Canal(models.TextChoices):
        WEB = "WEB", "Web"

    class TipoEntrega(models.TextChoices):
        RETIRO = "RETIRO", "Retiro en tienda"
        DOMICILIO = "DOMICILIO", "Domicilio"

    numero_pedido = models.CharField(max_length=30, unique=True)
    cliente_nombre = models.CharField(max_length=150)
    cliente_telefono = models.CharField(max_length=30)
    cliente_email = models.EmailField(blank=True, default="")
    cliente_direccion = models.CharField(max_length=255, blank=True, default="")
    cliente_notas = models.CharField(max_length=255, blank=True, default="")

    canal = models.CharField(max_length=10, choices=Canal.choices, default=Canal.WEB)
    tipo_entrega = models.CharField(max_length=15, choices=TipoEntrega.choices, default=TipoEntrega.RETIRO)
    estado = models.CharField(max_length=20, choices=Estado.choices, default=Estado.CREADO)

    subtotal = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    descuento = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    total = models.DecimalField(max_digits=12, decimal_places=2, default=0)

    fecha_creacion = models.DateTimeField(auto_now_add=True)
    fecha_actualizacion = models.DateTimeField(auto_now=True)
    reserva_expira_en = models.DateTimeField(null=True, blank=True)
    fecha_entrega = models.DateTimeField(null=True, blank=True)

    entregado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="pedidos_entregados",
    )
    motivo_cancelacion = models.CharField(max_length=255, blank=True, default="")
    observacion_interna = models.CharField(max_length=255, blank=True, default="")

    class Meta:
        db_table = "pedido"
        ordering = ["-fecha_creacion"]

    def __str__(self):
        return f"{self.numero_pedido} ({self.estado})"

    @property
    def reserva_vencida(self) -> bool:
        return bool(self.reserva_expira_en and self.reserva_expira_en <= timezone.now())

    def puede_cancelarse_por_vencimiento(self) -> bool:
        # BR-07: pagado/en preparación no se cancelan automáticamente por vencimiento.
        return self.estado in {self.Estado.CREADO, self.Estado.PAGO_PENDIENTE}


class DetallePedido(models.Model):
    pedido = models.ForeignKey(Pedido, on_delete=models.CASCADE, related_name="detalles")
    producto = models.ForeignKey("productos.Producto", on_delete=models.PROTECT)
    cantidad = models.DecimalField(max_digits=12, decimal_places=3)  # g o und
    unidad_medida = models.CharField(max_length=3)
    precio_unitario = models.DecimalField(max_digits=12, decimal_places=2)
    precio_base = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    promocion = models.ForeignKey(
        "productos.Promocion", on_delete=models.SET_NULL, null=True, blank=True, related_name="detalles_pedido"
    )
    descuento_promocion = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    subtotal_linea = models.DecimalField(max_digits=12, decimal_places=2)

    class Meta:
        db_table = "pedido_detalle"

    def __str__(self):
        return f"{self.pedido.numero_pedido} · {self.producto_id}"


class ReservaInventario(models.Model):
    class Estado(models.TextChoices):
        ACTIVA = "ACTIVA", "Activa"
        LIBERADA = "LIBERADA", "Liberada"
        CONSUMIDA = "CONSUMIDA", "Consumida"
        VENCIDA = "VENCIDA", "Vencida"

    pedido = models.ForeignKey(Pedido, on_delete=models.CASCADE, related_name="reservas")
    detalle = models.OneToOneField(DetallePedido, on_delete=models.CASCADE, related_name="reserva")
    producto = models.ForeignKey("productos.Producto", on_delete=models.PROTECT, related_name="reservas")
    cantidad_base = models.DecimalField(max_digits=12, decimal_places=3)  # g o und según tipo
    unidad_base = models.CharField(max_length=3)
    estado = models.CharField(max_length=12, choices=Estado.choices, default=Estado.ACTIVA)
    vence_en = models.DateTimeField()
    creada_en = models.DateTimeField(auto_now_add=True)
    liberada_en = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "reserva_inventario"
        indexes = [
            models.Index(fields=["producto", "estado"]),
            models.Index(fields=["estado", "vence_en"]),
        ]

    def __str__(self):
        return f"Reserva {self.pedido_id} {self.producto_id} {self.cantidad_base} ({self.estado})"


class PagoPedido(models.Model):
    """Pago simulado de pedido. No procesa dinero real."""

    class Estado(models.TextChoices):
        PENDIENTE = "PENDIENTE", "Pendiente"
        APROBADO = "APROBADO", "Aprobado"
        RECHAZADO = "RECHAZADO", "Rechazado"

    pedido = models.ForeignKey(Pedido, on_delete=models.CASCADE, related_name="pagos")
    estado = models.CharField(max_length=10, choices=Estado.choices, default=Estado.PENDIENTE)
    es_prueba = models.BooleanField(default=True)
    referencia = models.CharField(max_length=100, blank=True, default="")
    monto = models.DecimalField(max_digits=12, decimal_places=2)
    fecha_creacion = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "pago_pedido"
        ordering = ["-fecha_creacion"]

    def __str__(self):
        return f"Pago {self.pedido_id} {self.estado} ({'SIMULADO' if self.es_prueba else 'REAL'})"
