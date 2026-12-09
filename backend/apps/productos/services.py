from dataclasses import dataclass
from decimal import Decimal

from django.utils import timezone


@dataclass(frozen=True)
class PrecioVigente:
    """Resultado único de precio usado por el POS y el catálogo público."""

    precio_base: Decimal
    precio_final: Decimal
    promocion: object | None = None

    @property
    def tiene_promocion(self) -> bool:
        return self.promocion is not None

    @property
    def ahorro(self) -> Decimal:
        return (self.precio_base - self.precio_final).quantize(Decimal("0.01"))


def _promociones_del_producto(producto):
    """Usa el prefetch si existe para evitar consultas N+1 en catálogo/POS."""
    cache = getattr(producto, "_prefetched_objects_cache", None)
    if cache and "promociones" in cache:
        return cache["promociones"]
    return producto.promociones.all()


def calcular_precio_vigente(producto, ahora=None) -> PrecioVigente:
    """Calcula el mejor precio vigente.

    Si hay varias promociones activas y vigentes para el mismo producto se elige
    la de mayor beneficio (menor precio final), según DI-07. Una promoción
    vencida, futura o inactiva nunca se aplica.
    """
    base = Decimal(producto.precio_venta).quantize(Decimal("0.01"))
    if not getattr(producto, "activo", True):
        return PrecioVigente(precio_base=base, precio_final=base, promocion=None)

    ahora = ahora or timezone.now()
    mejor_promocion = None
    mejor_precio = base

    for promo in _promociones_del_producto(producto):
        if not promo.esta_vigente(ahora):
            continue
        precio = promo.calcular_precio(base)
        if precio is None:
            continue
        if mejor_promocion is None or precio < mejor_precio:
            mejor_promocion = promo
            mejor_precio = precio

    return PrecioVigente(precio_base=base, precio_final=mejor_precio, promocion=mejor_promocion)


def precio_vigente(producto, ahora=None) -> Decimal:
    return calcular_precio_vigente(producto, ahora=ahora).precio_final
