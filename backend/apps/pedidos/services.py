from datetime import timedelta
from decimal import Decimal

from django.db import transaction
from django.db.models import Sum
from django.utils import timezone

from backend.apps.inventario.models import MovimientoInventario
from backend.apps.inventario.services import (
    aplicar_movimiento,
    calcular_subtotal,
    cantidad_reservada_producto as _cantidad_reservada_producto,
    normalizar_a_base,
    obtener_o_crear_inventario,
)
from backend.apps.productos.models import Producto
from backend.apps.productos.services import calcular_precio_vigente

from .models import DetallePedido, PagoPedido, Pedido, ReservaInventario

RESERVA_MINUTOS = 60

TRANSICIONES_PERMITIDAS = {
    Pedido.Estado.CREADO: {Pedido.Estado.PAGO_PENDIENTE, Pedido.Estado.PAGADO, Pedido.Estado.CANCELADO, Pedido.Estado.VENCIDO},
    Pedido.Estado.PAGO_PENDIENTE: {Pedido.Estado.PAGADO, Pedido.Estado.CANCELADO, Pedido.Estado.VENCIDO},
    Pedido.Estado.PAGADO: {Pedido.Estado.EN_PREPARACION, Pedido.Estado.CANCELADO},
    Pedido.Estado.EN_PREPARACION: {Pedido.Estado.LISTO, Pedido.Estado.CANCELADO},
    Pedido.Estado.LISTO: {Pedido.Estado.ENTREGADO, Pedido.Estado.CANCELADO},
    Pedido.Estado.ENTREGADO: set(),
    Pedido.Estado.CANCELADO: set(),
    Pedido.Estado.VENCIDO: set(),
}


def _d(value) -> Decimal:
    return Decimal(str(value or 0)).quantize(Decimal("0.01"))


def generar_numero_pedido() -> str:
    year = timezone.localdate().year
    prefix = f"PED-{year}-"
    last = Pedido.objects.filter(numero_pedido__startswith=prefix).order_by("-id").first()
    seq = 1
    if last:
        try:
            seq = int(last.numero_pedido.split("-")[-1]) + 1
        except ValueError:
            seq = last.id + 1
    return f"{prefix}{seq:06d}"


def cantidad_reservada_producto(producto_id: int, *, excluir_pedido_id: int | None = None, ahora=None) -> Decimal:
    # Fuente única (inventario.services) para evitar divergencias.
    return _cantidad_reservada_producto(producto_id, excluir_pedido_id=excluir_pedido_id)


@transaction.atomic
def expirar_reservas(*, ahora=None) -> int:
    """Marca reservas vencidas y vence pedidos elegibles. Retorna reservas afectadas."""
    ahora = ahora or timezone.now()
    vencidas = list(
        ReservaInventario.objects.select_for_update()
        .select_related("pedido")
        .filter(
            estado=ReservaInventario.Estado.ACTIVA,
            vence_en__lte=ahora,
            pedido__estado__in=[Pedido.Estado.CREADO, Pedido.Estado.PAGO_PENDIENTE],
        )
    )
    if not vencidas:
        return 0

    pedidos_ids = set()
    for r in vencidas:
        r.estado = ReservaInventario.Estado.VENCIDA
        r.liberada_en = ahora
        pedidos_ids.add(r.pedido_id)
    ReservaInventario.objects.bulk_update(vencidas, ["estado", "liberada_en"])

    for pedido in Pedido.objects.filter(id__in=pedidos_ids):
        if pedido.puede_cancelarse_por_vencimiento():
            pedido.estado = Pedido.Estado.VENCIDO
            pedido.motivo_cancelacion = pedido.motivo_cancelacion or "Reserva vencida automáticamente."
            pedido.save(update_fields=["estado", "motivo_cancelacion", "fecha_actualizacion"])
    return len(vencidas)


def _liberar_reservas_pedido(pedido: Pedido, *, estado: str, ahora=None):
    ahora = ahora or timezone.now()
    qs = ReservaInventario.objects.select_for_update().filter(
        pedido=pedido, estado=ReservaInventario.Estado.ACTIVA
    )
    for r in qs:
        r.estado = estado
        r.liberada_en = ahora
        r.save(update_fields=["estado", "liberada_en"])


def _consumir_reservas_y_descontar_stock(*, pedido: Pedido, empleado, ahora=None):
    ahora = ahora or timezone.now()
    reservas = list(
        ReservaInventario.objects.select_for_update()
        .select_related("detalle__producto", "producto")
        .filter(pedido=pedido, estado=ReservaInventario.Estado.ACTIVA)
    )
    if not reservas:
        # Idempotencia defensiva: si ya se consumieron, no repetir salida.
        return

    # Consumimos primero para que la disponibilidad no cuente esta reserva.
    for r in reservas:
        r.estado = ReservaInventario.Estado.CONSUMIDA
        r.liberada_en = ahora
        r.save(update_fields=["estado", "liberada_en"])

    for r in reservas:
        detalle = r.detalle
        aplicar_movimiento(
            producto_id=detalle.producto_id,
            tipo_movimiento=MovimientoInventario.Tipo.PEDIDO,
            direccion=MovimientoInventario.Direccion.SALIDA,
            cantidad=detalle.cantidad,
            unidad_medida=detalle.unidad_medida,
            empleado=empleado,
            motivo=MovimientoInventario.Motivo.VENTA,
            observacion=f"Entrega pedido {pedido.numero_pedido}",
            excluir_pedido_id=pedido.id,
        )


def _validar_cliente(payload: dict):
    nombre = (payload.get("cliente_nombre") or "").strip()
    telefono = (payload.get("cliente_telefono") or "").strip()
    tipo_entrega = (payload.get("tipo_entrega") or Pedido.TipoEntrega.RETIRO).upper()
    direccion = (payload.get("cliente_direccion") or "").strip()

    if len(nombre) < 3:
        raise ValueError("El nombre del cliente es obligatorio.")
    if len(telefono) < 7:
        raise ValueError("El teléfono del cliente es obligatorio.")
    if tipo_entrega not in Pedido.TipoEntrega.values:
        raise ValueError("Tipo de entrega inválido.")
    if tipo_entrega == Pedido.TipoEntrega.DOMICILIO and len(direccion) < 5:
        raise ValueError("La dirección es obligatoria para domicilio.")
    return nombre, telefono, tipo_entrega, direccion


@transaction.atomic
def crear_pedido_publico(*, payload: dict) -> Pedido:
    nombre, telefono, tipo_entrega, direccion = _validar_cliente(payload)
    items = payload.get("items") or []
    if not items:
        raise ValueError("El pedido debe tener al menos un producto.")

    ahora = timezone.now()
    # Expiración perezosa para no reservar sobre pedidos ya vencidos.
    ReservaInventario.objects.filter(
        estado=ReservaInventario.Estado.ACTIVA, vence_en__lte=ahora
    ).select_for_update()

    pedido = Pedido.objects.create(
        numero_pedido=generar_numero_pedido(),
        cliente_nombre=nombre,
        cliente_telefono=telefono,
        cliente_email=(payload.get("cliente_email") or "").strip(),
        cliente_direccion=direccion,
        cliente_notas=(payload.get("cliente_notas") or "").strip(),
        canal=Pedido.Canal.WEB,
        tipo_entrega=tipo_entrega,
        estado=Pedido.Estado.CREADO,
        reserva_expira_en=ahora + timedelta(minutes=RESERVA_MINUTOS),
    )

    subtotal = Decimal("0")
    for item in items:
        producto = Producto.objects.select_for_update().get(pk=int(item["id_producto"]), activo=True)
        inv = obtener_o_crear_inventario(producto)
        # Bloquea la fila de inventario para serializar validación de disponibilidad por producto.
        inv = type(inv).objects.select_for_update().get(pk=inv.pk)

        cantidad = Decimal(str(item["cantidad"]))
        unidad = (item.get("unidad_medida") or producto.unidad_medida or "").upper()
        if producto.tipo_venta == Producto.TipoVenta.PESO and unidad not in ("G", "KG"):
            unidad = "G"
        if producto.tipo_venta == Producto.TipoVenta.UNIDAD:
            unidad = "UND"

        cantidad_base = normalizar_a_base(cantidad, unidad, producto.tipo_venta)
        reservado = cantidad_reservada_producto(producto.id, ahora=ahora)
        disponible = (Decimal(inv.stock_actual) - reservado).quantize(Decimal("0.001"))
        if cantidad_base > disponible:
            raise ValueError(
                f"Stock insuficiente para {producto.nombre_producto}. Disponible: {disponible}."
            )

        precio = calcular_precio_vigente(producto, ahora=ahora)
        subtotal_linea = calcular_subtotal(producto, cantidad, unidad, precio_unitario=precio.precio_final)
        subtotal_base_linea = calcular_subtotal(producto, cantidad, unidad, precio_unitario=precio.precio_base)
        subtotal += subtotal_linea

        detalle = DetallePedido.objects.create(
            pedido=pedido,
            producto=producto,
            cantidad=cantidad,
            unidad_medida=unidad,
            precio_unitario=precio.precio_final,
            precio_base=precio.precio_base,
            promocion=precio.promocion,
            descuento_promocion=(subtotal_base_linea - subtotal_linea).quantize(Decimal("0.01")),
            subtotal_linea=subtotal_linea,
        )
        ReservaInventario.objects.create(
            pedido=pedido,
            detalle=detalle,
            producto=producto,
            cantidad_base=cantidad_base,
            unidad_base="G" if producto.tipo_venta == Producto.TipoVenta.PESO else "UND",
            estado=ReservaInventario.Estado.ACTIVA,
            vence_en=pedido.reserva_expira_en,
        )

    pedido.subtotal = subtotal.quantize(Decimal("0.01"))
    pedido.total = subtotal.quantize(Decimal("0.01"))
    pedido.save(update_fields=["subtotal", "total", "fecha_actualizacion"])
    return pedido


@transaction.atomic
def cambiar_estado_pedido(*, pedido_id: int, nuevo_estado: str, usuario, motivo: str = "", observacion: str = "") -> Pedido:
    pedido = Pedido.objects.select_for_update().get(pk=pedido_id)
    nuevo_estado = (nuevo_estado or "").upper()
    if nuevo_estado not in Pedido.Estado.values:
        raise ValueError("Estado de pedido inválido.")
    if nuevo_estado == pedido.estado:
        return pedido

    permitidos = TRANSICIONES_PERMITIDAS.get(pedido.estado, set())
    if nuevo_estado not in permitidos:
        raise ValueError(f"No se puede cambiar el pedido de {pedido.estado} a {nuevo_estado}.")

    ahora = timezone.now()

    if nuevo_estado == Pedido.Estado.CANCELADO:
        _liberar_reservas_pedido(pedido, estado=ReservaInventario.Estado.LIBERADA, ahora=ahora)
        pedido.motivo_cancelacion = (motivo or observacion or "").strip()

    elif nuevo_estado == Pedido.Estado.VENCIDO:
        if not pedido.puede_cancelarse_por_vencimiento():
            raise ValueError("Un pedido pagado o en preparación no puede vencer automáticamente.")
        _liberar_reservas_pedido(pedido, estado=ReservaInventario.Estado.VENCIDA, ahora=ahora)
        pedido.motivo_cancelacion = (motivo or "Reserva vencida.").strip()

    elif nuevo_estado == Pedido.Estado.ENTREGADO:
        _consumir_reservas_y_descontar_stock(pedido=pedido, empleado=usuario, ahora=ahora)
        pedido.fecha_entrega = ahora
        pedido.entregado_por = usuario

    if observacion:
        pedido.observacion_interna = observacion.strip()
    pedido.estado = nuevo_estado
    pedido.save()
    return pedido


def serialize_pedido(pedido: Pedido) -> dict:
    detalles = []
    for d in pedido.detalles.select_related("producto", "promocion").all():
        reserva = getattr(d, "reserva", None)
        detalles.append(
            {
                "id_producto": d.producto_id,
                "nombre_producto": d.producto.nombre_producto,
                "cantidad": float(d.cantidad),
                "unidad_medida": d.unidad_medida,
                "precio_unitario": float(d.precio_unitario),
                "precio_base": float(d.precio_base) if d.precio_base is not None else float(d.precio_unitario),
                "promocion": d.promocion.descripcion if d.promocion else None,
                "descuento_promocion": float(d.descuento_promocion),
                "subtotal_linea": float(d.subtotal_linea),
                "reserva_estado": reserva.estado if reserva else None,
            }
        )
    pagos = [
        {
            "id": p.id,
            "estado": p.estado,
            "es_prueba": p.es_prueba,
            "referencia": p.referencia,
            "monto": float(p.monto),
            "fecha_creacion": p.fecha_creacion.isoformat(),
        }
        for p in pedido.pagos.all()
    ]
    ultimo_pago = pagos[0] if pagos else None
    return {
        "id": pedido.id,
        "numero_pedido": pedido.numero_pedido,
        "cliente_nombre": pedido.cliente_nombre,
        "cliente_telefono": pedido.cliente_telefono,
        "cliente_email": pedido.cliente_email,
        "cliente_direccion": pedido.cliente_direccion,
        "cliente_notas": pedido.cliente_notas,
        "canal": pedido.canal,
        "tipo_entrega": pedido.tipo_entrega,
        "estado": pedido.estado,
        "subtotal": float(pedido.subtotal),
        "descuento": float(pedido.descuento),
        "total": float(pedido.total),
        "fecha_creacion": pedido.fecha_creacion.isoformat(),
        "reserva_expira_en": pedido.reserva_expira_en.isoformat() if pedido.reserva_expira_en else None,
        "fecha_entrega": pedido.fecha_entrega.isoformat() if pedido.fecha_entrega else None,
        "entregado_por": pedido.entregado_por.nombre_completo if pedido.entregado_por else None,
        "motivo_cancelacion": pedido.motivo_cancelacion,
        "observacion_interna": pedido.observacion_interna,
        "items": detalles,
        "pagos": pagos,
        "ultimo_pago": ultimo_pago,
    }


def simular_pago_pedido(*, pedido_id: int, resultado: str, referencia: str = "") -> Pedido:
    """Simula un pago de prueba. No captura datos de tarjeta ni contacta bancos."""
    resultado = (resultado or "").upper()
    if resultado not in PagoPedido.Estado.values:
        raise ValueError("Resultado de pago inválido.")

    # Expirar fuera de la transacción de pago para que la expiración persista aunque se rechace el pago.
    ahora = timezone.now()
    pedido_prev = Pedido.objects.filter(pk=pedido_id).first()
    if not pedido_prev:
        raise Pedido.DoesNotExist()
    reserva_vencida = (pedido_prev.reserva_expira_en and pedido_prev.reserva_expira_en <= ahora) or ReservaInventario.objects.filter(
        pedido_id=pedido_id, estado=ReservaInventario.Estado.ACTIVA, vence_en__lte=ahora
    ).exists()
    if reserva_vencida:
        expirar_reservas(ahora=ahora)
        pedido_prev.refresh_from_db()
        if pedido_prev.estado in {Pedido.Estado.VENCIDO, Pedido.Estado.CANCELADO}:
            raise ValueError("La reserva del pedido venció; no se puede procesar el pago.")
        # Si sigue elegible pero expirado, marcar vencido de forma persistente.
        with transaction.atomic():
            pedido_locked = Pedido.objects.select_for_update().get(pk=pedido_id)
            if pedido_locked.estado in {Pedido.Estado.CREADO, Pedido.Estado.PAGO_PENDIENTE}:
                _liberar_reservas_pedido(pedido_locked, estado=ReservaInventario.Estado.VENCIDA, ahora=ahora)
                pedido_locked.estado = Pedido.Estado.VENCIDO
                pedido_locked.motivo_cancelacion = pedido_locked.motivo_cancelacion or "Reserva vencida automáticamente."
                pedido_locked.save(update_fields=["estado", "motivo_cancelacion", "fecha_actualizacion"])
        raise ValueError("La reserva del pedido venció; no se puede procesar el pago.")

    with transaction.atomic():
        pedido = Pedido.objects.select_for_update().get(pk=pedido_id)

        if pedido.estado not in {Pedido.Estado.CREADO, Pedido.Estado.PAGO_PENDIENTE}:
            raise ValueError(f"No se puede simular pago para un pedido en estado {pedido.estado}.")

        # Revalidar dentro de la transacción.
        ahora = timezone.now()
        if pedido.reserva_expira_en and pedido.reserva_expira_en <= ahora:
            if pedido.estado in {Pedido.Estado.CREADO, Pedido.Estado.PAGO_PENDIENTE}:
                _liberar_reservas_pedido(pedido, estado=ReservaInventario.Estado.VENCIDA, ahora=ahora)
                pedido.estado = Pedido.Estado.VENCIDO
                pedido.motivo_cancelacion = pedido.motivo_cancelacion or "Reserva vencida automáticamente."
                pedido.save(update_fields=["estado", "motivo_cancelacion", "fecha_actualizacion"])
            raise ValueError("La reserva del pedido venció; no se puede procesar el pago.")

        pago = PagoPedido.objects.create(
            pedido=pedido,
            estado=resultado,
            es_prueba=True,
            referencia=(referencia or f"SIM-{timezone.now().strftime('%Y%m%d%H%M%S')}-{pedido.id}").strip(),
            monto=pedido.total,
        )

        if resultado == PagoPedido.Estado.APROBADO:
            pedido.estado = Pedido.Estado.PAGADO
            pedido.observacion_interna = f"Pago simulado aprobado ({pago.referencia})."
        elif resultado == PagoPedido.Estado.RECHAZADO:
            # BR-10: rechazado no habilita entrega y libera reserva.
            _liberar_reservas_pedido(pedido, estado=ReservaInventario.Estado.LIBERADA, ahora=ahora)
            pedido.estado = Pedido.Estado.CANCELADO
            pedido.motivo_cancelacion = "Pago simulado rechazado."
            pedido.observacion_interna = f"Pago simulado rechazado ({pago.referencia})."
        else:
            pedido.estado = Pedido.Estado.PAGO_PENDIENTE
            pedido.observacion_interna = f"Pago simulado pendiente ({pago.referencia})."

        pedido.save()
        return pedido
