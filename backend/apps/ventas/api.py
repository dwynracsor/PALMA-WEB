from decimal import Decimal

from django.shortcuts import get_object_or_404
from django.utils import timezone
from ninja import Router, Schema
from ninja.errors import HttpError

from backend.apps.ventas.models import CajaSesion, Devolucion, Factura, MovimientoCaja, Pago
from backend.apps.ventas.services import (
    anular_venta,
    crear_devolucion,
    crear_venta,
    obtener_caja_abierta,
    registrar_movimiento_caja,
    resumen_caja,
)

router = Router(tags=["ventas"])


class CajaAbrirIn(Schema):
    monto_inicial: float = 0


class CajaCerrarIn(Schema):
    monto_final_real: float
    observacion: str = ""


class MovimientoCajaIn(Schema):
    tipo: str
    monto: float
    motivo: str = ""


class AnulacionIn(Schema):
    motivo: str


class PagoIn(Schema):
    metodo: str
    monto: float
    referencia: str = ""


class ItemVentaIn(Schema):
    id_producto: int
    cantidad: float
    unidad_medida: str


class VentaIn(Schema):
    id_cliente: int | None = None
    metodo_pago: str = "EFECTIVO"
    monto_recibido: float = 0
    descuento: float = 0
    referencia: str = ""
    pagos: list[PagoIn] | None = None
    items: list[ItemVentaIn]


class ItemDevolucionIn(Schema):
    id_producto: int
    cantidad: float
    unidad_medida: str
    vendible: bool = True


class DevolucionIn(Schema):
    motivo: str
    items: list[ItemDevolucionIn]


def require_auth(request):
    if not request.user.is_authenticated:
        raise HttpError(401, "No autenticado.")


def caja_out(s):
    if not s:
        return None
    return {
        "id": s.id,
        "estado": s.estado,
        "fecha_apertura": s.fecha_apertura.isoformat(),
        "fecha_cierre": s.fecha_cierre.isoformat() if s.fecha_cierre else None,
        "monto_inicial": float(s.monto_inicial),
        "monto_final_esperado": float(s.monto_final_esperado) if s.monto_final_esperado is not None else None,
        "monto_final_real": float(s.monto_final_real) if s.monto_final_real is not None else None,
        "diferencia": (
            float(s.monto_final_real - s.monto_final_esperado)
            if s.monto_final_real is not None and s.monto_final_esperado is not None
            else None
        ),
        "empleado": s.empleado.nombre_completo,
        "resumen": {k: float(v) for k, v in resumen_caja(s).items()},
    }


def movimiento_out(m: MovimientoCaja):
    return {
        "id": m.id,
        "tipo": m.tipo,
        "monto": float(m.monto),
        "motivo": m.motivo,
        "empleado": m.empleado.nombre_completo,
        "autorizado_por": m.autorizado_por.nombre_completo if m.autorizado_por else None,
        "fecha": m.fecha_movimiento.isoformat(),
    }


def pago_out(p: Pago):
    return {
        "metodo": p.metodo,
        "monto": float(p.monto),
        "referencia": p.referencia,
        "estado": p.estado,
    }


def devolucion_out(d: Devolucion):
    return {
        "id": d.id,
        "factura_id": d.factura_id,
        "motivo": d.motivo,
        "total": float(d.total),
        "empleado": d.empleado.nombre_completo,
        "autorizado_por": d.autorizado_por.nombre_completo if d.autorizado_por else None,
        "fecha": d.fecha_devolucion.isoformat(),
        "items": [
            {
                "id_producto": det.producto_id,
                "nombre_producto": det.producto.nombre_producto,
                "cantidad": float(det.cantidad),
                "unidad_medida": det.unidad_medida,
                "precio_unitario": float(det.precio_unitario),
                "subtotal_linea": float(det.subtotal_linea),
                "vendible": det.vendible,
            }
            for det in d.detalles.select_related("producto")
        ],
    }


def factura_out(f: Factura):
    return {
        "id_factura": f.id,
        "numero_factura": f.numero_factura,
        "fecha_factura": f.fecha_factura.isoformat(),
        "empleado": f.empleado.nombre_completo,
        "cliente": f.cliente.nombre_cliente,
        "subtotal": float(f.subtotal),
        "descuento": float(f.descuento),
        "total": float(f.total),
        "metodo_pago": f.metodo_pago,
        "monto_recibido": float(f.monto_recibido),
        "cambio": float(f.cambio),
        "estado": f.estado,
        "motivo_anulacion": f.motivo_anulacion,
        "pagos": [pago_out(p) for p in f.pagos.all()],
        "items": [
            {
                "id_producto": d.producto_id,
                "nombre_producto": d.producto.nombre_producto,
                "cantidad": float(d.cantidad),
                "unidad_medida": d.unidad_medida,
                "precio_unitario": float(d.precio_unitario),
                "subtotal_linea": float(d.subtotal_linea),
            }
            for d in f.detalles.select_related("producto").all()
        ],
    }


@router.get("/caja/actual")
def caja_actual(request):
    require_auth(request)
    return caja_out(obtener_caja_abierta(request.user))


@router.post("/caja/abrir")
def abrir_caja(request, payload: CajaAbrirIn):
    require_auth(request)
    if obtener_caja_abierta(request.user):
        raise HttpError(400, "Ya existe una caja abierta para este usuario.")
    sesion = CajaSesion.objects.create(empleado=request.user, monto_inicial=Decimal(str(payload.monto_inicial)))
    return caja_out(sesion)


@router.post("/caja/cerrar")
def cerrar_caja(request, payload: CajaCerrarIn):
    require_auth(request)
    sesion = obtener_caja_abierta(request.user)
    if not sesion:
        raise HttpError(400, "No hay caja abierta.")
    resumen = resumen_caja(sesion)
    sesion.monto_final_esperado = resumen["monto_final_esperado"]
    sesion.monto_final_real = Decimal(str(payload.monto_final_real)).quantize(Decimal("0.01"))
    sesion.fecha_cierre = timezone.now()
    sesion.estado = CajaSesion.Estado.CERRADA
    sesion.observacion = payload.observacion or ""
    sesion.save()
    return caja_out(sesion)


@router.get("/caja/movimientos")
def listar_movimientos_caja(request):
    require_auth(request)
    sesion = obtener_caja_abierta(request.user)
    if not sesion:
        return []
    qs = sesion.movimientos_caja.select_related("empleado", "autorizado_por")
    return [movimiento_out(m) for m in qs]


@router.post("/caja/movimientos")
def crear_movimiento_caja(request, payload: MovimientoCajaIn):
    require_auth(request)
    sesion = obtener_caja_abierta(request.user)
    if not sesion:
        raise HttpError(400, "No hay caja abierta.")
    try:
        mov = registrar_movimiento_caja(
            sesion=sesion,
            empleado=request.user,
            tipo=payload.tipo,
            monto=payload.monto,
            motivo=payload.motivo,
        )
    except PermissionError as e:
        raise HttpError(403, str(e))
    except Exception as e:
        raise HttpError(400, str(e))
    return movimiento_out(mov)


@router.post("/ventas")
def crear_venta_api(request, payload: VentaIn):
    require_auth(request)
    try:
        factura = crear_venta(empleado=request.user, payload=payload.model_dump())
    except Exception as e:
        raise HttpError(400, str(e))
    return factura_out(factura)


@router.get("/ventas")
def listar_ventas(request):
    require_auth(request)
    qs = (
        Factura.objects.select_related("empleado", "cliente")
        .prefetch_related("detalles__producto", "pagos")
    )
    if not getattr(request.user, "es_admin", False):
        qs = qs.filter(empleado=request.user)
    return [factura_out(f) for f in qs[:100]]


@router.get("/ventas/{factura_id}")
def detalle_venta(request, factura_id: int):
    require_auth(request)
    f = get_object_or_404(
        Factura.objects.select_related("empleado", "cliente").prefetch_related("detalles__producto", "pagos"),
        pk=factura_id,
    )
    if not getattr(request.user, "es_admin", False) and f.empleado_id != request.user.id:
        raise HttpError(403, "No autorizado.")
    return factura_out(f)


@router.post("/ventas/{factura_id}/anular")
def anular_venta_api(request, factura_id: int, payload: AnulacionIn):
    require_auth(request)
    try:
        factura = anular_venta(factura_id=factura_id, empleado=request.user, motivo=payload.motivo)
    except Factura.DoesNotExist:
        raise HttpError(404, "Venta no encontrada.")
    except PermissionError as e:
        raise HttpError(403, str(e))
    except Exception as e:
        raise HttpError(400, str(e))
    return factura_out(factura)


@router.post("/ventas/{factura_id}/devoluciones")
def crear_devolucion_api(request, factura_id: int, payload: DevolucionIn):
    require_auth(request)
    try:
        devolucion = crear_devolucion(
            factura_id=factura_id,
            empleado=request.user,
            motivo=payload.motivo,
            items=[i.model_dump() for i in payload.items],
        )
    except Factura.DoesNotExist:
        raise HttpError(404, "Venta no encontrada.")
    except Exception as e:
        raise HttpError(400, str(e))
    return devolucion_out(devolucion)


@router.get("/ventas/{factura_id}/devoluciones")
def listar_devoluciones(request, factura_id: int):
    require_auth(request)
    factura = get_object_or_404(Factura.objects.select_related("empleado"), pk=factura_id)
    if not getattr(request.user, "es_admin", False) and factura.empleado_id != request.user.id:
        raise HttpError(403, "No autorizado.")
    qs = Devolucion.objects.filter(factura=factura).select_related("empleado", "autorizado_por").prefetch_related(
        "detalles__producto"
    )
    return [devolucion_out(d) for d in qs]
