import pytest
from django.test import Client

from backend.apps.inventario.models import Inventario
from backend.apps.productos.models import Categoria, Producto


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


def test_catalogo_publico_no_requiere_login(seed, client):
    r = client.get("/api/public/catalogo")

    assert r.status_code == 200
    data = r.json()
    assert data
    tomate = next(p for p in data if p["sku_codigo_barras"] == "FRU-001")
    assert tomate["nombre_producto"] == "Tomate chonto"
    assert tomate["precio_venta"] == 3500.0
    assert tomate["precio_vigente"] == 3500.0
    assert tomate["disponible"] is True
    assert tomate["unidad_medida"] == "KG"
    assert tomate["imagen_url"] is None
    assert tomate["promocion"] is None


def test_catalogo_filtra_por_texto_y_categoria(seed, client):
    categoria = Categoria.objects.get(nombre_categoria="Frutas")

    r = client.get("/api/public/catalogo", {"q": "banano"})
    assert r.status_code == 200
    assert {p["sku_codigo_barras"] for p in r.json()} == {"FRU-004"}

    r = client.get("/api/public/catalogo", {"categoria": categoria.id})
    assert r.status_code == 200
    skus = {p["sku_codigo_barras"] for p in r.json()}
    assert {"FRU-004", "FRU-005"}.issubset(skus)
    assert "FRU-001" not in skus


def test_catalogo_excluye_productos_inactivos(seed, client):
    Producto.objects.filter(sku_codigo_barras="FRU-001").update(activo=False)

    r = client.get("/api/public/catalogo", {"q": "FRU-001"})

    assert r.status_code == 200
    assert r.json() == []


def test_catalogo_marca_agotado_y_filtra_disponibles(seed, client):
    tomate = Producto.objects.get(sku_codigo_barras="FRU-001")
    Inventario.objects.filter(producto=tomate).update(stock_actual=0)

    completo = client.get("/api/public/catalogo", {"q": "tomate"}).json()
    assert len(completo) == 1
    assert completo[0]["disponible"] is False
    assert completo[0]["alerta"] == "SIN_STOCK"

    disponibles = client.get("/api/public/catalogo", {"q": "tomate", "solo_disponibles": True}).json()
    assert disponibles == []


def test_detalle_publico_por_sku_y_404(seed, client):
    r = client.get("/api/public/productos/FRU-001")
    assert r.status_code == 200
    assert r.json()["nombre_producto"] == "Tomate chonto"

    # El SKU se resuelve sin distinguir mayúsculas/minúsculas.
    r = client.get("/api/public/productos/fru-001")
    assert r.status_code == 200

    r = client.get("/api/public/productos/NO-EXISTE")
    assert r.status_code == 404
    assert "no encontrado" in r.json()["detail"].lower()


def test_precio_y_stock_coinciden_entre_pos_y_catalogo(seed, client):
    login(client, "admin", "admin123")
    pos = {p["sku_codigo_barras"]: p for p in client.get("/api/productos").json()}
    web = client.get("/api/public/productos/FRU-001").json()

    assert web["precio_venta"] == pos["FRU-001"]["precio_venta"]
    assert web["precio_vigente"] == pos["FRU-001"]["precio_venta"]
    assert web["stock_actual"] == pos["FRU-001"]["stock_actual"]


def test_venta_actualiza_el_stock_del_catalogo_publico(seed, client):
    login(client, "cajero", "cajero123")
    abrir_caja(client)
    tomate = Producto.objects.get(sku_codigo_barras="FRU-001")
    antes = client.get("/api/public/productos/FRU-001").json()["stock_actual"]

    r = client.post(
        "/api/ventas",
        data={
            "metodo_pago": "EFECTIVO",
            "monto_recibido": 50000,
            "descuento": 0,
            "items": [{"id_producto": tomate.id, "cantidad": 350, "unidad_medida": "G"}],
        },
        content_type="application/json",
    )
    assert r.status_code == 200

    despues = client.get("/api/public/productos/FRU-001").json()["stock_actual"]
    assert despues == antes - 350.0


def test_imagen_opcional_se_expone_en_catalogo(seed, client):
    login(client, "admin", "admin123")
    categoria = Categoria.objects.get(nombre_categoria="Otros")
    r = client.post(
        "/api/productos",
        data={
            "sku_codigo_barras": "IMG-001",
            "nombre_producto": "Producto con imagen",
            "id_categoria": categoria.id,
            "tipo_venta": "UNIDAD",
            "unidad_medida": "UND",
            "precio_venta": 1500,
            "imagen_url": "https://example.com/producto.jpg",
        },
        content_type="application/json",
    )
    assert r.status_code == 200
    assert r.json()["imagen_url"] == "https://example.com/producto.jpg"

    publico = client.get("/api/public/productos/IMG-001")
    assert publico.status_code == 200
    assert publico.json()["imagen_url"] == "https://example.com/producto.jpg"


def test_paginas_publicas_de_catalogo_y_ficha(seed, client):
    r = client.get("/catalogo/")
    assert r.status_code == 200
    assert b"/static/js/catalogo.js" in r.content

    r = client.get("/producto/FRU-001/")
    assert r.status_code == 200
    assert b"/static/js/catalogo.js" in r.content
