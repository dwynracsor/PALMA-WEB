from django.conf import settings
from django.db import models


class Inventario(models.Model):
    producto = models.OneToOneField("productos.Producto", on_delete=models.CASCADE, related_name="inventario")
    stock_actual = models.DecimalField(max_digits=12, decimal_places=3, default=0)  # g para PESO, und para UNIDAD
    actualizado_en = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "inventario"

    def estado_alerta(self):
        minimo = self.producto.stock_minimo
        if self.stock_actual <= 0:
            return "SIN_STOCK"
        if self.stock_actual <= minimo:
            return "BAJO_STOCK"
        return "OK"

    def __str__(self):
        return f"{self.producto.nombre_producto}: {self.stock_actual}"


class MovimientoInventario(models.Model):
    class Tipo(models.TextChoices):
        VENTA = "VENTA", "Venta"
        COMPRA = "COMPRA", "Compra"
        MERMA = "MERMA", "Merma"
        AJUSTE = "AJUSTE", "Ajuste"
        ANULACION = "ANULACION", "Anulación"
        PEDIDO = "PEDIDO", "Pedido"

    class Direccion(models.TextChoices):
        ENTRADA = "ENTRADA", "Entrada"
        SALIDA = "SALIDA", "Salida"

    class Motivo(models.TextChoices):
        DANO = "DANO", "Daño"
        DESCOMPOSICION = "DESCOMPOSICION", "Descomposición"
        VENCIMIENTO = "VENCIMIENTO", "Vencimiento"
        AJUSTE_MANUAL = "AJUSTE_MANUAL", "Ajuste manual"
        VENTA = "VENTA", "Venta"
        COMPRA = "COMPRA", "Compra"
        ANULACION = "ANULACION", "Anulación"

    producto = models.ForeignKey("productos.Producto", on_delete=models.PROTECT, related_name="movimientos")
    tipo_movimiento = models.CharField(max_length=20, choices=Tipo.choices)
    direccion = models.CharField(max_length=10, choices=Direccion.choices)
    cantidad = models.DecimalField(max_digits=12, decimal_places=3)
    unidad_medida = models.CharField(max_length=3)
    stock_antes = models.DecimalField(max_digits=12, decimal_places=3)
    stock_despues = models.DecimalField(max_digits=12, decimal_places=3)
    motivo = models.CharField(max_length=30, choices=Motivo.choices, null=True, blank=True)
    observacion = models.CharField(max_length=255, blank=True, default="")
    empleado = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    factura = models.ForeignKey("ventas.Factura", null=True, blank=True, on_delete=models.SET_NULL)
    factura_compra = models.ForeignKey("compras.FacturaCompra", null=True, blank=True, on_delete=models.SET_NULL)
    fecha_movimiento = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "movimiento_inventario"
        ordering = ["-fecha_movimiento"]


class Merma(models.Model):
    class Estado(models.TextChoices):
        PENDIENTE = "PENDIENTE", "Pendiente"
        APROBADA = "APROBADA", "Aprobada"
        RECHAZADA = "RECHAZADA", "Rechazada"

    producto = models.ForeignKey("productos.Producto", on_delete=models.PROTECT, related_name="mermas")
    cantidad = models.DecimalField(max_digits=12, decimal_places=3)
    unidad_medida = models.CharField(max_length=3)
    motivo = models.CharField(max_length=30)
    observacion = models.CharField(max_length=255, blank=True, default="")
    estado = models.CharField(max_length=10, choices=Estado.choices, default=Estado.PENDIENTE)
    solicitado_por = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="mermas_solicitadas")
    resuelto_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="mermas_resueltas"
    )
    fecha_solicitud = models.DateTimeField(auto_now_add=True)
    fecha_resolucion = models.DateTimeField(null=True, blank=True)
    movimiento = models.ForeignKey(
        MovimientoInventario, null=True, blank=True, on_delete=models.SET_NULL, related_name="merma"
    )

    class Meta:
        db_table = "merma"
        ordering = ["-fecha_solicitud"]
