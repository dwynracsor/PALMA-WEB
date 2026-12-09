from decimal import Decimal

from django.db import transaction
from django.db.models import F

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
        if stock_antes < cantidad_base:
            raise ValueError(
                f"Stock insuficiente para {producto.nombre_producto}. Disponible: {stock_antes}, requerido: {cantidad_base}."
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
