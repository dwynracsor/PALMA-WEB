from decimal import Decimal

from django.core.management.base import BaseCommand

from backend.apps.inventario.services import obtener_o_crear_inventario
from backend.apps.productos.models import Categoria, Producto, Proveedor
from backend.apps.usuarios.models import Accion, Empleado, Modulo, Permiso, UsuarioPermiso
from backend.apps.ventas.models import Cliente


class Command(BaseCommand):
    help = "Carga datos iniciales para PALMA (roles/usuarios, categorías, proveedor, productos demo)."

    def handle(self, *args, **options):
        admin, _ = Empleado.objects.get_or_create(
            username="admin",
            defaults={
                "nombre_completo": "Administrador Palma",
                "rol": Empleado.Roles.ADMIN,
                "is_staff": True,
                "is_superuser": True,
            },
        )
        admin.set_password("admin123")
        admin.rol = Empleado.Roles.ADMIN
        admin.is_staff = True
        admin.is_superuser = True
        admin.nombre_completo = "Administrador Palma"
        admin.save()

        cajero, _ = Empleado.objects.get_or_create(
            username="cajero",
            defaults={"nombre_completo": "Cajero Palma", "rol": Empleado.Roles.CAJERO},
        )
        cajero.set_password("cajero123")
        cajero.rol = Empleado.Roles.CAJERO
        cajero.nombre_completo = "Cajero Palma"
        cajero.save()

        # Catálogo completo de permisos granulares (módulo × acción).
        permisos = {}
        for modulo in Modulo.values:
            for accion in Accion.values:
                permiso, _ = Permiso.objects.get_or_create(modulo=modulo, accion=accion)
                permisos[(modulo, accion)] = permiso

        # Permisos mínimos del cajero para operar el POS sin privilegios sensibles.
        permisos_cajero = [
            (Modulo.VENTAS, Accion.VER),
            (Modulo.VENTAS, Accion.CREAR),
            (Modulo.VENTAS, Accion.EDITAR),
            (Modulo.CAJA, Accion.VER),
            (Modulo.CAJA, Accion.CREAR),
            (Modulo.PRODUCTOS, Accion.VER),
            (Modulo.INVENTARIO, Accion.VER),
            (Modulo.COMPRAS, Accion.VER),
            (Modulo.MERMAS, Accion.VER),
            (Modulo.MERMAS, Accion.CREAR),
            (Modulo.PEDIDOS, Accion.VER),
            (Modulo.PEDIDOS, Accion.EDITAR),
        ]
        for clave in permisos_cajero:
            UsuarioPermiso.objects.get_or_create(
                usuario=cajero,
                permiso=permisos[clave],
                defaults={"concedido_por": admin},
            )

        Cliente.objects.get_or_create(nombre_cliente="Consumidor final", documento_identidad=None)

        categorias = ["Frutas", "Verduras", "Hortalizas", "Tubérculos", "Otros"]
        cat_objs = {}
        for nombre in categorias:
            cat_objs[nombre], _ = Categoria.objects.get_or_create(nombre_categoria=nombre)

        proveedor, _ = Proveedor.objects.get_or_create(
            nombre_empresa="Proveedor General Fruver",
            defaults={"nit": "900000000-1", "telefono": "3000000000", "ciudad": "Bogotá"},
        )

        productos = [
            # PESO (precio por KG, stock en gramos)
            dict(sku="FRU-001", nombre="Tomate chonto", cat="Verduras", tipo="PESO", unidad="KG", precio=3500, stock_g=25000, minimo_g=5000),
            dict(sku="FRU-002", nombre="Cebolla cabezona", cat="Verduras", tipo="PESO", unidad="KG", precio=4200, stock_g=20000, minimo_g=4000),
            dict(sku="FRU-003", nombre="Papa pastusa", cat="Tubérculos", tipo="PESO", unidad="KG", precio=2800, stock_g=50000, minimo_g=10000),
            dict(sku="FRU-004", nombre="Banano", cat="Frutas", tipo="PESO", unidad="KG", precio=3200, stock_g=30000, minimo_g=5000),
            dict(sku="FRU-005", nombre="Manzana", cat="Frutas", tipo="PESO", unidad="KG", precio=7800, stock_g=15000, minimo_g=3000),
            # UNIDAD (pre-empacado)
            dict(sku="EMP-001", nombre="Arroz 400g", cat="Otros", tipo="UNIDAD", unidad="UND", precio=3200, stock_und=30, minimo_und=5, neto_g=400),
            dict(sku="EMP-002", nombre="Aceite 500ml", cat="Otros", tipo="UNIDAD", unidad="UND", precio=8500, stock_und=20, minimo_und=4, neto_g=None),
        ]

        for p in productos:
            prod, _ = Producto.objects.update_or_create(
                sku_codigo_barras=p["sku"],
                defaults={
                    "nombre_producto": p["nombre"],
                    "categoria": cat_objs[p["cat"]],
                    "proveedor_principal": proveedor,
                    "tipo_venta": p["tipo"],
                    "unidad_medida": p["unidad"],
                    "precio_venta": Decimal(str(p["precio"])),
                    "contenido_neto_g": Decimal(str(p["neto_g"])) if p.get("neto_g") else None,
                    "stock_minimo": Decimal(str(p.get("minimo_g", p.get("minimo_und", 0)))),
                    "activo": True,
                },
            )
            inv = obtener_o_crear_inventario(prod)
            stock = Decimal(str(p.get("stock_g", p.get("stock_und", 0))))
            if inv.stock_actual == 0 and stock > 0:
                inv.stock_actual = stock
                inv.save(update_fields=["stock_actual", "actualizado_en"])

        self.stdout.write(self.style.SUCCESS("Seed PALMA cargado. Usuarios: admin/admin123, cajero/cajero123"))
