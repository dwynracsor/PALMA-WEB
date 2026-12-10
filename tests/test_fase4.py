from datetime import timedelta
from decimal import Decimal

import pytest
from django.test import Client
from django.utils import timezone

from backend.apps.inventario.models import Inventario, MovimientoInventario
from backend.apps.pedidos.models import Pedido, ReservaInventario
from backend.apps.pedidos.services import crear_pedido_publico, expirar_reservas
from backend.apps.productos.models import Producto


@pytest.fixture()
def client():
    return Client()


def login(client, username, password):
    r = client.post("/api/auth/login", data={"username": username, "password": password}, content_type="application/json")
    assert r.status_code == 200
    return r.json()


def crear_pedido_api(client, *, producto_id, cantidad=1000, unidad="G", telefono="3001234567", entrega="RETIRO", direccion=""):
    return client.post(
        "/api/public/pedidos",
        data={
            "cliente_nombre": "Cliente Web",
            "cliente_telefono": telefono,
            "cliente_email": "cliente@example.com",
            "cliente_direccion": direccion,
            "cliente_notas": "Traer cambio",
            "tipo_entrega": entrega,
            "items": [{"id_producto": producto_id, "cantidad": cantidad, "unidad_medida": unidad}],
        },
        content_type="application/json",
    )


def test_crear_pedido_publico_reserva_stock_y_aparece_en_panel(seed, client):
    tomate = Producto.objects.get(sku_codigo_barras="FRU-001")
    antes = Inventario.objects.get(producto=tomate).stock_actual

    r = crear_pedido_api(client, producto_id=tomate.id, cantidad=1000, unidad="G")
    assert r.status_code == 200
    data = r.json()
    assert data["estado"] == "CREADO"
    assert data["total"] == 3500.0
    assert data["reserva_expira_en"] is not None
    assert data["items"][0]["reserva_estado"] == "ACTIVA"

    # El stock físico no sale hasta entregar; la reserva sí reduce disponibilidad.
    despues = Inventario.objects.get(producto=tomate).stock_actual
    assert despues == antes

    login(client, "admin", "admin123")
    listado = client.get("/api/pedidos").json()
    assert any(p["numero_pedido"] == data["numero_pedido"] for p in listado)

    publico = client.get("/api/public/productos/FRU-001").json()
    assert publico["stock_actual"] == float(antes)
    assert publico["stock_disponible"] == float(antes - Decimal("1000"))


def test_no_permite_sobreventa_por_reservas(seed, client):
    tomate = Producto.objects.get(sku_codigo_barras="FRU-001")
    Inventario.objects.filter(producto=tomate).update(stock_actual=Decimal("1000"))

    r1 = crear_pedido_api(client, producto_id=tomate.id, cantidad=800, unidad="G", telefono="3000000001")
    assert r1.status_code == 200

    r2 = crear_pedido_api(client, producto_id=tomate.id, cantidad=300, unidad="G", telefono="3000000002")
    assert r2.status_code == 409
    assert "insuficiente" in r2.json()["detail"].lower()


def test_expiracion_libera_reserva_y_marca_pedido_vencido(seed, client):
    tomate = Producto.objects.get(sku_codigo_barras="FRU-001")
    Inventario.objects.filter(producto=tomate).update(stock_actual=Decimal("1000"))
    r = crear_pedido_api(client, producto_id=tomate.id, cantidad=1000, unidad="G")
    assert r.status_code == 200
    pedido_id = r.json()["id"]

    ReservaInventario.objects.filter(pedido_id=pedido_id).update(vence_en=timezone.now() - timedelta(minutes=1))
    procesadas = expirar_reservas()
    assert procesadas == 1

    pedido = Pedido.objects.get(pk=pedido_id)
    assert pedido.estado == Pedido.Estado.VENCIDO
    reserva = ReservaInventario.objects.get(pedido_id=pedido_id)
    assert reserva.estado == ReservaInventario.Estado.VENCIDA

    # La disponibilidad vuelve a quedar libre.
    publico = client.get("/api/public/productos/FRU-001").json()
    assert publico["stock_disponible"] == 1000.0


def test_cancelacion_manual_libera_reserva(seed, client):
    tomate = Producto.objects.get(sku_codigo_barras="FRU-001")
    r = crear_pedido_api(client, producto_id=tomate.id, cantidad=500, unidad="G")
    pedido_id = r.json()["id"]

    login(client, "admin", "admin123")
    r = client.post(
        f"/api/pedidos/{pedido_id}/estado",
        data={"estado": "CANCELADO", "motivo": "Cliente desistió"},
        content_type="application/json",
    )
    assert r.status_code == 200
    assert r.json()["estado"] == "CANCELADO"
    reserva = ReservaInventario.objects.get(pedido_id=pedido_id)
    assert reserva.estado == ReservaInventario.Estado.LIBERADA


def test_pedido_pagado_no_se_vence_automaticamente(seed, client):
    tomate = Producto.objects.get(sku_codigo_barras="FRU-001")
    r = crear_pedido_api(client, producto_id=tomate.id, cantidad=500, unidad="G")
    pedido = Pedido.objects.get(pk=r.json()["id"])
    pedido.estado = Pedido.Estado.PAGADO
    pedido.save(update_fields=["estado"])
    ReservaInventario.objects.filter(pedido=pedido).update(vence_en=timezone.now() - timedelta(minutes=1))

    procesadas = expirar_reservas()
    assert procesadas == 0
    pedido.refresh_from_db()
    assert pedido.estado == Pedido.Estado.PAGADO


def test_entregar_pedido_descuenta_stock_y_consumes_reserva(seed, client):
    tomate = Producto.objects.get(sku_codigo_barras="FRU-001")
    stock_antes = Inventario.objects.get(producto=tomate).stock_actual
    r = crear_pedido_api(client, producto_id=tomate.id, cantidad=1000, unidad="G")
    pedido_id = r.json()["id"]

    login(client, "admin", "admin123")
    # Transición válida hasta entrega
    for estado in ["PAGADO", "EN_PREPARACION", "LISTO", "ENTREGADO"]:
        resp = client.post(f"/api/pedidos/{pedido_id}/estado", data={"estado": estado}, content_type="application/json")
        assert resp.status_code == 200

    pedido = Pedido.objects.get(pk=pedido_id)
    assert pedido.estado == Pedido.Estado.ENTREGADO
    assert pedido.fecha_entrega is not None
    assert ReservaInventario.objects.get(pedido_id=pedido_id).estado == ReservaInventario.Estado.CONSUMIDA
    stock_despues = Inventario.objects.get(producto=tomate).stock_actual
    assert stock_despues == stock_antes - Decimal("1000")
    mov = MovimientoInventario.objects.filter(producto=tomate, tipo_movimiento="PEDIDO").latest("id")
    assert mov.direccion == "SALIDA"


@pytest.mark.django_db(transaction=True)
def test_concurrencia_no_sobrevende_stock(seed):
    """Dos pedidos simultáneos no pueden reservar más stock del disponible."""
    import threading
    from django.conf import settings
    from django.db import close_old_connections

    if settings.DATABASES["default"]["ENGINE"].endswith("sqlite3"):
        pytest.skip("La prueba de concurrencia real requiere un motor con bloqueos por fila (MySQL/Postgres).")

    tomate = Producto.objects.get(sku_codigo_barras="FRU-001")
    Inventario.objects.filter(producto=tomate).update(stock_actual=Decimal("1000"))

    resultados = []
    errors = []

    def worker(tel):
        close_old_connections()
        try:
            crear_pedido_publico(
                payload={
                    "cliente_nombre": "Concurrente",
                    "cliente_telefono": tel,
                    "cliente_email": "",
                    "cliente_direccion": "",
                    "cliente_notas": "",
                    "tipo_entrega": "RETIRO",
                    "items": [{"id_producto": tomate.id, "cantidad": 1000, "unidad_medida": "G"}],
                }
            )
            resultados.append("ok")
        except Exception as e:
            errors.append(str(e))
        finally:
            close_old_connections()

    t1 = threading.Thread(target=worker, args=("3001111111",))
    t2 = threading.Thread(target=worker, args=("3002222222",))
    t1.start(); t2.start(); t1.join(); t2.join()

    assert len(resultados) == 1
    assert len(errors) == 1
    assert ReservaInventario.objects.filter(producto=tomate, estado=ReservaInventario.Estado.ACTIVA).count() == 1
