from datetime import datetime
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.utils import timezone
from ninja import Router, Schema
from ninja.errors import HttpError

from backend.apps.productos.models import Producto, Promocion
from backend.apps.usuarios.models import Accion, Modulo
from backend.apps.usuarios.permisos import require_permiso

router = Router(tags=["promociones"])


class PromocionIn(Schema):
    id_producto: int
    tipo: str
    valor: float
    fecha_inicio: datetime
    fecha_fin: datetime
    activa: bool = True


class PromocionOut(Schema):
    id: int
    id_producto: int
    nombre_producto: str
    sku_codigo_barras: str | None
    tipo: str
    valor: float
    descripcion: str
    fecha_inicio: datetime
    fecha_fin: datetime
    activa: bool
    vigente: bool
    precio_base: float
    precio_promocional: float | None
    ahorro: float
    creada_por: str
    fecha_creacion: datetime


def _error_validacion(e: ValidationError) -> str:
    if hasattr(e, "message_dict"):
        return "; ".join(f"{campo}: {' '.join(mensajes)}" for campo, mensajes in e.message_dict.items())
    return "; ".join(e.messages)


def _validar(promo: Promocion):
    try:
        promo.full_clean()
    except ValidationError as e:
        raise HttpError(400, _error_validacion(e))


def serialize_promocion(promo: Promocion, ahora=None) -> dict:
    ahora = ahora or timezone.now()
    base = Decimal(promo.producto.precio_venta).quantize(Decimal("0.01"))
    precio = promo.calcular_precio(base)
    return {
        "id": promo.id,
        "id_producto": promo.producto_id,
        "nombre_producto": promo.producto.nombre_producto,
        "sku_codigo_barras": promo.producto.sku_codigo_barras,
        "tipo": promo.tipo,
        "valor": float(promo.valor),
        "descripcion": promo.descripcion,
        "fecha_inicio": promo.fecha_inicio,
        "fecha_fin": promo.fecha_fin,
        "activa": promo.activa,
        "vigente": promo.esta_vigente(ahora),
        "precio_base": float(base),
        "precio_promocional": float(precio) if precio is not None else None,
        "ahorro": float((base - precio).quantize(Decimal("0.01"))) if precio is not None else 0.0,
        "creada_por": promo.creada_por.nombre_completo,
        "fecha_creacion": promo.fecha_creacion,
    }


@router.get("/promociones", response=list[PromocionOut])
def listar_promociones(request, producto_id: int | None = None, solo_vigentes: bool = False):
    require_permiso(request, Modulo.PROMOCIONES, Accion.VER)
    qs = Promocion.objects.select_related("producto", "creada_por")
    if producto_id:
        qs = qs.filter(producto_id=producto_id)
    if solo_vigentes:
        ahora = timezone.now()
        qs = qs.filter(activa=True, fecha_inicio__lte=ahora, fecha_fin__gte=ahora)
    ahora = timezone.now()
    return [serialize_promocion(p, ahora=ahora) for p in qs.order_by("-fecha_creacion")]


@router.get("/promociones/{promocion_id}", response=PromocionOut)
def obtener_promocion(request, promocion_id: int):
    require_permiso(request, Modulo.PROMOCIONES, Accion.VER)
    promo = (
        Promocion.objects.select_related("producto", "creada_por").filter(pk=promocion_id).first()
    )
    if not promo:
        raise HttpError(404, "Promoción no encontrada.")
    return serialize_promocion(promo)


@router.post("/promociones", response=PromocionOut)
def crear_promocion(request, payload: PromocionIn):
    require_permiso(request, Modulo.PROMOCIONES, Accion.CREAR)
    producto = Producto.objects.filter(pk=payload.id_producto).first()
    if not producto:
        raise HttpError(400, "El producto indicado no existe.")

    promo = Promocion(
        producto=producto,
        tipo=payload.tipo,
        valor=Decimal(str(payload.valor)),
        fecha_inicio=payload.fecha_inicio,
        fecha_fin=payload.fecha_fin,
        activa=payload.activa,
        creada_por=request.user,
    )
    _validar(promo)
    promo.save()
    promo = Promocion.objects.select_related("producto", "creada_por").get(pk=promo.id)
    return serialize_promocion(promo)


@router.put("/promociones/{promocion_id}", response=PromocionOut)
def actualizar_promocion(request, promocion_id: int, payload: PromocionIn):
    require_permiso(request, Modulo.PROMOCIONES, Accion.EDITAR)
    promo = Promocion.objects.filter(pk=promocion_id).first()
    if not promo:
        raise HttpError(404, "Promoción no encontrada.")
    producto = Producto.objects.filter(pk=payload.id_producto).first()
    if not producto:
        raise HttpError(400, "El producto indicado no existe.")

    promo.producto = producto
    promo.tipo = payload.tipo
    promo.valor = Decimal(str(payload.valor))
    promo.fecha_inicio = payload.fecha_inicio
    promo.fecha_fin = payload.fecha_fin
    promo.activa = payload.activa
    _validar(promo)
    promo.save()
    promo = Promocion.objects.select_related("producto", "creada_por").get(pk=promo.id)
    return serialize_promocion(promo)


@router.post("/promociones/{promocion_id}/desactivar", response=PromocionOut)
def desactivar_promocion(request, promocion_id: int):
    require_permiso(request, Modulo.PROMOCIONES, Accion.EDITAR)
    promo = Promocion.objects.filter(pk=promocion_id).first()
    if not promo:
        raise HttpError(404, "Promoción no encontrada.")
    promo.activa = False
    promo.save(update_fields=["activa"])
    promo = Promocion.objects.select_related("producto", "creada_por").get(pk=promo.id)
    return serialize_promocion(promo)
