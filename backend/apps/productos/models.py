from django.db import models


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
