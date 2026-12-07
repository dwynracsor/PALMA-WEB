from django.contrib.auth.hashers import make_password, check_password
from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils import timezone


class Empleado(AbstractUser):
    class Roles(models.TextChoices):
        ADMIN = "ADMIN", "Administrador"
        CAJERO = "CAJERO", "Cajero"

    nombre_completo = models.CharField(max_length=150)
    rol = models.CharField(max_length=20, choices=Roles.choices, default=Roles.CAJERO)
    telefono = models.CharField(max_length=20, blank=True, default="")

    # PIN para autorizaciones rápidas (Q48) - almacenado como hash
    pin_hash = models.CharField(max_length=128, blank=True, default="")

    # Control de intentos fallidos (Q51, Q48)
    failed_login_attempts = models.PositiveSmallIntegerField(default=0)
    locked_until = models.DateTimeField(null=True, blank=True)

    # Configuración de sesión (Q51)
    session_timeout_minutes = models.PositiveSmallIntegerField(default=30)

    def save(self, *args, **kwargs):
        if not self.nombre_completo:
            self.nombre_completo = (f"{self.first_name} {self.last_name}").strip() or self.username
        super().save(*args, **kwargs)

    @property
    def es_admin(self):
        return self.rol == self.Roles.ADMIN or self.is_superuser

    # PIN methods (Q48)
    def set_pin(self, pin: str) -> None:
        self.pin_hash = make_password(pin)

    def check_pin(self, pin: str) -> bool:
        if not self.pin_hash:
            return False
        return check_password(pin, self.pin_hash)

    # Failed attempts (Q51, Q48)
    def is_locked(self) -> bool:
        if self.locked_until and self.locked_until > timezone.now():
            return True
        if self.locked_until and self.locked_until <= timezone.now():
            # Auto-unlock
            self.failed_login_attempts = 0
            self.locked_until = None
            self.save(update_fields=["failed_login_attempts", "locked_until"])
            return False
        return False

    def record_failed_attempt(self) -> None:
        self.failed_login_attempts += 1
        if self.failed_login_attempts >= 5:
            self.locked_until = timezone.now() + timezone.timedelta(minutes=15)
        self.save(update_fields=["failed_login_attempts", "locked_until"])

    def reset_failed_attempts(self) -> None:
        self.failed_login_attempts = 0
        self.locked_until = None
        self.save(update_fields=["failed_login_attempts", "locked_until"])

    def __str__(self):
        return self.nombre_completo or self.username


class Modulo(models.TextChoices):
    VENTAS = "VENTAS", "Ventas/POS"
    PEDIDOS = "PEDIDOS", "Pedidos digitales"
    PRODUCTOS = "PRODUCTOS", "Productos y precios"
    INVENTARIO = "INVENTARIO", "Inventario"
    COMPRAS = "COMPRAS", "Compras/proveedores"
    MERMAS = "MERMAS", "Mermas"
    CAJA = "CAJA", "Caja (apertura/cierre/retiros)"
    REPORTES = "REPORTES", "Reportes"
    PROMOCIONES = "PROMOCIONES", "Promociones"
    CONFIGURACION = "CONFIGURACION", "Configuración"
    USUARIOS = "USUARIOS", "Usuarios/permisos"


class Accion(models.TextChoices):
    VER = "VER", "Ver"
    CREAR = "CREAR", "Crear"
    EDITAR = "EDITAR", "Editar"
    ELIMINAR = "ELIMINAR", "Eliminar"
    AUTORIZAR = "AUTORIZAR", "Autorizar operaciones sensibles"


class Permiso(models.Model):
    """Permiso granular por módulo y acción (Q52)."""
    modulo = models.CharField(max_length=20, choices=Modulo.choices)
    accion = models.CharField(max_length=20, choices=Accion.choices)

    class Meta:
        unique_together = ("modulo", "accion")
        ordering = ["modulo", "accion"]

    def __str__(self):
        return f"{self.modulo}:{self.accion}"


class UsuarioPermiso(models.Model):
    """Asignación de permisos a cada usuario (Q52)."""
    usuario = models.ForeignKey(Empleado, on_delete=models.CASCADE, related_name="permisos_asignados")
    permiso = models.ForeignKey(Permiso, on_delete=models.CASCADE, related_name="usuarios")
    concedido_por = models.ForeignKey(Empleado, on_delete=models.PROTECT, related_name="permisos_concedidos")
    fecha_asignacion = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ("usuario", "permiso")

    def __str__(self):
        return f"{self.usuario} -> {self.permiso}"


class AutorizacionSensible(models.Model):
    """Auditoría de autorizaciones para operaciones sensibles (Q47)."""
    class TipoOperacion(models.TextChoices):
        ANULACION_VENTA = "ANULACION_VENTA", "Anulación de venta"
        DEVOLUCION_DINERO = "DEVOLUCION_DINERO", "Devolución de dinero"
        AJUSTE_INVENTARIO = "AJUSTE_INVENTARIO", "Ajuste de inventario"
        APROBACION_MERMA = "APROBACION_MERMA", "Aprobación de merma"
        MODIFICACION_PRECIO = "MODIFICACION_PRECIO", "Modificación de precio"
        DESCUENTO_ESPECIAL = "DESCUENTO_ESPECIAL", "Descuento especial"
        RETIRO_CAJA = "RETIRO_CAJA", "Retiro de caja"

    class Resultado(models.TextChoices):
        APROBADA = "APROBADA", "Aprobada"
        RECHAZADA = "RECHAZADA", "Rechazada"
        EJECUTADA = "EJECUTADA", "Ejecutada"
        FALLIDA = "FALLIDA", "Fallida (credenciales incorrectas)"

    solicitante = models.ForeignKey(Empleado, on_delete=models.PROTECT, related_name="autorizaciones_solicitadas")
    autorizador = models.ForeignKey(
        Empleado, on_delete=models.PROTECT, null=True, blank=True, related_name="autorizaciones_otorgadas"
    )
    tipo_operacion = models.CharField(max_length=30, choices=TipoOperacion.choices)
    detalle = models.TextField()
    valor = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    motivo = models.CharField(max_length=255, blank=True, default="")
    resultado = models.CharField(max_length=15, choices=Resultado.choices)
    referencia_id = models.CharField(max_length=50, blank=True, default="")  # ID del documento afectado
    fecha_hora = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-fecha_hora"]
        indexes = [
            models.Index(fields=["solicitante", "fecha_hora"]),
            models.Index(fields=["autorizador", "fecha_hora"]),
            models.Index(fields=["tipo_operacion", "fecha_hora"]),
        ]

    def __str__(self):
        return f"{self.tipo_operacion} - {self.resultado} - {self.solicitante}"


class AuditoriaEvento(models.Model):
    """Auditoría general de eventos relevantes (Q47, Q52)."""
    usuario = models.ForeignKey(Empleado, on_delete=models.PROTECT, related_name="eventos_auditoria")
    accion = models.CharField(max_length=50)
    descripcion = models.TextField(blank=True, default="")
    metadata = models.JSONField(default=dict, blank=True)
    fecha_hora = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-fecha_hora"]
        indexes = [
            models.Index(fields=["usuario", "fecha_hora"]),
            models.Index(fields=["accion", "fecha_hora"]),
        ]

    def __str__(self):
        return f"{self.usuario} - {self.accion} - {self.fecha_hora}"