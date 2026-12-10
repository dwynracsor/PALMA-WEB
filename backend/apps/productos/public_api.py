from decimal import Decimal

from django.db.models import Q
from ninja import Router, Schema
from ninja.errors import HttpError

from backend.apps.inventario.services import cantidad_reservada_producto
from backend.apps.productos.models import Producto
from backend.apps.productos.services import calcular_precio_vigente

router = Router(tags=["catálogo público"])


class PublicProductoOut(Schema):
    id: int
    sku_codigo_barras: str | None
    nombre_producto: str
    categoria: str
    id_categoria: int
    tipo_venta: str
    unidad_medida: str
    precio_venta: float
    precio_vigente: float
    ahorro: float
    imagen_url: str | None
    stock_actual: float
    stock_disponible: float
    alerta: str
    disponible: bool
    promocion: str | None
    promocion_fin: str | None


def _serialize_publico(p: Producto) -> dict:
    """Misma fuente de precio/stock que usa el POS, sin exigir autenticación."""
    inv = getattr(p, "inventario", None)
    stock = Decimal(inv.stock_actual) if inv is not None else Decimal("0")
    reservado = cantidad_reservada_producto(p.id)
    disponible = stock - reservado
    if disponible < 0:
        disponible = Decimal("0")
    minimo = Decimal(p.stock_minimo or 0)
    if disponible <= 0:
        alerta = "SIN_STOCK"
    elif disponible <= minimo:
        alerta = "BAJO_STOCK"
    else:
        alerta = "OK"
    precio = calcular_precio_vigente(p)
    promocion = precio.promocion
    return {
        "id": p.id,
        "sku_codigo_barras": p.sku_codigo_barras,
        "nombre_producto": p.nombre_producto,
        "categoria": p.categoria.nombre_categoria,
        "id_categoria": p.categoria_id,
        "tipo_venta": p.tipo_venta,
        "unidad_medida": p.unidad_medida,
        "precio_venta": float(precio.precio_base),
        "precio_vigente": float(precio.precio_final),
        "ahorro": float(precio.ahorro),
        "imagen_url": p.imagen_url or None,
        "stock_actual": float(stock),
        "stock_disponible": float(disponible),
        "alerta": alerta,
        "disponible": disponible > 0,
        "promocion": promocion.descripcion if promocion else None,
        "promocion_fin": promocion.fecha_fin.isoformat() if promocion else None,
    }


@router.get("/catalogo", response=list[PublicProductoOut])
def catalogo_publico(request, q: str = "", categoria: int | None = None, solo_disponibles: bool = False):
    qs = (
        Producto.objects.select_related("categoria", "inventario")
        .prefetch_related("promociones")
        .filter(activo=True)
        .order_by("nombre_producto")
    )
    if q:
        qs = qs.filter(Q(nombre_producto__icontains=q) | Q(sku_codigo_barras__icontains=q))
    if categoria:
        qs = qs.filter(categoria_id=categoria)
    data = [_serialize_publico(p) for p in qs]
    if solo_disponibles:
        data = [p for p in data if p["disponible"]]
    return data


@router.get("/productos/{sku}", response=PublicProductoOut)
def producto_publico(request, sku: str):
    codigo = (sku or "").strip()
    if not codigo:
        raise HttpError(404, "Producto no encontrado.")
    p = (
        Producto.objects.select_related("categoria", "inventario")
        .prefetch_related("promociones")
        .filter(sku_codigo_barras__iexact=codigo, activo=True)
        .first()
    )
    if not p:
        raise HttpError(404, "Producto no encontrado.")
    return _serialize_publico(p)
