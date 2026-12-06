from secrets import token_urlsafe

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from .models import Encargo, Linea, Producto


class CuentasTests(TestCase):
    def setUp(self):
        clave = token_urlsafe(20)
        self.datos = dict(username="amapola", first_name="Florencia",
                          email="Flor@Example.org", password1=clave, password2=clave)

    def test_registro_y_sesion_desde_el_menu(self):
        self.client = Client(enforce_csrf_checks=True)
        def enviar(ruta, datos):
            token = self.client.cookies["csrftoken"].value
            return self.client.post(reverse(ruta), {**datos, "csrfmiddlewaretoken": token})

        pagina = self.client.get(reverse("registro"))
        self.assertContains(pagina, "Iniciar sesión")
        self.assertContains(pagina, "Registrarse")
        self.assertNotContains(pagina, "Cerrar sesión")
        self.assertEqual(self.client.post(reverse("registro"), self.datos).status_code, 403)
        self.assertRedirects(enviar("registro", self.datos), reverse("login"))
        usuario = get_user_model().objects.get(username="amapola")
        self.assertTrue(usuario.check_password(self.datos["password1"]))
        self.assertNotEqual(usuario.password, self.datos["password1"])
        self.assertRedirects(enviar("login", dict(username="amapola", password=self.datos["password1"])), reverse("catalogo"))
        menu = self.client.get(reverse("catalogo"))
        self.assertContains(menu, "Florencia")
        self.assertContains(menu, "Cerrar sesión")
        self.assertNotContains(menu, "Registrarse")
        self.assertNotContains(menu, "Iniciar sesión")
        self.assertEqual(self.client.get(reverse("logout")).status_code, 405)
        self.assertEqual(self.client.post(reverse("logout")).status_code, 403)
        self.assertRedirects(enviar("logout", {}), reverse("catalogo"))
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_correo_duplicado(self):
        usuarios = get_user_model().objects
        usuarios.create(username="previo", email="FLOR@example.org")
        pagina = self.client.post(reverse("registro"), self.datos)
        self.assertIn("email", pagina.context["form"].errors)
        with self.assertRaises(IntegrityError), transaction.atomic():
            usuarios.create(username="otra", email="flor@EXAMPLE.org")

    def test_campos_y_contrasenas_invalidos(self):
        for cambios, campo in [
            ({"email": ""}, "email"), ({"first_name": ""}, "first_name"),
            ({"password2": "distinta"}, "password2"),
            ({"password1": "123", "password2": "123"}, "password2"),
        ]:
            with self.subTest(campo=campo, cambios=cambios):
                pagina = self.client.post(reverse("registro"), {**self.datos, **cambios})
                self.assertIn(campo, pagina.context["form"].errors)
        self.assertFalse(get_user_model().objects.exists())

    def test_catalogo_detalle_y_encargo_publicos(self):
        producto = Producto.objects.create(nombre="Mil hojas", precio=2800, stock=2,
                                            linea=Linea.objects.create(nombre="Tortas"))
        detalle = reverse("detalle_producto", args=[producto.pk])
        self.assertContains(self.client.get(reverse("catalogo")), producto.nombre)
        self.assertContains(self.client.get(detalle), "Realizar encargo")
        pagina = self.client.post(reverse("crear_encargo", args=[producto.pk]), {
            "nombre_comprador": "Ana", "correo": "ana@example.org",
            "fecha_retiro": timezone.localdate(), "cantidad": 2,
        }, follow=True)
        encargo = Encargo.objects.get()
        self.assertRedirects(pagina, reverse("comprobante", args=[encargo.codigo]))
        self.assertContains(pagina, str(encargo.codigo))
        producto.refresh_from_db()
        self.assertEqual(producto.stock, 0)
        self.assertContains(self.client.get(detalle), "Agotado por hoy")
