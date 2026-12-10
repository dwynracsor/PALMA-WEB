from ninja import Router, Schema
from ninja.errors import HttpError

from .services import crear_pedido_publico, serialize_pedido

router = Router(tags=["pedidos públicos"])


class ItemPedidoIn(Schema):
    id_producto: int
    cantidad: float
    unidad_medida: str | None = None


class PedidoPublicoIn(Schema):
    cliente_nombre: str
    cliente_telefono: str
    cliente_email: str = ""
    cliente_direccion: str = ""
    cliente_notas: str = ""
    tipo_entrega: str = "RETIRO"
    items: list[ItemPedidoIn]


@router.post("/pedidos")
def crear_pedido(request, payload: PedidoPublicoIn):
    try:
        pedido = crear_pedido_publico(payload=payload.model_dump())
    except Exception as e:
        msg = str(e)
        if "Stock insuficiente" in msg or "agot" in msg.lower():
            raise HttpError(409, msg)
        raise HttpError(400, msg)
    return serialize_pedido(pedido)
