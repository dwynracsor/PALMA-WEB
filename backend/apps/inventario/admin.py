from django.contrib import admin
from .models import Inventario, MovimientoInventario


@admin.register(Inventario)
class InventarioAdmin(admin.ModelAdmin):
    list_display = ("producto", "stock_actual", "actualizado_en")


@admin.register(MovimientoInventario)
class MovimientoInventarioAdmin(admin.ModelAdmin):
    list_display = ("fecha_movimiento", "producto", "tipo_movimiento", "direccion", "cantidad", "empleado")
    list_filter = ("tipo_movimiento", "direccion")
