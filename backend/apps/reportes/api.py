from datetime import datetime, time
from decimal import Decimal

from django.db.models import Count, Sum, F
from django.utils import timezone
from ninja import Router

from backend.apps.inventario.models import Merma
from backend.apps.inventario.services import cantidad_reservada_producto
from backend.apps.pedidos.models import Pedido
from backend.apps.productos.models import Producto
from backend.apps.usuarios.models import Accion, Modulo
from backend.apps.usuarios.permisos import require_permiso
from backend.apps.ventas.models import Factura

router = Router(tags=["reportes"])


def _parse_date(value: str | None):
    if not value:
        return None
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError:
        return None


def _rango_fechas(desde: str = "", hasta: str = ""):
    d = _parse_date(desde)
    h = _parse_date(hasta)
    start = timezone.make_aware(datetime.combine(d, time.min)) if d else None
    end = timezone.make_aware(datetime.combine(h, time.max)) if h else None
    return start, end


@router.get("/reportes/ventas")
def reporte_ventas(request, desde: str = "", hasta: str = ""):
    require_permiso(request, Modulo.REPORTES, Accion.VER)
    start, end = _rango_fechas(desde, hasta)
    qs = Factura.objects.filter(estado=Factura.Estado.PAGADA)
    if start:
        qs = qs.filter(fecha_factura__gte=start)
    if end:
        qs = qs.filter(fecha_factura__lte=end)

    agg = qs.aggregate(total_ventas=Sum("total"), subtotal=Sum("subtotal"), descuentos=Sum("descuento"), cantidad=Count("id"))
    por_metodo = (
        qs.values("metodo_pago")
        .annotate(total=Sum("total"), cantidad=Count("id"))
        .order_by("metodo_pago")
    )
    ultimas = list(
        qs.select_related("empleado", "cliente")
        .order_by("-fecha_factura")[:20]
        .values(
            "id",
            "numero_factura",
            "fecha_factura",
            "metodo_pago",
            "total",
            "estado",
            empleado_nombre=F("empleado__nombre_completo"),
            cliente_nombre=F("cliente__nombre_cliente"),
        )
    )
    for f in ultimas:
        f["id_factura"] = f.pop("id")
        f["fecha_factura"] = f["fecha_factura"].isoformat() if f["fecha_factura"] else None
        f["total"] = float(f["total"] or 0)

    return {
        "filtros": {"desde": desde, "hasta": hasta},
        "resumen": {
            "cantidad_facturas": int(agg["cantidad"] or 0),
            "total_ventas": float(agg["total_ventas"] or 0),
            "subtotal": float(agg["subtotal"] or 0),
            "descuentos": float(agg["descuentos"] or 0),
            "ticket_promedio": float((agg["total_ventas"] or 0) / agg["cantidad"]) if agg["cantidad"] else 0.0,
        },
        "por_metodo": [
            {"metodo_pago": r["metodo_pago"], "cantidad": int(r["cantidad"] or 0), "total": float(r["total"] or 0)}
            for r in por_metodo
        ],
        "ultimas_ventas": ultimas,
    }


@router.get("/reportes/inventario")
def reporte_inventario(request, alerta: str = ""):
    require_permiso(request, Modulo.REPORTES, Accion.VER)
    qs = Producto.objects.select_related("categoria", "inventario").filter(activo=True).order_by("nombre_producto")
    items = []
    total_valorizado = Decimal("0")
    conteo = {"OK": 0, "BAJO_STOCK": 0, "SIN_STOCK": 0}
    for p in qs:
        inv = p.inventario if hasattr(p, "inventario") else None
        stock = Decimal(inv.stock_actual) if inv else Decimal("0")
        reservado = cantidad_reservada_producto(p.id)
        disponible = stock - reservado
        if disponible < 0:
            disponible = Decimal("0")
        minimo = Decimal(p.stock_minimo or 0)
        estado = "SIN_STOCK" if disponible <= 0 else ("BAJO_STOCK" if disponible <= minimo else "OK")
        conteo[estado] += 1
        valor = (stock * Decimal(p.precio_venta)).quantize(Decimal("0.01"))
        total_valorizado += valor
        if alerta and alerta.upper() != estado:
            continue
        items.append(
            {
                "id_producto": p.id,
                "sku_codigo_barras": p.sku_codigo_barras,
                "nombre_producto": p.nombre_producto,
                "categoria": p.categoria.nombre_categoria,
                "stock_actual": float(stock),
                "stock_reservado": float(reservado),
                "stock_disponible": float(disponible),
                "stock_minimo": float(minimo),
                "alerta": estado,
                "precio_venta": float(p.precio_venta),
                "valor_estimado": float(valor),
            }
        )
    return {
        "filtros": {"alerta": alerta},
        "resumen": {
            "productos": len(items) if alerta else sum(conteo.values()),
            "ok": conteo["OK"],
            "bajo_stock": conteo["BAJO_STOCK"],
            "sin_stock": conteo["SIN_STOCK"],
            "valor_estimado_total": float(total_valorizado.quantize(Decimal("0.01"))),
        },
        "items": items,
    }


@router.get("/reportes/mermas")
def reporte_mermas(request, desde: str = "", hasta: str = "", estado: str = "", motivo: str = ""):
    require_permiso(request, Modulo.REPORTES, Accion.VER)
    start, end = _rango_fechas(desde, hasta)
    qs = Merma.objects.select_related("producto", "solicitado_por", "resuelto_por")
    if start:
        qs = qs.filter(fecha_solicitud__gte=start)
    if end:
        qs = qs.filter(fecha_solicitud__lte=end)
    if estado:
        qs = qs.filter(estado=estado.upper())
    if motivo:
        qs = qs.filter(motivo=motivo.upper())

    por_estado = qs.values("estado").annotate(cantidad=Count("id")).order_by("estado")
    por_motivo = qs.values("motivo").annotate(cantidad=Count("id")).order_by("motivo")
    items = []
    for m in qs.order_by("-fecha_solicitud")[:200]:
        items.append(
            {
                "id": m.id,
                "fecha_solicitud": m.fecha_solicitud.isoformat(),
                "producto": m.producto.nombre_producto,
                "cantidad": float(m.cantidad),
                "unidad_medida": m.unidad_medida,
                "motivo": m.motivo,
                "estado": m.estado,
                "solicitado_por": m.solicitado_por.nombre_completo,
                "resuelto_por": m.resuelto_por.nombre_completo if m.resuelto_por else None,
            }
        )
    return {
        "filtros": {"desde": desde, "hasta": hasta, "estado": estado, "motivo": motivo},
        "resumen": {
            "total": qs.count(),
            "por_estado": {r["estado"]: int(r["cantidad"]) for r in por_estado},
            "por_motivo": {r["motivo"]: int(r["cantidad"]) for r in por_motivo},
        },
        "items": items,
    }


@router.get("/reportes/pedidos")
def reporte_pedidos(request, desde: str = "", hasta: str = "", estado: str = ""):
    require_permiso(request, Modulo.REPORTES, Accion.VER)
    start, end = _rango_fechas(desde, hasta)
    qs = Pedido.objects.all()
    if start:
        qs = qs.filter(fecha_creacion__gte=start)
    if end:
        qs = qs.filter(fecha_creacion__lte=end)
    if estado:
        qs = qs.filter(estado=estado.upper())

    por_estado = qs.values("estado").annotate(cantidad=Count("id"), total=Sum("total")).order_by("estado")
    agg = qs.aggregate(cantidad=Count("id"), total=Sum("total"))
    items = []
    for p in qs.order_by("-fecha_creacion")[:200]:
        items.append(
            {
                "id": p.id,
                "numero_pedido": p.numero_pedido,
                "fecha_creacion": p.fecha_creacion.isoformat(),
                "cliente_nombre": p.cliente_nombre,
                "tipo_entrega": p.tipo_entrega,
                "estado": p.estado,
                "total": float(p.total or 0),
            }
        )
    return {
        "filtros": {"desde": desde, "hasta": hasta, "estado": estado},
        "resumen": {
            "cantidad_pedidos": int(agg["cantidad"] or 0),
            "total_pedidos": float(agg["total"] or 0),
            "por_estado": [
                {"estado": r["estado"], "cantidad": int(r["cantidad"] or 0), "total": float(r["total"] or 0)}
                for r in por_estado
            ],
        },
        "items": items,
    }
