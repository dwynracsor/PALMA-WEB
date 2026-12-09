from decimal import Decimal

from django.conf import settings
from django.db import models
from django.utils import timezone


class Categoria(models.Model):
    nombre_categoria = models.CharField(max_length=100, unique=True)

    class Meta:
        db_table = "categoria"
        verbose_name_plural = "categorias"

    def __str__(self):
        return self.nombre_categoria


class Proveedor(models.Model):
    nombre_empresa = models.CharField(max_length=150)
    nit = models.CharField(max_length=20, unique=True, null=True, blank=True)
    telefono = models.CharField(max_length=20, blank=True, default="")
    email = models.EmailField(blank=True, default="")
    direccion = models.CharField(max_length=200, blank=True, default="")
    ciudad = models.CharField(max_length=100, blank=True, default="")
    activo = models.BooleanField(default=True)

    class Meta:
        db_table = "proveedor"

    def __str__(self):
        return self.nombre_empresa


class Producto(models.Model):
    class TipoVenta(models.TextChoices):
        PESO = "PESO", "Por peso"
        UNIDAD = "UNIDAD", "Por unidad"

    class UnidadMedida(models.TextChoices):
        G = "G", "Gramos"
        KG = "KG", "Kilogramos"
        UND = "UND", "Unidad"

    sku_codigo_barras = models.CharField(max_length=50, unique=True, null=True, blank=True)
    nombre_producto = models.CharField(max_length=150)
    categoria = models.ForeignKey(Categoria, on_delete=models.PROTECT, related_name="productos")
    proveedor_principal = models.ForeignKey(
        Proveedor, on_delete=models.SET_NULL, null=True, blank=True, related_name="productos"
    )
    tipo_venta = models.CharField(max_length=10, choices=TipoVenta.choices)
    unidad_medida = models.CharField(max_length=3, choices=UnidadMedida.choices)
    precio_venta = models.DecimalField(max_digits=12, decimal_places=2)  # por KG (PESO) o por UND
    imagen_url = models.URLField(max_length=500, blank=True, default="")  # imagen opcional para el catálogo público
    contenido_neto_g = models.DecimalField(max_digits=12, decimal_places=3, null=True, blank=True)
    stock_minimo = models.DecimalField(max_digits=12, decimal_places=3, default=0)
    activo = models.BooleanField(default=True)
    fecha_creacion = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "producto"

    def clean(self):
        from django.core.exceptions import ValidationError

        if self.tipo_venta == self.TipoVenta.PESO and self.unidad_medida not in (self.UnidadMedida.G, self.UnidadMedida.KG):
            raise ValidationError("Producto por peso debe usar unidad G o KG.")
        if self.tipo_venta == self.TipoVenta.UNIDAD and self.unidad_medida != self.UnidadMedida.UND:
            raise ValidationError("Producto por unidad debe usar unidad UND.")

    def __str__(self):
        return f"{self.nombre_producto} ({self.sku_codigo_barras or 'sin SKU'})"


class Promocion(models.Model):
    """Promoción simple por producto (Q29 simplificada): porcentaje o precio especial."""

    class Tipo(models.TextChoices):
        PORCENTAJE = "PORCENTAJE", "Porcentaje"
        PRECIO_ESPECIAL = "PRECIO_ESPECIAL", "Precio especial"

    producto = models.ForeignKey(Producto, on_delete=models.CASCADE, related_name="promociones")
    tipo = models.CharField(max_length=20, choices=Tipo.choices)
    valor = models.DecimalField(max_digits=12, decimal_places=2)
    fecha_inicio = models.DateTimeField()
    fecha_fin = models.DateTimeField()
    activa = models.BooleanField(default=True)
    creada_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="promociones_creadas"
    )
    fecha_creacion = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "promocion"
        ordering = ["-fecha_creacion"]

    def clean(self):
        from django.core.exceptions import ValidationError

        errores = {}
        valor = Decimal(self.valor) if self.valor is not None else None

        if self.tipo == self.Tipo.PORCENTAJE:
            if valor is None or valor <= 0 or valor >= 100:
                errores["valor"] = "El porcentaje debe ser mayor que 0 y menor que 100."
        elif self.tipo == self.Tipo.PRECIO_ESPECIAL:
            if valor is None or valor <= 0:
                errores["valor"] = "El precio especial debe ser mayor que cero."
            elif self.producto_id:
                precio_venta = (
                    Producto.objects.filter(pk=self.producto_id)
                    .values_list("precio_venta", flat=True)
                    .first()
                )
                if precio_venta is not None and valor >= Decimal(precio_venta):
                    errores["valor"] = "El precio especial debe ser menor que el precio de venta."

        if self.fecha_inicio and self.fecha_fin and self.fecha_fin <= self.fecha_inicio:
            errores["fecha_fin"] = "La fecha de fin debe ser posterior a la fecha de inicio."

        if errores:
            raise ValidationError(errores)

    def esta_vigente(self, ahora=None) -> bool:
        ahora = ahora or timezone.now()
        return bool(self.activa and self.fecha_inicio <= ahora <= self.fecha_fin)

    def calcular_precio(self, precio_base) -> Decimal | None:
        """Precio final de la promo o None si no genera un beneficio real."""
        base = Decimal(str(precio_base)).quantize(Decimal("0.01"))
        if self.tipo == self.Tipo.PORCENTAJE:
            precio = base * (Decimal("1") - (Decimal(self.valor) / Decimal("100")))
        elif self.tipo == self.Tipo.PRECIO_ESPECIAL:
            precio = Decimal(self.valor)
        else:
            return None
        precio = precio.quantize(Decimal("0.01"))
        if precio <= 0 or precio >= base:
            return None
        return precio

    @property
    def descripcion(self) -> str:
        valor = Decimal(self.valor or 0)
        if self.tipo == self.Tipo.PORCENTAJE:
            return f"{valor.normalize():f}% de descuento"
        return f"Precio especial {valor.quantize(Decimal('0.01')):f}"

    def __str__(self):
        return f"{self.producto} · {self.descripcion}"
