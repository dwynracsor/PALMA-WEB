from django.contrib import admin
from .models import CajaSesion, Cliente, DetalleFactura, Factura


@admin.register(CajaSesion)
class CajaSesionAdmin(admin.ModelAdmin):
    list_display = ("id", "empleado", "estado", "fecha_apertura", "fecha_cierre")


@admin.register(Cliente)
class ClienteAdmin(admin.ModelAdmin):
    list_display = ("id", "nombre_cliente", "documento_identidad")


class DetalleInline(admin.TabularInline):
    model = DetalleFactura
    extra = 0


@admin.register(Factura)
class FacturaAdmin(admin.ModelAdmin):
    list_display = ("numero_factura", "fecha_factura", "empleado", "total", "metodo_pago", "estado")
    inlines = [DetalleInline]
