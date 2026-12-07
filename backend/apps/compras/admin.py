from django.contrib import admin
from .models import DetalleCompra, FacturaCompra


class DetalleCompraInline(admin.TabularInline):
    model = DetalleCompra
    extra = 0


@admin.register(FacturaCompra)
class FacturaCompraAdmin(admin.ModelAdmin):
    list_display = ("id", "numero_factura_proveedor", "proveedor", "fecha_compra", "total_compra")
    inlines = [DetalleCompraInline]
