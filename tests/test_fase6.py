from datetime import timedelta
from decimal import Decimal

import pytest
from django.test import Client
from django.utils import timezone

from backend.apps.inventario.models import Merma
from backend.apps.pedidos.models import Pedido
from backend.apps.productos.models import Producto
from backend.apps.ventas.models import Factura


@pytest.fixture()
def client():
    return Client()


def login(client, username, password):
    r = client.post("/api/auth/login", data={"username": username, "password": password}, content_type="application/json")
    assert r.status_code == 200
    return r.json()


def crear_venta(client):
    tomate = Producto.objects.get(sku_codigo_barras="FRU-001")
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
    return r.json()


def test_reportes_requieren_permiso_admin(seed, client):
    # sin login
    r = client.get("/api/reportes/ventas")
    assert r.status_code == 401

    login(client, "cajero", "cajero123")
    for path in ["/api/reportes/ventas", "/api/reportes/inventario", "/api/reportes/mermas", "/api/reportes/pedidos"]:
        r = client.get(path)
        assert r.status_code == 403


def test_reporte_ventas_resumen_y_filtro(seed, client):
    login(client, "cajero", "cajero123")
    client.post("/api/caja/abrir", data={"monto_inicial": 50000}, content_type="application/json")
    venta = crear_venta(client)

    login(client, "admin", "admin123")
    r = client.get("/api/reportes/ventas")
    assert r.status_code == 200
    data = r.json()
    assert data["resumen"]["cantidad_facturas"] >= 1
    assert data["resumen"]["total_ventas"] >= venta["total"]
    assert any(v["numero_factura"] == venta["numero_factura"] for v in data["ultimas_ventas"])

    # filtro por fecha futura -> vacío
    manana = (timezone.localdate() + timedelta(days=1)).isoformat()
    r = client.get(f"/api/reportes/ventas?desde={manana}&hasta={manana}")
    assert r.status_code == 200
    assert r.json()["resumen"]["cantidad_facturas"] == 0


def test_reporte_inventario_bajo_stock_y_valor(seed, client):
    login(client, "admin", "admin123")
    r = client.get("/api/reportes/inventario")
    assert r.status_code == 200
    data = r.json()
    assert data["resumen"]["productos"] >= 1
    assert data["resumen"]["valor_estimado_total"] > 0
    assert any("stock_disponible" in item for item in data["items"])

    # un filtro inexistente de alerta valida estructura
    r = client.get("/api/reportes/inventario?alerta=SIN_STOCK")
    assert r.status_code == 200
    assert isinstance(r.json()["items"], list)


def test_reporte_mermas_por_estado_y_motivo(seed, client):
    # crear merma como cajero (queda pendiente)
    login(client, "cajero", "cajero123")
    tomate = Producto.objects.get(sku_codigo_barras="FRU-001")
    r = client.post(
        "/api/inventario/merma",
        data={"producto_id": tomate.id, "cantidad": 100, "unidad_medida": "G", "motivo": "DANO", "observacion": "prueba"},
        content_type="application/json",
    )
    assert r.status_code == 200

    login(client, "admin", "admin123")
    r = client.get("/api/reportes/mermas?estado=PENDIENTE&motivo=DANO")
    assert r.status_code == 200
    data = r.json()
    assert data["resumen"]["total"] >= 1
    assert all(item["estado"] == "PENDIENTE" for item in data["items"])
    assert all(item["motivo"] == "DANO" for item in data["items"])


def test_reporte_pedidos_por_estado(seed, client):
    tomate = Producto.objects.get(sku_codigo_barras="FRU-001")
    # pedido público
    r = client.post(
        "/api/public/pedidos",
        data={
            "cliente_nombre": "Cliente Reporte",
            "cliente_telefono": "3000000000",
            "tipo_entrega": "RETIRO",
            "items": [{"id_producto": tomate.id, "cantidad": 500, "unidad_medida": "G"}],
        },
        content_type="application/json",
    )
    assert r.status_code == 200
    pedido = r.json()

    login(client, "admin", "admin123")
    r = client.get("/api/reportes/pedidos?estado=CREADO")
    assert r.status_code == 200
    data = r.json()
    assert data["resumen"]["cantidad_pedidos"] >= 1
    assert any(item["numero_pedido"] == pedido["numero_pedido"] for item in data["items"])
    assert any(e["estado"] == "CREADO" for e in data["resumen"]["por_estado"])
