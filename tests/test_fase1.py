from datetime import timedelta

import pytest
from django.test import Client
from django.utils import timezone

from backend.apps.compras.models import FacturaCompra
from backend.apps.inventario.models import Inventario
from backend.apps.productos.models import Categoria, Producto
from backend.apps.usuarios.models import Empleado
from backend.apps.ventas.models import Factura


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


def venta_payload(producto, cantidad=350, key=None):
    payload = {
        "metodo_pago": "EFECTIVO",
        "monto_recibido": 50000,
        "descuento": 0,
        "items": [{"id_producto": producto.id, "cantidad": cantidad, "unidad_medida": "G"}],
    }
    if key:
        payload["idempotency_key"] = key
    return payload


# ---------------------------------------------------------------------------
# F1-01 Permisos granulares
# ---------------------------------------------------------------------------

@pytest.mark.django_db
def test_cajero_sin_permisos_sensibles_recibe_403(seed, client):
    login(client, "cajero", "cajero123")
    tomate = Producto.objects.get(sku_codigo_barras="FRU-001")
    categoria = Categoria.objects.first()

    r = client.post(
        "/api/inventario/ajuste",
        data={"producto_id": tomate.id, "stock_nuevo": 100, "observacion": "prueba"},
        content_type="application/json",
    )
    assert r.status_code == 403

    r = client.post(
        "/api/productos",
        data={
            "nombre_producto": "Producto cajero",
            "id_categoria": categoria.id,
            "tipo_venta": "UNIDAD",
            "unidad_medida": "UND",
            "precio_venta": 1000,
        },
        content_type="application/json",
    )
    assert r.status_code == 403

    r = client.post(
        "/api/compras",
        data={
            "id_proveedor": 1,
            "items": [{"id_producto": tomate.id, "cantidad": 1, "unidad_medida": "KG", "costo_unitario": 1000}],
        },
        content_type="application/json",
    )
    assert r.status_code == 403

    abrir_caja(client)
    r = client.post(
        "/api/caja/movimientos",
        data={"tipo": "RETIRO", "monto": 1000, "motivo": "prueba"},
        content_type="application/json",
    )
    assert r.status_code == 403


@pytest.mark.django_db
def test_cajero_no_puede_aprobar_merma(seed, client):
    login(client, "cajero", "cajero123")
    tomate = Producto.objects.get(sku_codigo_barras="FRU-001")
    r = client.post(
        "/api/inventario/merma",
        data={"producto_id": tomate.id, "cantidad": 100, "unidad_medida": "G", "motivo": "DANO"},
        content_type="application/json",
    )
    assert r.status_code == 200
    merma_id = r.json()["id"]

    r = client.post(f"/api/inventario/mermas/{merma_id}/aprobar")
    assert r.status_code == 403


@pytest.mark.django_db
def test_endpoint_privado_sin_sesion_devuelve_401(client):
    r = client.get("/api/productos")
    assert r.status_code == 401


@pytest.mark.django_db
def test_admin_puede_operaciones_sensibles(seed, client):
    login(client, "admin", "admin123")
    tomate = Producto.objects.get(sku_codigo_barras="FRU-001")
    stock_antes = float(Inventario.objects.get(producto=tomate).stock_actual)

    r = client.post(
        "/api/inventario/ajuste",
        data={"producto_id": tomate.id, "stock_nuevo": stock_antes + 500, "observacion": "ajuste admin"},
        content_type="application/json",
    )
    assert r.status_code == 200
    assert float(Inventario.objects.get(producto=tomate).stock_actual) == stock_antes + 500


@pytest.mark.django_db
def test_anulacion_fuera_de_plazo_requiere_autorizacion(seed, client):
    login(client, "cajero", "cajero123")
    abrir_caja(client)
    tomate = Producto.objects.get(sku_codigo_barras="FRU-001")
    r = client.post("/api/ventas", data=venta_payload(tomate), content_type="application/json")
    assert r.status_code == 200
    factura_id = r.json()["id_factura"]

    Factura.objects.filter(pk=factura_id).update(fecha_factura=timezone.now() - timedelta(minutes=10))

    r = client.post(
        f"/api/ventas/{factura_id}/anular",
        data={"motivo": "prueba fuera de plazo"},
        content_type="application/json",
    )
    assert r.status_code == 403

    login(client, "admin", "admin123")
    r = client.post(
        f"/api/ventas/{factura_id}/anular",
        data={"motivo": "autorizada por admin"},
        content_type="application/json",
    )
    assert r.status_code == 200
    assert r.json()["estado"] == "ANULADA"


# ---------------------------------------------------------------------------
# F1-02 Validación de productos
# ---------------------------------------------------------------------------

@pytest.mark.django_db
def test_producto_por_peso_con_unidad_invalida_es_rechazado(seed, client):
    login(client, "admin", "admin123")
    categoria = Categoria.objects.first()
    r = client.post(
        "/api/productos",
        data={
            "nombre_producto": "Producto inválido",
            "id_categoria": categoria.id,
            "tipo_venta": "PESO",
            "unidad_medida": "UND",
            "precio_venta": 1000,
        },
        content_type="application/json",
    )
    assert r.status_code == 400
    assert "unidad" in r.json()["detail"].lower()


@pytest.mark.django_db
def test_producto_por_unidad_con_unidad_invalida_es_rechazado(seed, client):
    login(client, "admin", "admin123")
    categoria = Categoria.objects.first()
    r = client.post(
        "/api/productos",
        data={
            "nombre_producto": "Producto inválido",
            "id_categoria": categoria.id,
            "tipo_venta": "UNIDAD",
            "unidad_medida": "KG",
            "precio_venta": 1000,
        },
        content_type="application/json",
    )
    assert r.status_code == 400
    assert "unidad" in r.json()["detail"].lower()


# ---------------------------------------------------------------------------
# F1-04 CRUD real de usuarios
# ---------------------------------------------------------------------------

@pytest.mark.django_db
def test_admin_puede_listar_crear_editar_y_desactivar_usuarios(seed, client):
    login(client, "admin", "admin123")

    r = client.get("/api/auth/usuarios")
    assert r.status_code == 200
    usernames = {u["username"] for u in r.json()}
    assert {"admin", "cajero"}.issubset(usernames)

    r = client.post(
        "/api/auth/usuarios",
        data={
            "username": "nuevo.cajero",
            "nombre_completo": "Nuevo Cajero",
            "rol": "CAJERO",
            "password": "clave123",
            "email": "nuevo@palma.com",
            "telefono": "3000000000",
        },
        content_type="application/json",
    )
    assert r.status_code == 200
    uid = r.json()["id"]
    creado = Empleado.objects.get(pk=uid)
    assert creado.check_password("clave123")

    r = client.put(
        f"/api/auth/usuarios/{uid}",
        data={"nombre_completo": "Cajero Editado", "email": "editado@palma.com"},
        content_type="application/json",
    )
    assert r.status_code == 200
    assert r.json()["nombre_completo"] == "Cajero Editado"

    r = client.put(
        f"/api/auth/usuarios/{uid}",
        data={"password": "otraclave"},
        content_type="application/json",
    )
    assert r.status_code == 200
    creado.refresh_from_db()
    assert creado.check_password("otraclave")

    r = client.delete(f"/api/auth/usuarios/{uid}")
    assert r.status_code == 200
    creado.refresh_from_db()
    assert creado.is_active is False


@pytest.mark.django_db
def test_no_se_puede_desactivar_al_ultimo_admin(seed, client):
    login(client, "admin", "admin123")
    admin = Empleado.objects.get(username="admin")

    r = client.delete(f"/api/auth/usuarios/{admin.id}")
    assert r.status_code == 400

    r = client.put(
        f"/api/auth/usuarios/{admin.id}",
        data={"rol": "CAJERO"},
        content_type="application/json",
    )
    assert r.status_code == 400


# ---------------------------------------------------------------------------
# F1-05 Idempotencia
# ---------------------------------------------------------------------------

@pytest.mark.django_db
def test_venta_idempotente_no_duplica_stock_ni_factura(seed, client):
    login(client, "cajero", "cajero123")
    abrir_caja(client)
    tomate = Producto.objects.get(sku_codigo_barras="FRU-001")
    stock_antes = float(Inventario.objects.get(producto=tomate).stock_actual)
    payload = venta_payload(tomate, key="venta-idempotente-1")

    r1 = client.post("/api/ventas", data=payload, content_type="application/json")
    r2 = client.post("/api/ventas", data=payload, content_type="application/json")

    assert r1.status_code == 200
    assert r2.status_code == 200
    assert r1.json()["id_factura"] == r2.json()["id_factura"]
    assert Factura.objects.filter(idempotency_key="venta-idempotente-1").count() == 1
    assert float(Inventario.objects.get(producto=tomate).stock_actual) == stock_antes - 350.0


@pytest.mark.django_db
def test_compra_idempotente_no_duplica_stock_ni_factura(seed, client):
    login(client, "admin", "admin123")
    tomate = Producto.objects.get(sku_codigo_barras="FRU-001")
    stock_antes = float(Inventario.objects.get(producto=tomate).stock_actual)
    payload = {
        "id_proveedor": 1,
        "numero_factura_proveedor": "FAC-IDEM-1",
        "fecha_compra": "2026-04-01T10:00:00-05:00",
        "idempotency_key": "compra-idempotente-1",
        "items": [{"id_producto": tomate.id, "cantidad": 2, "unidad_medida": "KG", "costo_unitario": 2000}],
    }

    r1 = client.post("/api/compras", data=payload, content_type="application/json")
    r2 = client.post("/api/compras", data=payload, content_type="application/json")

    assert r1.status_code == 200
    assert r2.status_code == 200
    assert r1.json()["id"] == r2.json()["id"]
    assert FacturaCompra.objects.filter(idempotency_key="compra-idempotente-1").count() == 1
    assert float(Inventario.objects.get(producto=tomate).stock_actual) == stock_antes + 2000.0
