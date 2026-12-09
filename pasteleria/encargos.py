from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import F
from django.utils import timezone

from .models import Encargo, Producto


def validar_fecha_retiro(fecha):
    if fecha < timezone.localdate():
        raise ValidationError("La fecha de retiro no puede ser anterior a hoy.")


@transaction.atomic
def registrar_encargo(usuario, producto, fecha_retiro, cantidad):
    # La base comprueba el stock y lo descuenta en una sola escritura.
    actualizados = Producto.objects.filter(
        pk=producto.pk, disponible=True, stock__gte=cantidad,
    ).update(stock=F("stock") - cantidad)
    if not actualizados:
        stock = Producto.objects.filter(pk=producto.pk, disponible=True).values_list("stock", flat=True).first()
        if stock is None:
            raise ValidationError("El producto no está disponible.")
        raise ValidationError(f"Solo quedan {stock} unidades disponibles.")

    return Encargo.objects.create(
        usuario=usuario, producto=producto, fecha_retiro=fecha_retiro, cantidad=cantidad,
        nombre_comprador=usuario.first_name.strip() or usuario.get_username(),
        correo=usuario.email,
    )
