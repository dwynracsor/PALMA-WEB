from django.db import IntegrityError
from ninja import Router, Schema
from ninja.errors import HttpError

from backend.apps.compras.models import FacturaCompra
from backend.apps.compras.services import crear_compra
from backend.apps.productos.models import Proveedor
from backend.apps.usuarios.models import Accion, Modulo
from backend.apps.usuarios.permisos import require_permiso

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
    idempotency_key: str | None = None
    items: list[ItemCompraIn]


def compra_out(compra: FacturaCompra):
    return {
        "id": compra.id,
        "total_compra": float(compra.total_compra),
        "proveedor": compra.proveedor.nombre_empresa,
    }


def _compra_existente(key: str | None, empleado):
    if not key:
        return None
    return FacturaCompra.objects.select_related("proveedor").filter(idempotency_key=key, empleado=empleado).first()


@router.get("/proveedores")
def listar_proveedores(request, q: str = ""):
    require_permiso(request, Modulo.COMPRAS, Accion.VER)
    qs = Proveedor.objects.filter(activo=True)
    if q:
        qs = qs.filter(nombre_empresa__icontains=q)
    return list(qs.order_by("nombre_empresa").values("id", "nombre_empresa", "nit", "telefono", "email", "ciudad"))


@router.post("/proveedores")
def crear_proveedor(request, payload: ProveedorIn):
    require_permiso(request, Modulo.COMPRAS, Accion.CREAR)
    p = Proveedor.objects.create(**payload.dict())
    return {"id": p.id, "nombre_empresa": p.nombre_empresa}


@router.post("/compras")
def crear_compra_api(request, payload: CompraIn):
    require_permiso(request, Modulo.COMPRAS, Accion.CREAR)
    key = (payload.idempotency_key or "").strip() or None
    existente = _compra_existente(key, request.user)
    if existente is not None:
        return compra_out(existente)
    try:
        compra = crear_compra(empleado=request.user, payload=payload.model_dump())
    except IntegrityError:
        existente = _compra_existente(key, request.user)
        if existente is not None:
            return compra_out(existente)
        raise HttpError(409, "No se pudo registrar la compra por un conflicto de idempotencia.")
    except Exception as e:
        raise HttpError(400, str(e))
    return compra_out(compra)


@router.get("/compras")
def listar_compras(request):
    require_permiso(request, Modulo.COMPRAS, Accion.VER)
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
