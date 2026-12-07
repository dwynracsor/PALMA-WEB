from django.contrib.auth import login, logout
from django.middleware.csrf import get_token
from ninja import Router, Schema
from ninja.errors import HttpError

from backend.apps.usuarios.models import Accion, Empleado, Modulo, Permiso, UsuarioPermiso
from backend.apps.usuarios.services import login_usuario, permisos_de, registrar_evento_auditoria

router = Router(tags=["auth"])


class LoginIn(Schema):
    username: str
    password: str


class UserOut(Schema):
    id: int
    username: str
    nombre_completo: str
    rol: str
    es_admin: bool
    permisos: list[str]


class PermisoOut(Schema):
    modulo: str
    accion: str


class PermisoCrearIn(Schema):
    modulo: str
    accion: str


class AsignarPermisosIn(Schema):
    permisos: list[int]


def user_payload(user):
    permisos = permisos_de(user)
    return {
        "id": user.id,
        "username": user.username,
        "nombre_completo": user.nombre_completo or user.username,
        "rol": getattr(user, "rol", "ADMIN" if user.is_superuser else "CAJERO"),
        "es_admin": bool(getattr(user, "es_admin", user.is_superuser)),
        "permisos": [f"{p.modulo}:{p.accion}" for p in permisos],
    }


def require_auth(request):
    if not request.user.is_authenticated:
        raise HttpError(401, "No autenticado.")


def require_admin(request):
    require_auth(request)
    if not getattr(request.user, "es_admin", False):
        raise HttpError(403, "Solo administrador.")


@router.get("/csrf")
def csrf(request):
    return {"csrfToken": get_token(request)}


@router.post("/login")
def login_view(request, payload: LoginIn):
    user = login_usuario(payload.username, payload.password)
    if user is None:
        bloqueado = Empleado.objects.filter(username=payload.username.strip()).first()
        if bloqueado is not None and bloqueado.is_locked():
            raise HttpError(423, "Cuenta bloqueada por intentos fallidos. Intente más tarde.")
        raise HttpError(401, "Usuario o contraseña inválidos.")
    if not user.is_active:
        raise HttpError(403, "Usuario inactivo.")
    login(request, user)
    return {"ok": True, "user": user_payload(user)}


@router.post("/logout")
def logout_view(request):
    logout(request)
    return {"ok": True}


@router.get("/me")
def me(request):
    if not request.user.is_authenticated:
        raise HttpError(401, "No autenticado.")
    return user_payload(request.user)


@router.get("/permisos")
def listar_permisos(request):
    require_auth(request)
    return [{"modulo": p.modulo, "accion": p.accion} for p in Permiso.objects.all()]


@router.post("/permisos")
def crear_permiso(request, payload: PermisoCrearIn):
    require_admin(request)
    if payload.modulo not in Modulo.values:
        raise HttpError(422, f"Módulo inválido. Valores: {', '.join(Modulo.values)}")
    if payload.accion not in Accion.values:
        raise HttpError(422, f"Acción inválida. Valores: {', '.join(Accion.values)}")
    if Permiso.objects.filter(modulo=payload.modulo, accion=payload.accion).exists():
        raise HttpError(409, "Ese módulo/acción ya existe.")
    p = Permiso.objects.create(modulo=payload.modulo, accion=payload.accion)
    registrar_evento_auditoria(
        request.user, "crear_permiso", {"modulo": p.modulo, "accion": p.accion}
    )
    return {"id": p.id, "modulo": p.modulo, "accion": p.accion}


@router.get("/usuarios/{id}/permisos")
def permisos_de_usuario(request, id: int):
    require_auth(request)
    target = Empleado.objects.filter(pk=id).first()
    if target is None:
        raise HttpError(404, "Usuario no encontrado.")
    if target != request.user and not getattr(request.user, "es_admin", False):
        raise HttpError(403, "Solo administrador puede ver permisos de otros usuarios.")
    perms = permisos_de(target)
    return [{"modulo": p.modulo, "accion": p.accion} for p in perms]


@router.put("/usuarios/{id}/permisos")
def asignar_permisos(request, id: int, payload: AsignarPermisosIn):
    require_admin(request)
    target = Empleado.objects.filter(pk=id).first()
    if target is None:
        raise HttpError(404, "Usuario no encontrado.")
    ids_validos = []
    for pid in payload.permisos:
        p = Permiso.objects.filter(pk=pid).first()
        if p is None:
            raise HttpError(404, f"Permiso {pid} no encontrado.")
        ids_validos.append(p)
    UsuarioPermiso.objects.filter(usuario=target).delete()
    for p in ids_validos:
        UsuarioPermiso.objects.create(usuario=target, permiso=p, concedido_por=request.user)
    registrar_evento_auditoria(
        request.user,
        "asignar_permisos",
        {"usuario": target.username, "permisos": [f"{p.modulo}:{p.accion}" for p in ids_validos]},
    )
    return {"usuario": target.username, "permisos": [f"{p.modulo}:{p.accion}" for p in ids_validos]}
