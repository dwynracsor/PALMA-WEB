from decimal import Decimal

from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from ninja import Router, Schema
from ninja.errors import HttpError

from backend.apps.inventario.models import Inventario, Merma, MovimientoInventario
from backend.apps.inventario.services import aplicar_movimiento, cantidad_reservada_producto, obtener_o_crear_inventario
from backend.apps.productos.models import Producto
from backend.apps.usuarios.models import Accion, Modulo
from backend.apps.usuarios.permisos import require_permiso
from backend.apps.usuarios.services import usuario_tiene_permiso

router = Router(tags=["inventario"])

MOTIVOS_MERMA_VALIDOS = {"DANO", "DESCOMPOSICION", "VENCIMIENTO", "AJUSTE_MANUAL"}


class MermaIn(Schema):
    producto_id: int
    cantidad: float
    unidad_medida: str
    motivo: str
    observacion: str = ""


class AjusteIn(Schema):
    producto_id: int
    stock_nuevo: float
    observacion: str = ""


def merma_out(m: Merma):
    return {
        "id": m.id,
        "producto_id": m.producto_id,
        "producto": m.producto.nombre_producto,
        "cantidad": float(m.cantidad),
        "unidad_medida": m.unidad_medida,
        "motivo": m.motivo,
        "observacion": m.observacion,
        "estado": m.estado,
        "solicitado_por": m.solicitado_por.nombre_completo,
        "resuelto_por": m.resuelto_por.nombre_completo if m.resuelto_por else None,
        "fecha_solicitud": m.fecha_solicitud.isoformat(),
        "fecha_resolucion": m.fecha_resolucion.isoformat() if m.fecha_resolucion else None,
        "movimiento_id": m.movimiento_id,
    }


@router.get("/inventario")
def listar_inventario(request, q: str = "", categoria: int | None = None, proveedor: int | None = None, alerta: str = ""):
    require_permiso(request, Modulo.INVENTARIO, Accion.VER)
    qs = Producto.objects.select_related("categoria", "proveedor_principal", "inventario").filter(activo=True)
    if q:
        qs = qs.filter(Q(nombre_producto__icontains=q) | Q(sku_codigo_barras__icontains=q))
    if categoria:
        qs = qs.filter(categoria_id=categoria)
    if proveedor:
        qs = qs.filter(proveedor_principal_id=proveedor)

    data = []
    for p in qs.order_by("nombre_producto"):
        inv = p.inventario if hasattr(p, "inventario") else obtener_o_crear_inventario(p)
        stock = Decimal(inv.stock_actual)
        reservado = cantidad_reservada_producto(p.id)
        disponible = stock - reservado
        if disponible < 0:
            disponible = Decimal("0")
        minimo = Decimal(p.stock_minimo)
        estado = "SIN_STOCK" if disponible <= 0 else ("BAJO_STOCK" if disponible <= minimo else "OK")
        if alerta and estado != alerta:
            continue
        data.append({
            "id_producto": p.id,
            "sku_codigo_barras": p.sku_codigo_barras,
            "nombre_producto": p.nombre_producto,
            "categoria": p.categoria.nombre_categoria,
            "proveedor_principal": p.proveedor_principal.nombre_empresa if p.proveedor_principal else None,
            "tipo_venta": p.tipo_venta,
            "unidad_medida": p.unidad_medida,
            "stock_actual": float(stock),
            "stock_reservado": float(reservado),
            "stock_disponible": float(disponible),
            "stock_minimo": float(minimo),
            "alerta": estado,
            "actualizado_en": inv.actualizado_en.isoformat() if inv.actualizado_en else None,
        })
    return data


@router.post("/inventario/merma")
def registrar_merma(request, payload: MermaIn):
    require_permiso(request, Modulo.MERMAS, Accion.CREAR)
    motivo = payload.motivo
    if motivo not in MOTIVOS_MERMA_VALIDOS:
        raise HttpError(400, "Motivo de merma inválido.")
    producto = Producto.objects.filter(pk=payload.producto_id, activo=True).first()
    if not producto:
        raise HttpError(404, "Producto no encontrado.")

    puede_autorizar = usuario_tiene_permiso(request.user, Modulo.MERMAS, Accion.AUTORIZAR)
    try:
        with transaction.atomic():
            merma = Merma.objects.create(
                producto=producto,
                cantidad=Decimal(str(payload.cantidad)),
                unidad_medida=payload.unidad_medida,
                motivo=motivo,
                observacion=payload.observacion or "",
                estado=Merma.Estado.PENDIENTE,
                solicitado_por=request.user,
            )
            if puede_autorizar:
                mov = aplicar_movimiento(
                    producto_id=producto.id,
                    tipo_movimiento=MovimientoInventario.Tipo.MERMA,
                    direccion=MovimientoInventario.Direccion.SALIDA,
                    cantidad=Decimal(str(payload.cantidad)),
                    unidad_medida=payload.unidad_medida,
                    empleado=request.user,
                    motivo=motivo,
                    observacion=payload.observacion or "",
                )
                merma.estado = Merma.Estado.APROBADA
                merma.resuelto_por = request.user
                merma.fecha_resolucion = timezone.now()
                merma.movimiento = mov
                merma.save(update_fields=["estado", "resuelto_por", "fecha_resolucion", "movimiento"])
    except Exception as e:
        raise HttpError(400, str(e))

    return merma_out(merma)


@router.get("/inventario/mermas")
def listar_mermas(request, estado: str = ""):
    require_permiso(request, Modulo.MERMAS, Accion.VER)
    qs = Merma.objects.select_related("producto", "solicitado_por", "resuelto_por")
    if not usuario_tiene_permiso(request.user, Modulo.MERMAS, Accion.AUTORIZAR):
        qs = qs.filter(solicitado_por=request.user)
    if estado:
        qs = qs.filter(estado=estado)
    return [merma_out(m) for m in qs[:200]]


@router.post("/inventario/mermas/{merma_id}/aprobar")
def aprobar_merma(request, merma_id: int):
    require_permiso(request, Modulo.MERMAS, Accion.AUTORIZAR)
    try:
        with transaction.atomic():
            merma = Merma.objects.select_for_update().select_related("producto", "solicitado_por").get(pk=merma_id)
            if merma.estado != Merma.Estado.PENDIENTE:
                raise ValueError("La merma ya fue resuelta.")
            mov = aplicar_movimiento(
                producto_id=merma.producto_id,
                tipo_movimiento=MovimientoInventario.Tipo.MERMA,
                direccion=MovimientoInventario.Direccion.SALIDA,
                cantidad=merma.cantidad,
                unidad_medida=merma.unidad_medida,
                empleado=request.user,
                motivo=merma.motivo,
                observacion=merma.observacion,
            )
            merma.estado = Merma.Estado.APROBADA
            merma.resuelto_por = request.user
            merma.fecha_resolucion = timezone.now()
            merma.movimiento = mov
            merma.save(update_fields=["estado", "resuelto_por", "fecha_resolucion", "movimiento"])
    except Merma.DoesNotExist:
        raise HttpError(404, "Merma no encontrada.")
    except Exception as e:
        raise HttpError(400, str(e))
    return merma_out(merma)


@router.post("/inventario/mermas/{merma_id}/rechazar")
def rechazar_merma(request, merma_id: int):
    require_permiso(request, Modulo.MERMAS, Accion.AUTORIZAR)
    try:
        merma = Merma.objects.select_related("producto", "solicitado_por").get(pk=merma_id)
        if merma.estado != Merma.Estado.PENDIENTE:
            raise ValueError("La merma ya fue resuelta.")
        merma.estado = Merma.Estado.RECHAZADA
        merma.resuelto_por = request.user
        merma.fecha_resolucion = timezone.now()
        merma.save(update_fields=["estado", "resuelto_por", "fecha_resolucion"])
    except Merma.DoesNotExist:
        raise HttpError(404, "Merma no encontrada.")
    except Exception as e:
        raise HttpError(400, str(e))
    return merma_out(merma)


@router.post("/inventario/ajuste")
def ajustar_inventario(request, payload: AjusteIn):
    require_permiso(request, Modulo.INVENTARIO, Accion.AUTORIZAR)
    producto = Producto.objects.filter(pk=payload.producto_id, activo=True).first()
    if not producto:
        raise HttpError(404, "Producto no encontrado.")
    try:
        with transaction.atomic():
            inv = Inventario.objects.select_for_update().filter(producto=producto).first()
            if inv is None:
                inv = Inventario.objects.create(producto=producto, stock_actual=Decimal("0"))
            stock_actual = Decimal(inv.stock_actual)
            stock_nuevo = Decimal(str(payload.stock_nuevo)).quantize(Decimal("0.001"))
            if stock_nuevo < 0:
                raise ValueError("El stock nuevo no puede ser negativo.")
            diferencia = stock_nuevo - stock_actual
            if diferencia == 0:
                raise ValueError("El stock nuevo es igual al actual.")
            unidad_base = "G" if producto.tipo_venta == Producto.TipoVenta.PESO else "UND"
            direccion = (
                MovimientoInventario.Direccion.ENTRADA
                if diferencia > 0
                else MovimientoInventario.Direccion.SALIDA
            )
            mov = aplicar_movimiento(
                producto_id=producto.id,
                tipo_movimiento=MovimientoInventario.Tipo.AJUSTE,
                direccion=direccion,
                cantidad=abs(diferencia),
                unidad_medida=unidad_base,
                empleado=request.user,
                motivo=MovimientoInventario.Motivo.AJUSTE_MANUAL,
                observacion=payload.observacion or "Ajuste de inventario",
            )
    except Exception as e:
        raise HttpError(400, str(e))
    return {
        "ok": True,
        "producto": producto.nombre_producto,
        "stock_antes": float(mov.stock_antes),
        "stock_despues": float(mov.stock_despues),
        "movimiento_id": mov.id,
    }


@router.get("/inventario/movimientos")
def listar_movimientos(request, producto_id: int | None = None):
    require_permiso(request, Modulo.INVENTARIO, Accion.VER)
    qs = MovimientoInventario.objects.select_related("producto", "empleado")
    if producto_id:
        qs = qs.filter(producto_id=producto_id)
    return [
        {
            "id": m.id,
            "fecha": m.fecha_movimiento.isoformat(),
            "producto": m.producto.nombre_producto,
            "tipo": m.tipo_movimiento,
            "direccion": m.direccion,
            "cantidad": float(m.cantidad),
            "unidad_medida": m.unidad_medida,
            "stock_antes": float(m.stock_antes),
            "stock_despues": float(m.stock_despues),
            "motivo": m.motivo,
            "empleado": m.empleado.nombre_completo,
        }
        for m in qs[:200]
    ]
