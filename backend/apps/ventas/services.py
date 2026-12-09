from datetime import timedelta
from decimal import Decimal

from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from backend.apps.inventario.models import MovimientoInventario
from backend.apps.inventario.services import aplicar_movimiento, calcular_subtotal, normalizar_a_base
from backend.apps.productos.models import Producto
from backend.apps.productos.services import calcular_precio_vigente
from backend.apps.usuarios.models import Accion, Modulo
from backend.apps.usuarios.services import usuario_tiene_permiso
from backend.apps.ventas.models import (
    CajaSesion,
    Cliente,
    DetalleDevolucion,
    DetalleFactura,
    Devolucion,
    Factura,
    MovimientoCaja,
    Pago,
)

ANULACION_VENTANA_MINUTOS = 5
METODOS_PAGO = {Pago.Metodo.EFECTIVO, Pago.Metodo.TARJETA, Pago.Metodo.TRANSFERENCIA}


def _d(value) -> Decimal:
    return Decimal(str(value or 0)).quantize(Decimal("0.01"))


def obtener_caja_abierta(empleado):
    return CajaSesion.objects.filter(empleado=empleado, estado=CajaSesion.Estado.ABIERTA).order_by("-fecha_apertura").first()


def generar_numero_factura() -> str:
    year = timezone.localdate().year
    prefix = f"POS-{year}-"
    last = Factura.objects.filter(numero_factura__startswith=prefix).order_by("-id").first()
    seq = 1
    if last:
        try:
            seq = int(last.numero_factura.split("-")[-1]) + 1
        except ValueError:
            seq = last.id + 1
    return f"{prefix}{seq:06d}"


def _normalizar_pagos(payload: dict, total: Decimal):
    """Devuelve (metodo_pago, pagos) validando que la suma coincida con el total."""
    pagos_in = payload.get("pagos") or []
    if pagos_in:
        pagos = []
        for p in pagos_in:
            metodo = str(p.get("metodo") or "").upper()
            if metodo not in METODOS_PAGO:
                raise ValueError("Método de pago inválido.")
            monto = _d(p.get("monto"))
            if monto <= 0:
                raise ValueError("El monto de cada pago debe ser mayor que cero.")
            pagos.append({"metodo": metodo, "monto": monto, "referencia": p.get("referencia") or ""})
    else:
        metodo = str(payload.get("metodo_pago") or Pago.Metodo.EFECTIVO).upper()
        if metodo not in METODOS_PAGO:
            raise ValueError("Método de pago no habilitado.")
        pagos = [{"metodo": metodo, "monto": total, "referencia": payload.get("referencia") or ""}]

    suma = sum((p["monto"] for p in pagos), Decimal("0")).quantize(Decimal("0.01"))
    if suma != total:
        raise ValueError(f"Los pagos suman {suma}, pero el total de la venta es {total}.")

    metodo_pago = pagos[0]["metodo"] if len(pagos) == 1 else Factura.MetodoPago.COMBINADO
    return metodo_pago, pagos


@transaction.atomic
def crear_venta(*, empleado, payload: dict) -> Factura:
    key = (payload.get("idempotency_key") or "").strip() or None
    if key:
        existente = (
            Factura.objects.select_related("empleado", "cliente")
            .prefetch_related("detalles__producto", "pagos")
            .filter(idempotency_key=key, empleado=empleado)
            .first()
        )
        if existente is not None:
            return existente

    caja = obtener_caja_abierta(empleado)
    if not caja:
        raise ValueError("No hay una caja abierta para este cajero.")

    items = payload.get("items") or []
    if not items:
        raise ValueError("La venta debe tener al menos un producto.")

    cliente_id = payload.get("id_cliente")
    cliente = Cliente.objects.filter(pk=cliente_id).first() if cliente_id else Cliente.objects.order_by("id").first()
    if not cliente:
        cliente = Cliente.objects.create(nombre_cliente="Consumidor final")

    descuento = _d(payload.get("descuento", 0))
    if descuento < 0:
        raise ValueError("El descuento no puede ser negativo.")

    factura = Factura.objects.create(
        numero_factura=generar_numero_factura(),
        sesion_caja=caja,
        empleado=empleado,
        cliente=cliente,
        subtotal=Decimal("0"),
        descuento=descuento,
        total=Decimal("0"),
        metodo_pago=Factura.MetodoPago.EFECTIVO,
        monto_recibido=Decimal("0"),
        cambio=Decimal("0"),
        estado=Factura.Estado.PAGADA,
        idempotency_key=key,
    )

    subtotal = Decimal("0")
    for item in items:
        producto = Producto.objects.select_for_update().get(pk=item["id_producto"], activo=True)
        cantidad = Decimal(str(item["cantidad"]))
        unidad = item.get("unidad_medida") or producto.unidad_medida
        # Normaliza unidad para PESO: permitimos G o KG desde POS
        if producto.tipo_venta == Producto.TipoVenta.PESO and unidad not in ("G", "KG"):
            unidad = "G"
        if producto.tipo_venta == Producto.TipoVenta.UNIDAD:
            unidad = "UND"

        precio = calcular_precio_vigente(producto)
        subtotal_linea = calcular_subtotal(producto, cantidad, unidad, precio_unitario=precio.precio_final)
        subtotal_base_linea = calcular_subtotal(producto, cantidad, unidad, precio_unitario=precio.precio_base)
        subtotal += subtotal_linea

        DetalleFactura.objects.create(
            factura=factura,
            producto=producto,
            cantidad=cantidad,
            unidad_medida=unidad,
            precio_unitario=precio.precio_final,
            precio_base=precio.precio_base,
            promocion=precio.promocion,
            descuento_promocion=(subtotal_base_linea - subtotal_linea).quantize(Decimal("0.01")),
            subtotal_linea=subtotal_linea,
        )

        aplicar_movimiento(
            producto_id=producto.id,
            tipo_movimiento=MovimientoInventario.Tipo.VENTA,
            direccion=MovimientoInventario.Direccion.SALIDA,
            cantidad=cantidad,
            unidad_medida=unidad,
            empleado=empleado,
            motivo=MovimientoInventario.Motivo.VENTA,
            observacion=f"Venta {factura.numero_factura}",
            factura=factura,
        )

    total = (subtotal - descuento).quantize(Decimal("0.01"))
    if total < 0:
        raise ValueError("El total no puede ser negativo.")

    metodo_pago, pagos = _normalizar_pagos(payload, total)

    efectivo_aplicado = sum((p["monto"] for p in pagos if p["metodo"] == Pago.Metodo.EFECTIVO), Decimal("0"))
    if efectivo_aplicado > 0:
        monto_recibido = _d(payload.get("monto_recibido") or efectivo_aplicado)
        if monto_recibido < efectivo_aplicado:
            raise ValueError("Efectivo insuficiente.")
        cambio = (monto_recibido - efectivo_aplicado).quantize(Decimal("0.01"))
    else:
        monto_recibido = total
        cambio = Decimal("0")

    factura.subtotal = subtotal.quantize(Decimal("0.01"))
    factura.total = total
    factura.metodo_pago = metodo_pago
    factura.monto_recibido = monto_recibido
    factura.cambio = cambio
    factura.save(update_fields=["subtotal", "total", "metodo_pago", "monto_recibido", "cambio"])

    for pago in pagos:
        Pago.objects.create(
            factura=factura,
            metodo=pago["metodo"],
            monto=pago["monto"],
            referencia=pago["referencia"],
        )

    return factura


@transaction.atomic
def anular_venta(*, factura_id: int, empleado, motivo: str) -> Factura:
    factura = (
        Factura.objects.select_for_update()
        .select_related("sesion_caja", "empleado")
        .prefetch_related("detalles__producto")
        .get(pk=factura_id)
    )
    if factura.estado == Factura.Estado.ANULADA:
        raise ValueError("La venta ya está anulada.")
    if factura.devoluciones.exists():
        raise ValueError("No se puede anular una venta que ya tiene devoluciones registradas.")

    es_admin = getattr(empleado, "es_admin", False)
    limite = factura.fecha_factura + timedelta(minutes=ANULACION_VENTANA_MINUTOS)
    if not es_admin and timezone.now() > limite:
        if not usuario_tiene_permiso(empleado, Modulo.VENTAS, Accion.AUTORIZAR):
            raise PermissionError(
                f"Fuera del plazo de {ANULACION_VENTANA_MINUTOS} minutos. Requiere autorización de administrador."
            )

    motivo = (motivo or "").strip()
    if not motivo:
        raise ValueError("Debes indicar el motivo de la anulación.")

    for detalle in factura.detalles.select_related("producto"):
        aplicar_movimiento(
            producto_id=detalle.producto_id,
            tipo_movimiento=MovimientoInventario.Tipo.ANULACION,
            direccion=MovimientoInventario.Direccion.ENTRADA,
            cantidad=detalle.cantidad,
            unidad_medida=detalle.unidad_medida,
            empleado=empleado,
            motivo=MovimientoInventario.Motivo.ANULACION,
            observacion=f"Anulación venta {factura.numero_factura}: {motivo}",
            factura=factura,
        )

    factura.estado = Factura.Estado.ANULADA
    factura.motivo_anulacion = motivo
    factura.fecha_anulacion = timezone.now()
    factura.anulada_por = empleado
    factura.save(update_fields=["estado", "motivo_anulacion", "fecha_anulacion", "anulada_por"])
    return factura


def _cantidad_base(producto: Producto, cantidad: Decimal, unidad_medida: str) -> Decimal:
    return normalizar_a_base(Decimal(str(cantidad)), unidad_medida, producto.tipo_venta)


def _subtotal_con_precio(producto: Producto, precio_unitario: Decimal, cantidad: Decimal, unidad_medida: str) -> Decimal:
    cantidad = Decimal(str(cantidad))
    if producto.tipo_venta == Producto.TipoVenta.PESO:
        gramos = cantidad * Decimal("1000") if unidad_medida == "KG" else cantidad
        return (precio_unitario * (gramos / Decimal("1000"))).quantize(Decimal("0.01"))
    return (precio_unitario * cantidad).quantize(Decimal("0.01"))


@transaction.atomic
def crear_devolucion(*, factura_id: int, empleado, motivo: str, items: list, autorizado_por=None) -> Devolucion:
    factura = (
        Factura.objects.select_for_update()
        .select_related("sesion_caja", "empleado")
        .prefetch_related("detalles__producto")
        .get(pk=factura_id)
    )
    if factura.estado != Factura.Estado.PAGADA:
        raise ValueError("Solo se pueden devolver productos de ventas pagadas.")
    if not items:
        raise ValueError("La devolución debe incluir al menos un producto.")

    motivo = (motivo or "").strip()
    if not motivo:
        raise ValueError("Debes indicar el motivo de la devolución.")

    # Cantidades vendidas y ya devueltas, normalizadas a la unidad base de stock.
    vendidos: dict[int, Decimal] = {}
    precios: dict[int, Decimal] = {}
    productos: dict[int, Producto] = {}
    for detalle in factura.detalles.select_related("producto"):
        producto = detalle.producto
        productos[producto.id] = producto
        base = _cantidad_base(producto, detalle.cantidad, detalle.unidad_medida)
        vendidos[producto.id] = vendidos.get(producto.id, Decimal("0")) + base
        precios.setdefault(producto.id, detalle.precio_unitario)

    devueltos: dict[int, Decimal] = {}
    for det in DetalleDevolucion.objects.filter(devolucion__factura=factura).select_related("producto"):
        base = _cantidad_base(det.producto, det.cantidad, det.unidad_medida)
        devueltos[det.producto_id] = devueltos.get(det.producto_id, Decimal("0")) + base

    devolucion = Devolucion.objects.create(
        factura=factura,
        empleado=empleado,
        autorizado_por=autorizado_por,
        motivo=motivo,
        total=Decimal("0"),
    )

    total = Decimal("0")
    for item in items:
        producto = productos.get(int(item["id_producto"]))
        if not producto:
            raise ValueError("El producto no pertenece a la factura.")
        cantidad = Decimal(str(item["cantidad"]))
        unidad = item.get("unidad_medida") or ("G" if producto.tipo_venta == Producto.TipoVenta.PESO else "UND")
        if producto.tipo_venta == Producto.TipoVenta.PESO and unidad not in ("G", "KG"):
            unidad = "G"
        if producto.tipo_venta == Producto.TipoVenta.UNIDAD:
            unidad = "UND"

        base = _cantidad_base(producto, cantidad, unidad)
        disponible = vendidos.get(producto.id, Decimal("0")) - devueltos.get(producto.id, Decimal("0"))
        if base <= 0:
            raise ValueError("La cantidad a devolver debe ser mayor que cero.")
        if base > disponible:
            raise ValueError(
                f"La cantidad a devolver de {producto.nombre_producto} supera lo disponible ({disponible})."
            )
        devueltos[producto.id] = devueltos.get(producto.id, Decimal("0")) + base

        precio_unitario = precios[producto.id]
        subtotal_linea = _subtotal_con_precio(producto, precio_unitario, cantidad, unidad)
        vendible = bool(item.get("vendible", True))

        DetalleDevolucion.objects.create(
            devolucion=devolucion,
            producto=producto,
            cantidad=cantidad,
            unidad_medida=unidad,
            precio_unitario=precio_unitario,
            subtotal_linea=subtotal_linea,
            vendible=vendible,
        )

        if vendible:
            aplicar_movimiento(
                producto_id=producto.id,
                tipo_movimiento=MovimientoInventario.Tipo.ANULACION,
                direccion=MovimientoInventario.Direccion.ENTRADA,
                cantidad=cantidad,
                unidad_medida=unidad,
                empleado=empleado,
                motivo=MovimientoInventario.Motivo.ANULACION,
                observacion=f"Devolución venta {factura.numero_factura}: {motivo}",
                factura=factura,
            )

        total += subtotal_linea

    devolucion.total = total.quantize(Decimal("0.01"))
    devolucion.save(update_fields=["total"])
    return devolucion


@transaction.atomic
def registrar_movimiento_caja(*, sesion: CajaSesion, empleado, tipo: str, monto, motivo: str = "", autorizado_por=None) -> MovimientoCaja:
    if sesion.estado != CajaSesion.Estado.ABIERTA:
        raise ValueError("La caja no está abierta.")
    if tipo not in MovimientoCaja.Tipo.values:
        raise ValueError("Tipo de movimiento inválido.")
    monto = _d(monto)
    if monto <= 0:
        raise ValueError("El monto debe ser mayor que cero.")
    if tipo == MovimientoCaja.Tipo.RETIRO and autorizado_por is None:
        if not usuario_tiene_permiso(empleado, Modulo.CAJA, Accion.AUTORIZAR):
            raise PermissionError("Se requiere permiso de autorización para retiros de caja.")

    return MovimientoCaja.objects.create(
        sesion_caja=sesion,
        tipo=tipo,
        monto=monto,
        motivo=(motivo or "").strip(),
        empleado=empleado,
        autorizado_por=autorizado_por,
    )


def resumen_caja(sesion: CajaSesion) -> dict:
    pagos = Pago.objects.filter(factura__sesion_caja=sesion, factura__estado=Factura.Estado.PAGADA)
    ventas_efectivo = pagos.filter(metodo=Pago.Metodo.EFECTIVO).aggregate(total=Sum("monto"))["total"] or Decimal("0")
    ventas_tarjeta = pagos.filter(metodo=Pago.Metodo.TARJETA).aggregate(total=Sum("monto"))["total"] or Decimal("0")
    ventas_transferencia = pagos.filter(metodo=Pago.Metodo.TRANSFERENCIA).aggregate(total=Sum("monto"))["total"] or Decimal("0")

    movimientos = MovimientoCaja.objects.filter(sesion_caja=sesion)
    ingresos = movimientos.filter(tipo=MovimientoCaja.Tipo.INGRESO).aggregate(total=Sum("monto"))["total"] or Decimal("0")
    retiros = movimientos.filter(tipo=MovimientoCaja.Tipo.RETIRO).aggregate(total=Sum("monto"))["total"] or Decimal("0")

    esperado = (sesion.monto_inicial + ventas_efectivo + ingresos - retiros).quantize(Decimal("0.01"))
    return {
        "monto_inicial": _d(sesion.monto_inicial),
        "ventas_efectivo": _d(ventas_efectivo),
        "ventas_tarjeta": _d(ventas_tarjeta),
        "ventas_transferencia": _d(ventas_transferencia),
        "ingresos": _d(ingresos),
        "retiros": _d(retiros),
        "monto_final_esperado": esperado,
    }
