from django.contrib import admin
from django.shortcuts import redirect
from django.urls import path
from django.views.generic import TemplateView
from ninja import NinjaAPI

from backend.apps.usuarios.api import router as usuarios_router
from backend.apps.productos.api import router as productos_router
from backend.apps.productos.promociones_api import router as promociones_router
from backend.apps.productos.public_api import router as catalogo_router
from backend.apps.inventario.api import router as inventario_router
from backend.apps.ventas.api import router as ventas_router
from backend.apps.compras.api import router as compras_router
from backend.apps.pedidos.api import router as pedidos_router
from backend.apps.pedidos.public_api import router as pedidos_public_router
from backend.apps.reportes.api import router as reportes_router

api = NinjaAPI(title="PALMA API", version="1.0.0")
api.add_router("/auth", usuarios_router)
api.add_router("/", productos_router)
api.add_router("/", promociones_router)
api.add_router("/", inventario_router)
api.add_router("/", ventas_router)
api.add_router("/", compras_router)
api.add_router("/", pedidos_router)
api.add_router("/", reportes_router)
api.add_router("/public", catalogo_router)
api.add_router("/public", pedidos_public_router)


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
    path("catalogo/", TemplateView.as_view(template_name="catalogo.html"), name="catalogo"),
    path(
        "producto/<str:sku>/",
        TemplateView.as_view(template_name="catalogo.html"),
        name="producto_publico",
    ),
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
    path("pedidos/", ProtectedTemplateView.as_view(template_name="pedidos.html"), name="pedidos"),
    path(
        "promociones/",
        ProtectedTemplateView.as_view(template_name="promociones.html", admin_only=True),
        name="promociones",
    ),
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
    path(
        "reportes/",
        ProtectedTemplateView.as_view(template_name="reportes.html", admin_only=True),
        name="reportes",
    ),
]
