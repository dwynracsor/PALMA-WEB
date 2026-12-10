from decimal import Decimal

from django.db import transaction
from django.db.models import F, Sum
from django.utils import timezone

from backend.apps.productos.models import Producto

from .models import Inventario, MovimientoInventario


def obtener_o_crear_inventario(producto: Producto) -> Inventario:
    inv, _ = Inventario.objects.get_or_create(producto=producto, defaults={"stock_actual": Decimal("0")})
    return inv


def normalizar_a_base(cantidad: Decimal, unidad_medida: str, tipo_venta: str) -> Decimal:
    """Convierte cantidad a la unidad base de stock: G para PESO, UND para UNIDAD."""
    cantidad = Decimal(str(cantidad))
    if tipo_venta == Producto.TipoVenta.PESO:
        if unidad_medida == "KG":
            return (cantidad * Decimal("1000")).quantize(Decimal("0.001"))
        if unidad_medida == "G":
            return cantidad.quantize(Decimal("0.001"))
        raise ValueError("Unidad inválida para producto por peso.")
    # UNIDAD
    if unidad_medida != "UND":
        raise ValueError("Unidad inválida para producto por unidad.")
    return cantidad.quantize(Decimal("0.001"))


@transaction.atomic
def aplicar_movimiento(
    *,
    producto_id: int,
    tipo_movimiento: str,
    direccion: str,
    cantidad: Decimal,
    unidad_medida: str,
    empleado,
    motivo: str | None = None,
    observacion: str = "",
    factura=None,
    factura_compra=None,
    excluir_pedido_id: int | None = None,
) -> MovimientoInventario:
    producto = Producto.objects.select_for_update().get(pk=producto_id)
    inv = Inventario.objects.select_for_update().filter(producto=producto).first()
    if inv is None:
        inv = Inventario.objects.create(producto=producto, stock_actual=Decimal("0"))

    cantidad_base = normalizar_a_base(cantidad, unidad_medida, producto.tipo_venta)
    if cantidad_base <= 0:
        raise ValueError("La cantidad debe ser mayor que cero.")

    stock_antes = inv.stock_actual
    if direccion == MovimientoInventario.Direccion.ENTRADA:
        stock_despues = stock_antes + cantidad_base
    else:
        reservado = cantidad_reservada_producto(producto.id, excluir_pedido_id=excluir_pedido_id)
        disponible = (stock_antes - reservado).quantize(Decimal("0.001"))
        if disponible < cantidad_base:
            raise ValueError(
                f"Stock insuficiente para {producto.nombre_producto}. Disponible: {disponible}, requerido: {cantidad_base}."
            )
        stock_despues = stock_antes - cantidad_base

    inv.stock_actual = stock_despues
    inv.save(update_fields=["stock_actual", "actualizado_en"])

    return MovimientoInventario.objects.create(
        producto=producto,
        tipo_movimiento=tipo_movimiento,
        direccion=direccion,
        cantidad=cantidad_base,
        unidad_medida="G" if producto.tipo_venta == Producto.TipoVenta.PESO else "UND",
        stock_antes=stock_antes,
        stock_despues=stock_despues,
        motivo=motivo,
        observacion=observacion or "",
        empleado=empleado,
        factura=factura,
        factura_compra=factura_compra,
    )


def calcular_subtotal(producto: Producto, cantidad: Decimal, unidad_medida: str, precio_unitario=None) -> Decimal:
    cantidad = Decimal(str(cantidad))
    if cantidad <= 0:
        raise ValueError("La cantidad debe ser mayor que cero.")
    precio = Decimal(str(precio_unitario)) if precio_unitario is not None else producto.precio_venta
    if producto.tipo_venta == Producto.TipoVenta.PESO:
        if unidad_medida == "KG":
            gramos = cantidad * Decimal("1000")
        elif unidad_medida == "G":
            gramos = cantidad
        else:
            raise ValueError("Unidad inválida para producto por peso.")
        subtotal = precio * (gramos / Decimal("1000"))
    else:
        if unidad_medida != "UND":
            raise ValueError("Unidad inválida para producto por unidad.")
        subtotal = precio * cantidad
    return subtotal.quantize(Decimal("0.01"))


def cantidad_reservada_producto(producto_id: int, *, excluir_pedido_id: int | None = None) -> Decimal:
    """Cantidad comprometida por reservas activas (unidad base: g/und)."""
    # Import local para evitar dependencia circular en carga de apps.
    from backend.apps.pedidos.models import ReservaInventario

    ahora = timezone.now()
    qs = ReservaInventario.objects.filter(
        producto_id=producto_id,
        estado=ReservaInventario.Estado.ACTIVA,
        vence_en__gt=ahora,
    )
    if excluir_pedido_id is not None:
        qs = qs.exclude(pedido_id=excluir_pedido_id)
    total = qs.aggregate(total=Sum("cantidad_base"))["total"]
    return Decimal(total or 0).quantize(Decimal("0.001"))


def stock_disponible_producto(producto: Producto, *, excluir_pedido_id: int | None = None) -> Decimal:
    """Stock real menos reservas activas vigentes."""
    inv = obtener_o_crear_inventario(producto)
    reservado = cantidad_reservada_producto(producto.id, excluir_pedido_id=excluir_pedido_id)
    disponible = (Decimal(inv.stock_actual) - reservado).quantize(Decimal("0.001"))
    return disponible if disponible > 0 else Decimal("0.000")
