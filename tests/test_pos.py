import pytest
from django.test import Client
from backend.apps.productos.models import Producto
from backend.apps.inventario.models import Inventario


@pytest.fixture()
def client():
    return Client()


def login(client, username, password):
    r = client.post('/api/auth/login', data={'username': username, 'password': password}, content_type='application/json')
    assert r.status_code == 200
    return r.json()


@pytest.mark.django_db
def test_venta_mixta_peso_y_unidad(seed, client):
    login(client, 'cajero', 'cajero123')
    r = client.post('/api/caja/abrir', data={'monto_inicial': 50000}, content_type='application/json')
    assert r.status_code == 200

    tomate = Producto.objects.get(sku_codigo_barras='FRU-001')
    arroz = Producto.objects.get(sku_codigo_barras='EMP-001')
    stock_tomate_antes = Inventario.objects.get(producto=tomate).stock_actual
    stock_arroz_antes = Inventario.objects.get(producto=arroz).stock_actual

    payload = {
        'metodo_pago': 'EFECTIVO',
        'monto_recibido': 20000,
        'descuento': 0,
        'items': [
            {'id_producto': tomate.id, 'cantidad': 350, 'unidad_medida': 'G'},  # 0.35kg * 3500 = 1225
            {'id_producto': arroz.id, 'cantidad': 1, 'unidad_medida': 'UND'},   # 3200
        ],
    }
    r = client.post('/api/ventas', data=payload, content_type='application/json')
    assert r.status_code == 200
    data = r.json()
    assert data['total'] == 4425.0
    assert data['cambio'] == 15575.0
    assert data['estado'] == 'PAGADA'

    stock_tomate_despues = Inventario.objects.get(producto=tomate).stock_actual
    stock_arroz_despues = Inventario.objects.get(producto=arroz).stock_actual
    assert float(stock_tomate_despues) == float(stock_tomate_antes) - 350.0
    assert float(stock_arroz_despues) == float(stock_arroz_antes) - 1.0


@pytest.mark.django_db
def test_stock_insuficiente(seed, client):
    login(client, 'cajero', 'cajero123')
    client.post('/api/caja/abrir', data={'monto_inicial': 0}, content_type='application/json')
    arroz = Producto.objects.get(sku_codigo_barras='EMP-001')
    payload = {
        'metodo_pago': 'EFECTIVO',
        'monto_recibido': 999999,
        'descuento': 0,
        'items': [{'id_producto': arroz.id, 'cantidad': 9999, 'unidad_medida': 'UND'}],
    }
    r = client.post('/api/ventas', data=payload, content_type='application/json')
    assert r.status_code == 400
    assert 'Stock insuficiente' in r.json()['detail']


@pytest.mark.django_db
def test_merma_cajero_pendiente_y_aprobacion_admin(seed, client):
    login(client, 'cajero', 'cajero123')
    tomate = Producto.objects.get(sku_codigo_barras='FRU-001')
    stock_antes = float(Inventario.objects.get(producto=tomate).stock_actual)

    # El cajero registra la merma, pero queda pendiente y no descuenta stock (Q10).
    r = client.post('/api/inventario/merma', data={
        'producto_id': tomate.id, 'cantidad': 100, 'unidad_medida': 'G', 'motivo': 'DANO', 'observacion': 'prueba'
    }, content_type='application/json')
    assert r.status_code == 200
    merma = r.json()
    assert merma['estado'] == 'PENDIENTE'
    assert float(Inventario.objects.get(producto=tomate).stock_actual) == stock_antes

    # El administrador aprueba y recién ahí se descuenta el stock.
    login(client, 'admin', 'admin123')
    r = client.post(f"/api/inventario/mermas/{merma['id']}/aprobar")
    assert r.status_code == 200
    assert r.json()['estado'] == 'APROBADA'
    assert float(Inventario.objects.get(producto=tomate).stock_actual) == stock_antes - 100.0


@pytest.mark.django_db
def test_compra_aumenta_stock(seed, client):
    login(client, 'admin', 'admin123')
    tomate = Producto.objects.get(sku_codigo_barras='FRU-001')
    antes = float(Inventario.objects.get(producto=tomate).stock_actual)
    proveedor_id = 1
    r = client.post('/api/compras', data={
        'id_proveedor': proveedor_id,
        'numero_factura_proveedor': 'FAC-1',
        'fecha_compra': '2026-04-01T10:00:00-05:00',
        'observacion': '',
        'items': [{'id_producto': tomate.id, 'cantidad': 2, 'unidad_medida': 'KG', 'costo_unitario': 2000}]
    }, content_type='application/json')
    assert r.status_code == 200
    despues = float(Inventario.objects.get(producto=tomate).stock_actual)
    assert despues == antes + 2000.0
