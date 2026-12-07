from ninja import Router, Schema
from ninja.errors import HttpError

from backend.apps.compras.models import FacturaCompra
from backend.apps.compras.services import crear_compra
from backend.apps.productos.models import Proveedor

router = Router(tags=["compras"])


class ProveedorIn(Schema):
    nombre_empresa: str
    nit: str | None = None
    telefono: str = ""
    email: str = ""
    direccion: str = ""
    ciudad: str = ""
    activo: bool = True


class ItemCompraIn(Schema):
    id_producto: int
    cantidad: float
    unidad_medida: str
    costo_unitario: float


class CompraIn(Schema):
    id_proveedor: int
    numero_factura_proveedor: str = ""
    fecha_compra: str | None = None
    observacion: str = ""
    items: list[ItemCompraIn]


def require_auth(request):
    if not request.user.is_authenticated:
        raise HttpError(401, "No autenticado.")


def require_admin(request):
    require_auth(request)
    if not getattr(request.user, "es_admin", False):
        raise HttpError(403, "Solo administrador.")


@router.get("/proveedores")
def listar_proveedores(request, q: str = ""):
    require_auth(request)
    qs = Proveedor.objects.filter(activo=True)
    if q:
        qs = qs.filter(nombre_empresa__icontains=q)
    return list(qs.order_by("nombre_empresa").values("id", "nombre_empresa", "nit", "telefono", "email", "ciudad"))


@router.post("/proveedores")
def crear_proveedor(request, payload: ProveedorIn):
    require_admin(request)
    p = Proveedor.objects.create(**payload.dict())
    return {"id": p.id, "nombre_empresa": p.nombre_empresa}


@router.post("/compras")
def crear_compra_api(request, payload: CompraIn):
    require_admin(request)
    try:
        compra = crear_compra(empleado=request.user, payload=payload.dict())
    except Exception as e:
        raise HttpError(400, str(e))
    return {"id": compra.id, "total_compra": float(compra.total_compra), "proveedor": compra.proveedor.nombre_empresa}


@router.get("/compras")
def listar_compras(request):
    require_auth(request)
    qs = FacturaCompra.objects.select_related("proveedor", "empleado").order_by("-fecha_compra")[:100]
    return [
        {
            "id": c.id,
            "numero_factura_proveedor": c.numero_factura_proveedor,
            "proveedor": c.proveedor.nombre_empresa,
            "fecha_compra": c.fecha_compra.isoformat(),
            "total_compra": float(c.total_compra),
            "empleado": c.empleado.nombre_completo,
        }
        for c in qs
    ]
