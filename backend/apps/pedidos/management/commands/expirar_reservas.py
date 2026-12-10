from django.core.management.base import BaseCommand

from backend.apps.pedidos.services import expirar_reservas


class Command(BaseCommand):
    help = "Marca como vencidas las reservas de pedidos expiradas y libera la disponibilidad."

    def handle(self, *args, **options):
        afectadas = expirar_reservas()
        self.stdout.write(self.style.SUCCESS(f"Reservas vencidas procesadas: {afectadas}"))
