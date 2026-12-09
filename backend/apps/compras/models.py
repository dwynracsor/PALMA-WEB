from django.conf import settings
from django.db import models


class FacturaCompra(models.Model):
    numero_factura_proveedor = models.CharField(max_length=50)
    proveedor = models.ForeignKey("productos.Proveedor", on_delete=models.PROTECT, related_name="compras")
    empleado = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    fecha_compra = models.DateTimeField()
    total_compra = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    observacion = models.CharField(max_length=255, blank=True, default="")
    idempotency_key = models.CharField(max_length=64, unique=True, null=True, blank=True)
    creada_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "factura_compra"
        ordering = ["-fecha_compra"]


class DetalleCompra(models.Model):
    factura_compra = models.ForeignKey(FacturaCompra, on_delete=models.CASCADE, related_name="detalles")
    producto = models.ForeignKey("productos.Producto", on_delete=models.PROTECT)
    cantidad = models.DecimalField(max_digits=12, decimal_places=3)
    unidad_medida = models.CharField(max_length=3)
    costo_unitario = models.DecimalField(max_digits=12, decimal_places=2)
    subtotal_linea = models.DecimalField(max_digits=12, decimal_places=2)

    class Meta:
        db_table = "detalle_compra"
