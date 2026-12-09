from backend.apps.usuarios.models import AuditoriaEvento, Empleado, Permiso, UsuarioPermiso


def usuario_tiene_permiso(usuario, modulo: str, accion: str) -> bool:
    """Chequeo de permiso por módulo/acción (Q52). Admin/superusuario tiene todos."""
    if usuario is None or not getattr(usuario, "is_authenticated", False):
        return False
    if getattr(usuario, "es_admin", False) or usuario.is_superuser:
        return True
    return UsuarioPermiso.objects.filter(
        usuario=usuario, permiso__modulo=modulo, permiso__accion=accion
    ).exists()


def permisos_de(usuario) -> list[Permiso]:
    """Permisos efectivos de un usuario (todos si es admin/superusuario)."""
    if usuario is not None and (getattr(usuario, "es_admin", False) or usuario.is_superuser):
        return list(Permiso.objects.all())
    if usuario is None or not getattr(usuario, "is_authenticated", False):
        return []
    return [
        asignacion.permiso
        for asignacion in UsuarioPermiso.objects.filter(usuario=usuario).select_related("permiso")
    ]


def registrar_evento_auditoria(usuario, accion: str, metadata: dict | None = None) -> None:
    """Registra un evento de auditoría (Q47/Q52)."""
    AuditoriaEvento.objects.create(usuario=usuario, accion=accion, metadata=metadata or {})


def login_usuario(username: str, password: str):
    """Autenticación manual con control de intentos fallidos (Q51) y bloqueo (5 intentos / 15 min)."""
    user = Empleado.objects.filter(username=username.strip()).first()
    if user is None:
        return None
    if user.check_password(password):
        user.reset_failed_attempts()
        return user
    if not user.is_locked():
        user.record_failed_attempt()
    return None
