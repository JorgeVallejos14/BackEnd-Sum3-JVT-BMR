from django.conf import settings
from django.contrib.auth.hashers import make_password
from django.db import migrations, models


def asignar_encargos_antiguos(apps, schema_editor):
    base = schema_editor.connection.alias
    encargos = apps.get_model("pasteleria", "Encargo").objects.using(base)
    pendientes = encargos.filter(usuario__isnull=True)
    if not pendientes.exists():
        return

    usuarios = apps.get_model(settings.AUTH_USER_MODEL).objects.using(base)
    nombre = "historico_sumativa3"
    sufijo = 1
    while usuarios.filter(username=nombre).exists():
        sufijo += 1
        nombre = f"historico_sumativa3_{sufijo}"
    cuenta = usuarios.create(
        username=nombre, first_name="Encargos históricos",
        is_active=False, password=make_password(None),
    )
    pendientes.update(usuario_id=cuenta.pk)


class Migration(migrations.Migration):
    dependencies = [
        ("pasteleria", "0002_correo_unico"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField(
            model_name="encargo", name="usuario",
            field=models.ForeignKey(to=settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
                                    related_name="encargos", null=True),
        ),
        migrations.RunPython(asignar_encargos_antiguos, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="encargo", name="usuario",
            field=models.ForeignKey(to=settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
                                    related_name="encargos"),
        ),
    ]
