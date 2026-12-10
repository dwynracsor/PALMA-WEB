from datetime import timedelta
from decimal import Decimal

import pytest
from django.test import Client
from django.utils import timezone

from backend.apps.inventario.models import Inventario
from backend.apps.productos.models import Categoria, Producto, Promocion
from backend.apps.ventas.models import DetalleFactura


@pytest.fixture()
def client():
    return Client()


def login(client, username, password):
    r = client.post(
        "/api/auth/login",
        data={"username": username, "password": password},
        content_type="application/json",
    )
    assert r.status_code == 200
    return r.json()


def abrir_caja(client, monto=50000):
    r = client.post("/api/caja/abrir", data={"monto_inicial": monto}, content_type="application/json")
    assert r.status_code == 200


def crear_promocion(client, *, producto_id, tipo="PORCENTAJE", valor=10, inicio=None, fin=None, activa=True):
    ahora = timezone.now()
    inicio = inicio or (ahora - timedelta(hours=1))
    fin = fin or (ahora + timedelta(days=1))
    return client.post(
        "/api/promociones",
        data={
            "id_producto": producto_id,
            "tipo": tipo,
            "valor": valor,
            "fecha_inicio": inicio.isoformat(),
            "fecha_fin": fin.isoformat(),
            "activa": activa,
        },
        content_type="application/json",
    )


def test_admin_puede_crear_editar_y_desactivar_promocion(seed, client):
    login(client, "admin", "admin123")
    tomate = Producto.objects.get(sku_codigo_barras="FRU-001")

    r = crear_promocion(client, producto_id=tomate.id, tipo="PORCENTAJE", valor=10)
    assert r.status_code == 200
    data = r.json()
    assert data["id_producto"] == tomate.id
    assert data["tipo"] == "PORCENTAJE"
    assert data["vigente"] is True
    assert data["precio_base"] == 3500.0
    assert data["precio_promocional"] == 3150.0

    promo_id = data["id"]
    r = client.put(
        f"/api/promociones/{promo_id}",
        data={
            "id_producto": tomate.id,
            "tipo": "PRECIO_ESPECIAL",
            "valor": 3000,
            "fecha_inicio": (timezone.now() - timedelta(hours=1)).isoformat(),
            "fecha_fin": (timezone.now() + timedelta(days=2)).isoformat(),
            "activa": True,
        },
        content_type="application/json",
    )
    assert r.status_code == 200
    assert r.json()["tipo"] == "PRECIO_ESPECIAL"
    assert r.json()["precio_promocional"] == 3000.0

    r = client.post(f"/api/promociones/{promo_id}/desactivar")
    assert r.status_code == 200
    assert r.json()["activa"] is False
    assert r.json()["vigente"] is False


def test_cajero_no_puede_gestionar_promociones(seed, client):
    login(client, "cajero", "cajero123")
    tomate = Producto.objects.get(sku_codigo_barras="FRU-001")

    r = crear_promocion(client, producto_id=tomate.id, tipo="PORCENTAJE", valor=10)
    assert r.status_code == 403

    r = client.get("/api/promociones")
    assert r.status_code == 403


def test_precio_vigente_usa_promocion_activa_y_vigente(seed, client):
    login(client, "admin", "admin123")
    tomate = Producto.objects.get(sku_codigo_barras="FRU-001")
    crear_promocion(client, producto_id=tomate.id, tipo="PORCENTAJE", valor=20)

    r = client.get("/api/productos")
    assert r.status_code == 200
    pos_tomate = next(p for p in r.json() if p["sku_codigo_barras"] == "FRU-001")
    assert pos_tomate["precio_venta"] == 3500.0
    assert pos_tomate["precio_vigente"] == 2800.0
    assert "20" in pos_tomate["promocion"]

    publico = client.get("/api/public/productos/FRU-001").json()
    assert publico["precio_venta"] == 3500.0
    assert publico["precio_vigente"] == 2800.0
    assert publico["ahorro"] == 700.0
    assert "20" in publico["promocion"]


def test_promocion_vencida_o_inactiva_no_se_aplica(seed, client):
    login(client, "admin", "admin123")
    tomate = Producto.objects.get(sku_codigo_barras="FRU-001")
    ahora = timezone.now()

    vencida = crear_promocion(
        client,
        producto_id=tomate.id,
        valor=15,
        inicio=ahora - timedelta(days=5),
        fin=ahora - timedelta(days=1),
    )
    assert vencida.status_code == 200

    inactiva = crear_promocion(client, producto_id=tomate.id, valor=30, activa=False)
    assert inactiva.status_code == 200

    web = client.get("/api/public/productos/FRU-001").json()
    assert web["precio_vigente"] == 3500.0
    assert web["promocion"] is None


def test_conflicto_de_promos_aplica_la_de_mayor_beneficio(seed, client):
    login(client, "admin", "admin123")
    tomate = Producto.objects.get(sku_codigo_barras="FRU-001")
    # 10% => 3150; precio especial 2900 => gana precio especial
    crear_promocion(client, producto_id=tomate.id, tipo="PORCENTAJE", valor=10)
    crear_promocion(client, producto_id=tomate.id, tipo="PRECIO_ESPECIAL", valor=2900)

    web = client.get("/api/public/productos/FRU-001").json()
    assert web["precio_vigente"] == 2900.0
    assert web["promocion"] == "Precio especial 2900.00"


def test_validaciones_de_promocion(seed, client):
    login(client, "admin", "admin123")
    tomate = Producto.objects.get(sku_codigo_barras="FRU-001")
    ahora = timezone.now()

    r = crear_promocion(client, producto_id=tomate.id, tipo="PORCENTAJE", valor=120)
    assert r.status_code == 400

    r = crear_promocion(client, producto_id=tomate.id, tipo="PRECIO_ESPECIAL", valor=4000)
    assert r.status_code == 400

    r = crear_promocion(
        client,
        producto_id=tomate.id,
        tipo="PORCENTAJE",
        valor=10,
        inicio=ahora,
        fin=ahora - timedelta(hours=1),
    )
    assert r.status_code == 400


def test_venta_registra_promocion_aplicada(seed, client):
    login(client, "admin", "admin123")
    tomate = Producto.objects.get(sku_codigo_barras="FRU-001")
    promo = crear_promocion(client, producto_id=tomate.id, tipo="PORCENTAJE", valor=10).json()

    login(client, "cajero", "cajero123")
    abrir_caja(client)

    r = client.post(
        "/api/ventas",
        data={
            "metodo_pago": "EFECTIVO",
            "monto_recibido": 50000,
            "descuento": 0,
            "items": [{"id_producto": tomate.id, "cantidad": 1000, "unidad_medida": "G"}],
        },
        content_type="application/json",
    )
    assert r.status_code == 200
    venta = r.json()
    assert venta["total"] == 3150.0
    item = venta["items"][0]
    assert item["precio_unitario"] == 3150.0
    assert item["precio_base"] == 3500.0
    assert item["descuento_promocion"] == 350.0
    assert "10" in (item["promocion"] or "")

    detalle = DetalleFactura.objects.get(factura_id=venta["id_factura"])
    assert detalle.promocion_id == promo["id"]
    assert detalle.precio_base == Decimal("3500.00")
    assert detalle.precio_unitario == Decimal("3150.00")
    assert detalle.descuento_promocion == Decimal("350.00")


def test_catalogo_muestra_promocion_vigente(seed, client):
    login(client, "admin", "admin123")
    tomate = Producto.objects.get(sku_codigo_barras="FRU-001")
    crear_promocion(client, producto_id=tomate.id, tipo="PORCENTAJE", valor=10)

    r = client.get("/api/public/catalogo")
    assert r.status_code == 200
    data = next(p for p in r.json() if p["sku_codigo_barras"] == "FRU-001")
    assert data["precio_vigente"] == 3150.0
    assert data["precio_venta"] == 3500.0
    assert data["promocion"] is not None
    assert data["promocion_fin"] is not None
