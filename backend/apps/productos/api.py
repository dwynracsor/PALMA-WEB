from decimal import Decimal

from django.db.models import Q
from ninja import Router, Schema
from ninja.errors import HttpError

from backend.apps.inventario.services import obtener_o_crear_inventario
from backend.apps.productos.models import Categoria, Producto, Proveedor

router = Router(tags=["productos"])


class CategoriaOut(Schema):
    id: int
    nombre_categoria: str


class ProductoOut(Schema):
    id: int
    sku_codigo_barras: str | None
    nombre_producto: str
    categoria: str
    id_categoria: int
    proveedor_principal: str | None
    tipo_venta: str
    unidad_medida: str
    precio_venta: float
    stock_actual: float
    stock_minimo: float
    alerta: str
    activo: bool


class ProductoIn(Schema):
    sku_codigo_barras: str | None = None
    nombre_producto: str
    id_categoria: int
    id_proveedor_principal: int | None = None
    tipo_venta: str
    unidad_medida: str
    precio_venta: float
    contenido_neto_g: float | None = None
    stock_minimo: float = 0
    activo: bool = True


def serialize_producto(p: Producto) -> dict:
    inv = getattr(p, "inventario", None)
    if inv is None:
        inv = obtener_o_crear_inventario(p)
    stock = Decimal(inv.stock_actual)
    minimo = Decimal(p.stock_minimo)
    if stock <= 0:
        alerta = "SIN_STOCK"
    elif stock <= minimo:
        alerta = "BAJO_STOCK"
    else:
        alerta = "OK"
    return {
        "id": p.id,
        "sku_codigo_barras": p.sku_codigo_barras,
        "nombre_producto": p.nombre_producto,
        "categoria": p.categoria.nombre_categoria,
        "id_categoria": p.categoria_id,
        "proveedor_principal": p.proveedor_principal.nombre_empresa if p.proveedor_principal else None,
        "tipo_venta": p.tipo_venta,
        "unidad_medida": p.unidad_medida,
        "precio_venta": float(p.precio_venta),
        "stock_actual": float(stock),
        "stock_minimo": float(minimo),
        "alerta": alerta,
        "activo": p.activo,
    }


def require_auth(request):
    if not request.user.is_authenticated:
        raise HttpError(401, "No autenticado.")


def require_admin(request):
    require_auth(request)
    if not getattr(request.user, "es_admin", False):
        raise HttpError(403, "Solo administrador.")


@router.get("/categorias", response=list[CategoriaOut])
def listar_categorias(request):
    return list(Categoria.objects.all().order_by("nombre_categoria").values("id", "nombre_categoria"))


@router.get("/productos", response=list[ProductoOut])
def listar_productos(request, q: str = "", categoria: int | None = None, alerta: str = "", solo_activos: bool = True):
    require_auth(request)
    qs = Producto.objects.select_related("categoria", "proveedor_principal", "inventario")
    if solo_activos:
        qs = qs.filter(activo=True)
    if q:
        qs = qs.filter(Q(nombre_producto__icontains=q) | Q(sku_codigo_barras__icontains=q))
    if categoria:
        qs = qs.filter(categoria_id=categoria)
    data = [serialize_producto(p) for p in qs.order_by("nombre_producto")]
    if alerta:
        data = [p for p in data if p["alerta"] == alerta]
    return data


@router.get("/productos/barcode/{sku}", response=ProductoOut)
def producto_por_barcode(request, sku: str):
    require_auth(request)
    p = Producto.objects.select_related("categoria", "proveedor_principal", "inventario").filter(
        sku_codigo_barras=sku.strip(), activo=True
    ).first()
    if not p:
        raise HttpError(404, "Producto no encontrado para ese código de barras.")
    return serialize_producto(p)


@router.get("/productos/{producto_id}", response=ProductoOut)
def obtener_producto(request, producto_id: int):
    require_auth(request)
    p = Producto.objects.select_related("categoria", "proveedor_principal", "inventario").filter(pk=producto_id).first()
    if not p:
        raise HttpError(404, "Producto no encontrado.")
    return serialize_producto(p)


@router.post("/productos", response=ProductoOut)
def crear_producto(request, payload: ProductoIn):
    require_admin(request)
    p = Producto.objects.create(
        sku_codigo_barras=(payload.sku_codigo_barras or None),
        nombre_producto=payload.nombre_producto.strip(),
        categoria_id=payload.id_categoria,
        proveedor_principal_id=payload.id_proveedor_principal,
        tipo_venta=payload.tipo_venta,
        unidad_medida=payload.unidad_medida,
        precio_venta=payload.precio_venta,
        contenido_neto_g=payload.contenido_neto_g,
        stock_minimo=payload.stock_minimo,
        activo=payload.activo,
    )
    obtener_o_crear_inventario(p)
    p = Producto.objects.select_related("categoria", "proveedor_principal", "inventario").get(pk=p.id)
    return serialize_producto(p)


@router.put("/productos/{producto_id}", response=ProductoOut)
def actualizar_producto(request, producto_id: int, payload: ProductoIn):
    require_admin(request)
    p = Producto.objects.filter(pk=producto_id).first()
    if not p:
        raise HttpError(404, "Producto no encontrado.")
    p.sku_codigo_barras = payload.sku_codigo_barras or None
    p.nombre_producto = payload.nombre_producto.strip()
    p.categoria_id = payload.id_categoria
    p.proveedor_principal_id = payload.id_proveedor_principal
    p.tipo_venta = payload.tipo_venta
    p.unidad_medida = payload.unidad_medida
    p.precio_venta = payload.precio_venta
    p.contenido_neto_g = payload.contenido_neto_g
    p.stock_minimo = payload.stock_minimo
    p.activo = payload.activo
    p.save()
    obtener_o_crear_inventario(p)
    p = Producto.objects.select_related("categoria", "proveedor_principal", "inventario").get(pk=p.id)
    return serialize_producto(p)
