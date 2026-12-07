from django.contrib import admin
from django.shortcuts import redirect
from django.urls import path
from django.views.generic import TemplateView
from ninja import NinjaAPI

from backend.apps.usuarios.api import router as usuarios_router
from backend.apps.productos.api import router as productos_router
from backend.apps.inventario.api import router as inventario_router
from backend.apps.ventas.api import router as ventas_router
from backend.apps.compras.api import router as compras_router

api = NinjaAPI(title="PALMA API", version="1.0.0")
api.add_router("/auth", usuarios_router)
api.add_router("/", productos_router)
api.add_router("/", inventario_router)
api.add_router("/", ventas_router)
api.add_router("/", compras_router)


class ProtectedTemplateView(TemplateView):
    """Sirve templates solo a usuarios autenticados; opcionalmente solo administradores."""

    admin_only = False

    def dispatch(self, request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect("/")
        if self.admin_only and not getattr(request.user, "es_admin", False):
            return redirect("/dashboard/cajero/")
        return super().dispatch(request, *args, **kwargs)


urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", api.urls),
    path("", TemplateView.as_view(template_name="login.html"), name="login"),
    path(
        "dashboard/admin/",
        ProtectedTemplateView.as_view(template_name="dashboard_admin.html", admin_only=True),
        name="dashboard_admin",
    ),
    path(
        "dashboard/cajero/",
        ProtectedTemplateView.as_view(template_name="dashboard_cajero.html"),
        name="dashboard_cajero",
    ),
    path("caja/", ProtectedTemplateView.as_view(template_name="caja.html"), name="caja"),
    path("inventario/", ProtectedTemplateView.as_view(template_name="inventario.html"), name="inventario"),
    path(
        "compras/",
        ProtectedTemplateView.as_view(template_name="compras.html", admin_only=True),
        name="compras",
    ),
    path(
        "cuenta/",
        ProtectedTemplateView.as_view(template_name="cuenta.html", admin_only=True),
        name="cuenta",
    ),
]
