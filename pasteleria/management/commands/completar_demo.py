from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from pasteleria.encargos import registrar_encargo
from pasteleria.models import Producto


class Command(BaseCommand):
    help = "Completa los dos clientes de demostración en una base ya migrada."

    @transaction.atomic
    def handle(self, *args, **options):
        usuarios = get_user_model().objects
        for numero in (1, 2):
            nombre = f"cliente{numero}"
            correo = f"{nombre}@example.org"
            cuenta = usuarios.filter(username=nombre).first()
            if cuenta:
                if (cuenta.email != correo or cuenta.is_staff or cuenta.is_superuser
                        or not cuenta.is_active or not cuenta.check_password("Inacap.2026")):
                    raise CommandError(f"Revisa la cuenta existente {nombre} antes de continuar.")
            else:
                if usuarios.filter(email__iexact=correo).exists():
                    raise CommandError(f"El correo de {nombre} ya está ocupado.")
                cuenta = usuarios.create_user(
                    username=nombre, first_name=f"Cliente {numero}",
                    email=correo, password="Inacap.2026",
                )
            for indice in range(cuenta.encargos.count(), 2):
                producto = Producto.objects.filter(
                    disponible=True, stock__gt=0,
                ).order_by("-stock", "pk").first()
                if producto is None:
                    raise CommandError("Falta stock para completar los pedidos de prueba.")
                registrar_encargo(
                    usuario=cuenta, producto=producto,
                    fecha_retiro=timezone.localdate() + timedelta(days=indice + 1),
                    cantidad=1,
                )
            self.stdout.write(f"{nombre}: {cuenta.encargos.count()} encargos")
