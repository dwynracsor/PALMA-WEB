from ninja.errors import HttpError

from backend.apps.usuarios.services import usuario_tiene_permiso


def require_auth(request):
    if not getattr(request.user, "is_authenticated", False):
        raise HttpError(401, "No autenticado.")


def require_permiso(request, modulo: str, accion: str):
    """Valida autenticación y permiso granular. Admin/superusuario siempre pasa."""
    require_auth(request)
    if not usuario_tiene_permiso(request.user, modulo, accion):
        raise HttpError(403, f"Permiso denegado: se requiere {modulo}:{accion}.")
