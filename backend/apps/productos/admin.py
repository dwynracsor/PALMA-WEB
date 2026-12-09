from django.contrib import admin
from .models import Categoria, Producto, Promocion, Proveedor


@admin.register(Categoria)
class CategoriaAdmin(admin.ModelAdmin):
    list_display = ("id", "nombre_categoria")


@admin.register(Proveedor)
class ProveedorAdmin(admin.ModelAdmin):
    list_display = ("id", "nombre_empresa", "nit", "telefono", "activo")
    list_filter = ("activo",)


@admin.register(Producto)
class ProductoAdmin(admin.ModelAdmin):
    list_display = ("id", "nombre_producto", "sku_codigo_barras", "categoria", "tipo_venta", "precio_venta", "activo")
    list_filter = ("tipo_venta", "activo", "categoria")
    search_fields = ("nombre_producto", "sku_codigo_barras")


@admin.register(Promocion)
class PromocionAdmin(admin.ModelAdmin):
    list_display = ("id", "producto", "tipo", "valor", "fecha_inicio", "fecha_fin", "activa")
    list_filter = ("tipo", "activa")
    search_fields = ("producto__nombre_producto", "producto__sku_codigo_barras")
    autocomplete_fields = ("producto",)
