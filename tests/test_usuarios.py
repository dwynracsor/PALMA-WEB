import pytest
from django.test import Client

from backend.apps.usuarios.models import Empleado, Permiso
from backend.apps.usuarios.services import permisos_de


@pytest.fixture()
def client():
    return Client()


def login(client, username, password):
    r = client.post(
        '/api/auth/login',
        data={'username': username, 'password': password},
        content_type='application/json',
    )
    assert r.status_code == 200
    return r.json()


@pytest.mark.django_db
def test_permisos_de_usuario_no_admin_devuelve_objetos(seed):
    cajero = Empleado.objects.get(username='cajero')

    permisos = permisos_de(cajero)

    assert permisos
    assert all(isinstance(p, Permiso) for p in permisos)
    assert any(p.modulo == 'VENTAS' and p.accion == 'CREAR' for p in permisos)


@pytest.mark.django_db
def test_login_no_admin_con_permisos(seed, client):
    data = login(client, 'cajero', 'cajero123')

    assert data['user']['es_admin'] is False
    assert 'INVENTARIO:VER' in data['user']['permisos']
    assert 'INVENTARIO:AUTORIZAR' not in data['user']['permisos']
