from django.contrib.auth import login, logout
from django.db.models import Q
from django.middleware.csrf import get_token
from ninja import Router, Schema
from ninja.errors import HttpError

from backend.apps.usuarios.models import Accion, Empleado, Modulo, Permiso, UsuarioPermiso
from backend.apps.usuarios.permisos import require_auth, require_permiso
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
    id: int
    modulo: str
    accion: str


class PermisoCrearIn(Schema):
    modulo: str
    accion: str


class AsignarPermisosIn(Schema):
    permisos: list[int]


class UsuarioIn(Schema):
    username: str
    nombre_completo: str
    rol: str = "CAJERO"
    email: str = ""
    telefono: str = ""
    password: str | None = None
    is_active: bool = True
    permisos: list[int] | None = None


class UsuarioUpdateIn(Schema):
    username: str | None = None
    nombre_completo: str | None = None
    rol: str | None = None
    email: str | None = None
    telefono: str | None = None
    password: str | None = None
    is_active: bool | None = None
    permisos: list[int] | None = None


class UsuarioAdminOut(Schema):
    id: int
    username: str
    nombre_completo: str
    rol: str
    email: str
    telefono: str
    is_active: bool
    last_login: str | None
    es_admin: bool
    permisos: list[str]
    permisos_ids: list[int]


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


def user_admin_payload(user):
    permisos = permisos_de(user)
    return {
        "id": user.id,
        "username": user.username,
        "nombre_completo": user.nombre_completo or user.username,
        "rol": getattr(user, "rol", "CAJERO"),
        "email": user.email or "",
        "telefono": user.telefono or "",
        "is_active": user.is_active,
        "last_login": user.last_login.isoformat() if user.last_login else None,
        "es_admin": bool(getattr(user, "es_admin", False)),
        "permisos": [f"{p.modulo}:{p.accion}" for p in permisos],
        "permisos_ids": [p.id for p in permisos],
    }


def _validar_rol(rol: str):
    if rol not in Empleado.Roles.values:
        raise HttpError(400, f"Rol inválido. Valores permitidos: {', '.join(Empleado.Roles.values)}.")


def _aplicar_permisos(usuario: Empleado, ids: list[int] | None, concedido_por: Empleado):
    if ids is None:
        return
    permisos = []
    for pid in ids:
        permiso = Permiso.objects.filter(pk=pid).first()
        if permiso is None:
            raise HttpError(404, f"Permiso {pid} no encontrado.")
        permisos.append(permiso)
    UsuarioPermiso.objects.filter(usuario=usuario).delete()
    for permiso in permisos:
        UsuarioPermiso.objects.create(usuario=usuario, permiso=permiso, concedido_por=concedido_por)


def _proteger_ultimo_admin(target: Empleado, *, nuevo_rol: str | None = None, nuevo_activo: bool | None = None):
    sera_rol = nuevo_rol if nuevo_rol is not None else target.rol
    sera_activo = nuevo_activo if nuevo_activo is not None else target.is_active
    era_admin = getattr(target, "es_admin", False)
    if not era_admin or (sera_rol == Empleado.Roles.ADMIN and sera_activo):
        return
    otros = (
        Empleado.objects.filter(Q(rol=Empleado.Roles.ADMIN) | Q(is_superuser=True), is_active=True)
        .exclude(pk=target.pk)
    )
    if not otros.exists():
        raise HttpError(400, "No se puede desactivar o quitar el rol al último administrador activo.")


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
    require_auth(request)
    return user_payload(request.user)


@router.get("/permisos", response=list[PermisoOut])
def listar_permisos(request):
    require_permiso(request, Modulo.USUARIOS, Accion.VER)
    return [{"id": p.id, "modulo": p.modulo, "accion": p.accion} for p in Permiso.objects.all()]


@router.post("/permisos")
def crear_permiso(request, payload: PermisoCrearIn):
    require_permiso(request, Modulo.USUARIOS, Accion.EDITAR)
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


@router.get("/usuarios", response=list[UsuarioAdminOut])
def listar_usuarios(request, q: str = "", rol: str = "", activo: bool | None = None):
    require_permiso(request, Modulo.USUARIOS, Accion.VER)
    qs = Empleado.objects.all().order_by("nombre_completo", "username")
    if q:
        qs = qs.filter(Q(username__icontains=q) | Q(nombre_completo__icontains=q))
    if rol:
        qs = qs.filter(rol=rol)
    if activo is not None:
        qs = qs.filter(is_active=activo)
    return [user_admin_payload(u) for u in qs]


@router.post("/usuarios", response=UsuarioAdminOut)
def crear_usuario(request, payload: UsuarioIn):
    require_permiso(request, Modulo.USUARIOS, Accion.CREAR)
    username = payload.username.strip()
    if not username:
        raise HttpError(400, "El nombre de usuario es obligatorio.")
    if Empleado.objects.filter(username__iexact=username).exists():
        raise HttpError(409, "Ese nombre de usuario ya existe.")
    if not payload.password:
        raise HttpError(400, "La contraseña es obligatoria.")
    _validar_rol(payload.rol)

    user = Empleado(
        username=username,
        nombre_completo=payload.nombre_completo.strip() or username,
        rol=payload.rol,
        email=payload.email or "",
        telefono=payload.telefono or "",
        is_active=payload.is_active,
    )
    user.set_password(payload.password)
    user.save()
    _aplicar_permisos(user, payload.permisos, request.user)
    registrar_evento_auditoria(
        request.user, "crear_usuario", {"username": user.username, "rol": user.rol}
    )
    return user_admin_payload(user)


@router.get("/usuarios/{id}", response=UsuarioAdminOut)
def obtener_usuario(request, id: int):
    require_permiso(request, Modulo.USUARIOS, Accion.VER)
    target = Empleado.objects.filter(pk=id).first()
    if target is None:
        raise HttpError(404, "Usuario no encontrado.")
    return user_admin_payload(target)


@router.put("/usuarios/{id}", response=UsuarioAdminOut)
def actualizar_usuario(request, id: int, payload: UsuarioUpdateIn):
    require_permiso(request, Modulo.USUARIOS, Accion.EDITAR)
    target = Empleado.objects.filter(pk=id).first()
    if target is None:
        raise HttpError(404, "Usuario no encontrado.")

    datos = payload.model_dump(exclude_unset=True)
    username = (datos.get("username") or target.username).strip()
    if not username:
        raise HttpError(400, "El nombre de usuario es obligatorio.")
    if Empleado.objects.filter(username__iexact=username).exclude(pk=target.pk).exists():
        raise HttpError(409, "Ese nombre de usuario ya existe.")

    nuevo_rol = datos.get("rol", target.rol)
    _validar_rol(nuevo_rol)
    nuevo_activo = datos.get("is_active", target.is_active)
    if target == request.user and not nuevo_activo:
        raise HttpError(400, "No puedes desactivar tu propia cuenta.")
    _proteger_ultimo_admin(target, nuevo_rol=nuevo_rol, nuevo_activo=nuevo_activo)

    target.username = username
    target.nombre_completo = (datos.get("nombre_completo") or target.nombre_completo or username).strip()
    target.rol = nuevo_rol
    target.email = datos.get("email", target.email or "") or ""
    target.telefono = datos.get("telefono", target.telefono or "") or ""
    target.is_active = nuevo_activo
    if datos.get("password"):
        target.set_password(datos["password"])
    target.save()
    if "permisos" in datos:
        _aplicar_permisos(target, datos["permisos"], request.user)
    registrar_evento_auditoria(
        request.user, "actualizar_usuario", {"username": target.username, "rol": target.rol, "activo": target.is_active}
    )
    return user_admin_payload(target)


@router.delete("/usuarios/{id}")
def eliminar_usuario(request, id: int):
    require_permiso(request, Modulo.USUARIOS, Accion.ELIMINAR)
    target = Empleado.objects.filter(pk=id).first()
    if target is None:
        raise HttpError(404, "Usuario no encontrado.")
    if target == request.user:
        raise HttpError(400, "No puedes desactivar tu propia cuenta.")
    _proteger_ultimo_admin(target, nuevo_activo=False)
    target.is_active = False
    target.save(update_fields=["is_active"])
    registrar_evento_auditoria(
        request.user, "desactivar_usuario", {"username": target.username}
    )
    return {"ok": True, "id": target.id, "is_active": False}


@router.get("/usuarios/{id}/permisos", response=list[PermisoOut])
def permisos_de_usuario(request, id: int):
    target = Empleado.objects.filter(pk=id).first()
    if target is None:
        raise HttpError(404, "Usuario no encontrado.")
    if target != request.user:
        require_permiso(request, Modulo.USUARIOS, Accion.VER)
    else:
        require_auth(request)
    perms = permisos_de(target)
    return [{"id": p.id, "modulo": p.modulo, "accion": p.accion} for p in perms]


@router.put("/usuarios/{id}/permisos")
def asignar_permisos(request, id: int, payload: AsignarPermisosIn):
    require_permiso(request, Modulo.USUARIOS, Accion.EDITAR)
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
