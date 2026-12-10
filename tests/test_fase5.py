from datetime import timedelta
from decimal import Decimal

import pytest
from django.test import Client
from django.utils import timezone

from backend.apps.inventario.models import Inventario
from backend.apps.pedidos.models import Pedido, ReservaInventario, PagoPedido
from backend.apps.productos.models import Producto


@pytest.fixture()
def client():
    return Client()


def login(client, username, password):
    r = client.post("/api/auth/login", data={"username": username, "password": password}, content_type="application/json")
    assert r.status_code == 200
    return r.json()


def crear_pedido_api(client, *, producto_id, cantidad=1000, unidad="G"):
    return client.post(
        "/api/public/pedidos",
        data={
            "cliente_nombre": "Cliente Web",
            "cliente_telefono": "3001234567",
            "cliente_email": "cliente@example.com",
            "cliente_direccion": "",
            "cliente_notas": "",
            "tipo_entrega": "RETIRO",
            "items": [{"id_producto": producto_id, "cantidad": cantidad, "unidad_medida": unidad}],
        },
        content_type="application/json",
    )


def test_pago_simulado_aprobado_marca_pedido_pagado(seed, client):
    tomate = Producto.objects.get(sku_codigo_barras="FRU-001")
    pedido_id = crear_pedido_api(client, producto_id=tomate.id).json()["id"]

    login(client, "admin", "admin123")
    r = client.post(f"/api/pedidos/{pedido_id}/pago-simulado", data={"resultado": "APROBADO"}, content_type="application/json")
    assert r.status_code == 200
    data = r.json()
    assert data["estado"] == "PAGADO"
    assert data["ultimo_pago"]["estado"] == "APROBADO"
    assert data["ultimo_pago"]["es_prueba"] is True
    assert data["ultimo_pago"]["referencia"]
    assert PagoPedido.objects.filter(pedido_id=pedido_id, estado="APROBADO", es_prueba=True).exists()


def test_pago_simulado_rechazado_cancela_y_libera_reserva(seed, client):
    tomate = Producto.objects.get(sku_codigo_barras="FRU-001")
    stock_antes = Inventario.objects.get(producto=tomate).stock_actual
    pedido_id = crear_pedido_api(client, producto_id=tomate.id, cantidad=500).json()["id"]

    login(client, "admin", "admin123")
    r = client.post(f"/api/pedidos/{pedido_id}/pago-simulado", data={"resultado": "RECHAZADO"}, content_type="application/json")
    assert r.status_code == 200
    data = r.json()
    assert data["estado"] == "CANCELADO"
    assert "rechazado" in (data["motivo_cancelacion"] or "").lower()
    reserva = ReservaInventario.objects.get(pedido_id=pedido_id)
    assert reserva.estado == ReservaInventario.Estado.LIBERADA
    # stock físico no se tocó
    assert Inventario.objects.get(producto=tomate).stock_actual == stock_antes


def test_pago_simulado_pendiente_deja_pedido_en_pago_pendiente(seed, client):
    tomate = Producto.objects.get(sku_codigo_barras="FRU-001")
    pedido_id = crear_pedido_api(client, producto_id=tomate.id).json()["id"]

    login(client, "admin", "admin123")
    r = client.post(f"/api/pedidos/{pedido_id}/pago-simulado", data={"resultado": "PENDIENTE"}, content_type="application/json")
    assert r.status_code == 200
    data = r.json()
    assert data["estado"] == "PAGO_PENDIENTE"
    assert data["ultimo_pago"]["estado"] == "PENDIENTE"
    assert data["ultimo_pago"]["es_prueba"] is True
    # reserva sigue activa
    assert ReservaInventario.objects.get(pedido_id=pedido_id).estado == ReservaInventario.Estado.ACTIVA


def test_no_se_puede_simular_pago_si_reserva_vencio(seed, client):
    tomate = Producto.objects.get(sku_codigo_barras="FRU-001")
    pedido_id = crear_pedido_api(client, producto_id=tomate.id).json()["id"]
    ReservaInventario.objects.filter(pedido_id=pedido_id).update(vence_en=timezone.now() - timedelta(minutes=5))

    login(client, "admin", "admin123")
    r = client.post(f"/api/pedidos/{pedido_id}/pago-simulado", data={"resultado": "APROBADO"}, content_type="application/json")
    assert r.status_code == 400
    pedido = Pedido.objects.get(pk=pedido_id)
    assert pedido.estado == Pedido.Estado.VENCIDO
    assert not PagoPedido.objects.filter(pedido_id=pedido_id, estado="APROBADO").exists()


def test_no_se_puede_simular_pago_en_pedido_entregado(seed, client):
    tomate = Producto.objects.get(sku_codigo_barras="FRU-001")
    pedido_id = crear_pedido_api(client, producto_id=tomate.id).json()["id"]
    login(client, "admin", "admin123")
    # pagar y entregar
    client.post(f"/api/pedidos/{pedido_id}/pago-simulado", data={"resultado": "APROBADO"}, content_type="application/json")
    for estado in ["EN_PREPARACION", "LISTO", "ENTREGADO"]:
        resp = client.post(f"/api/pedidos/{pedido_id}/estado", data={"estado": estado}, content_type="application/json")
        assert resp.status_code == 200

    r = client.post(f"/api/pedidos/{pedido_id}/pago-simulado", data={"resultado": "APROBADO"}, content_type="application/json")
    assert r.status_code == 400
