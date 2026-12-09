from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from backend.apps.inventario.models import MovimientoInventario
from backend.apps.inventario.services import aplicar_movimiento
from backend.apps.productos.models import Producto, Proveedor

from .models import DetalleCompra, FacturaCompra


@transaction.atomic
def crear_compra(*, empleado, payload: dict) -> FacturaCompra:
    key = (payload.get("idempotency_key") or "").strip() or None
    if key:
        existente = FacturaCompra.objects.filter(idempotency_key=key, empleado=empleado).first()
        if existente is not None:
            return existente

    proveedor = Proveedor.objects.get(pk=payload["id_proveedor"])
    items = payload.get("items") or []
    if not items:
        raise ValueError("La compra debe tener al menos un producto.")

    fecha_compra = payload.get("fecha_compra") or timezone.now()
    factura = FacturaCompra.objects.create(
        numero_factura_proveedor=payload.get("numero_factura_proveedor", "").strip() or "SIN-NUMERO",
        proveedor=proveedor,
        empleado=empleado,
        fecha_compra=fecha_compra,
        total_compra=Decimal("0"),
        observacion=payload.get("observacion", ""),
        idempotency_key=key,
    )

    total = Decimal("0")
    for item in items:
        producto = Producto.objects.select_for_update().get(pk=item["id_producto"])
        cantidad = Decimal(str(item["cantidad"]))
        unidad = item.get("unidad_medida") or producto.unidad_medida
        costo_unitario = Decimal(str(item["costo_unitario"]))
        if costo_unitario < 0 or cantidad <= 0:
            raise ValueError("Costo y cantidad deben ser válidos.")

        if producto.tipo_venta == Producto.TipoVenta.PESO:
            gramos = cantidad * Decimal("1000") if unidad == "KG" else cantidad
            subtotal_linea = (costo_unitario * (gramos / Decimal("1000"))).quantize(Decimal("0.01"))
        else:
            unidad = "UND"
            subtotal_linea = (costo_unitario * cantidad).quantize(Decimal("0.01"))

        total += subtotal_linea
        DetalleCompra.objects.create(
            factura_compra=factura,
            producto=producto,
            cantidad=cantidad,
            unidad_medida=unidad,
            costo_unitario=costo_unitario,
            subtotal_linea=subtotal_linea,
        )

        aplicar_movimiento(
            producto_id=producto.id,
            tipo_movimiento=MovimientoInventario.Tipo.COMPRA,
            direccion=MovimientoInventario.Direccion.ENTRADA,
            cantidad=cantidad,
            unidad_medida=unidad,
            empleado=empleado,
            motivo=MovimientoInventario.Motivo.COMPRA,
            observacion=f"Compra {factura.numero_factura_proveedor}",
            factura_compra=factura,
        )

        # Actualiza proveedor principal (requisito) y deja historial por factura_compra
        if producto.proveedor_principal_id != proveedor.id:
            producto.proveedor_principal = proveedor
            producto.save(update_fields=["proveedor_principal"])

    factura.total_compra = total.quantize(Decimal("0.01"))
    factura.save(update_fields=["total_compra"])
    return factura
