from django.shortcuts import get_object_or_404
from ninja import Router, Schema
from ninja.errors import HttpError

from backend.apps.usuarios.models import Accion, Modulo
from backend.apps.usuarios.permisos import require_permiso

from .models import Pedido
from .services import cambiar_estado_pedido, expirar_reservas, serialize_pedido, simular_pago_pedido

router = Router(tags=["pedidos"])


class CambioEstadoPedidoIn(Schema):
    estado: str
    motivo: str = ""
    observacion: str = ""


class SimularPagoIn(Schema):
    resultado: str  # PENDIENTE | APROBADO | RECHAZADO
    referencia: str = ""


@router.get("/pedidos")
def listar_pedidos(request, estado: str = "", q: str = ""):
    require_permiso(request, Modulo.PEDIDOS, Accion.VER)
    expirar_reservas()
    qs = Pedido.objects.prefetch_related(
        "detalles__producto", "detalles__promocion", "detalles__reserva", "pagos"
    ).select_related("entregado_por")
    if estado:
        qs = qs.filter(estado=estado.upper())
    if q:
        q = q.strip()
        qs = qs.filter(
            numero_pedido__icontains=q
        ) | qs.filter(cliente_nombre__icontains=q) | qs.filter(cliente_telefono__icontains=q)
    return [serialize_pedido(p) for p in qs.order_by("-fecha_creacion")[:200]]


@router.get("/pedidos/{pedido_id}")
def detalle_pedido(request, pedido_id: int):
    require_permiso(request, Modulo.PEDIDOS, Accion.VER)
    expirar_reservas()
    pedido = get_object_or_404(
        Pedido.objects.prefetch_related(
            "detalles__producto", "detalles__promocion", "detalles__reserva", "pagos"
        ).select_related("entregado_por"),
        pk=pedido_id,
    )
    return serialize_pedido(pedido)


@router.post("/pedidos/{pedido_id}/estado")
def cambiar_estado(request, pedido_id: int, payload: CambioEstadoPedidoIn):
    require_permiso(request, Modulo.PEDIDOS, Accion.EDITAR)
    try:
        pedido = cambiar_estado_pedido(
            pedido_id=pedido_id,
            nuevo_estado=payload.estado,
            usuario=request.user,
            motivo=payload.motivo,
            observacion=payload.observacion,
        )
    except Pedido.DoesNotExist:
        raise HttpError(404, "Pedido no encontrado.")
    except ValueError as e:
        raise HttpError(400, str(e))
    pedido = Pedido.objects.prefetch_related(
        "detalles__producto", "detalles__promocion", "detalles__reserva", "pagos"
    ).select_related("entregado_por").get(pk=pedido.id)
    return serialize_pedido(pedido)


@router.post("/pedidos/{pedido_id}/pago-simulado")
def pago_simulado(request, pedido_id: int, payload: SimularPagoIn):
    require_permiso(request, Modulo.PEDIDOS, Accion.EDITAR)
    try:
        pedido = simular_pago_pedido(
            pedido_id=pedido_id,
            resultado=payload.resultado,
            referencia=payload.referencia,
        )
    except Pedido.DoesNotExist:
        raise HttpError(404, "Pedido no encontrado.")
    except ValueError as e:
        raise HttpError(400, str(e))
    pedido = Pedido.objects.prefetch_related(
        "detalles__producto", "detalles__promocion", "detalles__reserva", "pagos"
    ).select_related("entregado_por").get(pk=pedido.id)
    return serialize_pedido(pedido)
