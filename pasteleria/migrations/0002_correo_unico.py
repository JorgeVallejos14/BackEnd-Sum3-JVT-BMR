from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("auth", "0012_alter_user_first_name_max_length"),
        ("pasteleria", "0001_initial"),
    ]

    operations = [
        # Las cuentas anteriores pueden tener el correo vacío.
        migrations.RunSQL(
            "CREATE UNIQUE INDEX auth_user_correo_unico "
            "ON auth_user (LOWER(email)) WHERE email <> ''",
            "DROP INDEX auth_user_correo_unico",
        ),
    ]
