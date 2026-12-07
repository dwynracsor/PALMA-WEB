from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import Empleado


@admin.register(Empleado)
class EmpleadoAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (("Rol PALMA", {"fields": ("nombre_completo", "rol", "telefono")}),)
    list_display = ("username", "nombre_completo", "rol", "is_active")
    list_filter = ("rol", "is_active")
