from datetime import timedelta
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


class EncargosTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.clave = token_urlsafe(20)
        cls.usuario = get_user_model().objects.create_user(
            username="amapola", first_name="Florencia", email="flor@example.org",
            password=cls.clave,
        )
        cls.producto = Producto.objects.create(
            nombre="Mil hojas", precio=2800, stock=2,
            linea=Linea.objects.create(nombre="Tortas"),
        )

    def setUp(self):
        self.detalle = reverse("detalle_producto", args=[self.producto.pk])
        self.compra = reverse("crear_encargo", args=[self.producto.pk])
        self.datos = {"fecha_retiro": timezone.localdate(), "cantidad": 2}

    def test_visitante_vuelve_al_producto_sin_confirmar_compra(self):
        self.assertContains(self.client.get(reverse("catalogo")), self.producto.nombre)
        detalle = self.client.get(self.detalle)
        self.assertContains(detalle, self.compra)
        self.assertNotContains(detalle, 'name="cantidad"')
        inicio = reverse("login") + "?next=" + self.detalle
        self.assertRedirects(self.client.get(self.compra), inicio)
        self.assertRedirects(self.client.post(self.compra, self.datos), inicio)
        pagina = self.client.get(inicio)
        self.assertContains(pagina, f'name="next" value="{self.detalle}"')
        respuesta = self.client.post(inicio, {
            "username": self.usuario.username, "password": self.clave,
            "next": pagina.context["next"],
        }, follow=True)
        self.assertRedirects(respuesta, self.detalle)
        self.assertEqual(list(respuesta.context["form"].fields), ["fecha_retiro", "cantidad"])
        self.assertFalse(Encargo.objects.exists())
        self.producto.refresh_from_db()
        self.assertEqual(self.producto.stock, 2)

    def test_compra_comprobante_y_listado_admin(self):
        otra = get_user_model().objects.create_superuser(username="personal")
        self.client.force_login(self.usuario)
        pagina = self.client.post(self.compra, {
            **self.datos, "usuario": otra.pk, "nombre_comprador": "Falso",
            "correo": "falso@example.org",
        }, follow=True)
        encargo = Encargo.objects.get()
        self.assertEqual(encargo.usuario, self.usuario)
        self.assertEqual(encargo.nombre_comprador, self.usuario.first_name)
        self.assertEqual(encargo.correo, self.usuario.email)
        comprobante = reverse("comprobante", args=[encargo.codigo])
        self.assertRedirects(pagina, comprobante)
        for dato in (str(encargo.codigo), "Florencia", "flor@example.org", "Mil hojas", "$5.600"):
            self.assertContains(self.client.get(comprobante), dato)
        self.assertEqual(Encargo.objects.count(), 1)
        self.producto.refresh_from_db()
        self.assertEqual(self.producto.stock, 0)
        self.assertContains(self.client.get(self.detalle), "Agotado por hoy")
        self.client.force_login(otra)
        lista = self.client.get(reverse("admin:pasteleria_encargo_changelist"))
        self.assertContains(lista, "amapola")

    def test_nombre_alternativo(self):
        self.usuario.first_name = ""
        self.usuario.save(update_fields=["first_name"])
        self.client.force_login(self.usuario)
        self.client.post(self.compra, self.datos)
        self.assertEqual(Encargo.objects.get().nombre_comprador, "amapola")

    def test_rechaza_cantidades_fechas_y_productos_invalidos(self):
        self.client.force_login(self.usuario)
        for cantidad, dias, stock, disponible, campo in [
            (0, 0, 2, True, "cantidad"), (4, 0, 5, True, "cantidad"),
            (1, -1, 2, True, "fecha_retiro"), (3, 0, 2, True, "cantidad"),
            (1, 0, 0, True, "cantidad"), (1, 0, 2, False, None),
        ]:
            with self.subTest(cantidad=cantidad, dias=dias, stock=stock, disponible=disponible):
                Producto.objects.filter(pk=self.producto.pk).update(stock=stock, disponible=disponible)
                pagina = self.client.post(self.compra, {
                    "fecha_retiro": timezone.localdate() + timedelta(days=dias),
                    "cantidad": cantidad,
                })
                if campo:
                    self.assertIn(campo, pagina.context["form"].errors)
                else:
                    self.assertEqual(pagina.status_code, 404)
                self.producto.refresh_from_db()
                self.assertEqual(self.producto.stock, stock)
                self.assertFalse(Encargo.objects.exists())

class PrivacidadEncargosTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.clave = token_urlsafe(20)
        cls.clientes = [
            get_user_model().objects.create_user(username=nombre, password=cls.clave)
            for nombre in ("cliente1", "cliente2")
        ]
        producto = Producto.objects.create(nombre="Torta de nuez", precio=3500,
                                           linea=Linea.objects.create(nombre="Tortas"))
        for cliente in cls.clientes:
            for cantidad in (1, 2):
                Encargo.objects.create(usuario=cliente, producto=producto, cantidad=cantidad,
                                       nombre_comprador=cliente.username, correo=f"{cliente}@example.org",
                                       fecha_retiro=timezone.localdate())

    def test_login_y_menu(self):
        ruta = reverse("mis_encargos")
        self.assertNotContains(self.client.get(reverse("catalogo")), "Mis encargos")
        inicio = reverse("login") + "?next=" + ruta
        self.assertRedirects(self.client.get(ruta), inicio)
        pagina = self.client.post(inicio, {"username": "cliente1", "password": self.clave}, follow=True)
        self.assertRedirects(pagina, ruta)
        self.assertContains(self.client.get(reverse("catalogo")), "Mis encargos")

    def test_listas_y_comprobantes_por_cuenta(self):
        for cliente in self.clientes:
            self.client.force_login(cliente)
            pagina = self.client.get(reverse("mis_encargos"))
            filas = pagina.content.decode()
            propios = list(cliente.encargos.order_by("-pk"))
            self.assertLess(filas.index(str(propios[0].codigo)), filas.index(str(propios[1].codigo)))
            for encargo in propios:
                enlace = reverse("comprobante", args=[encargo.codigo])
                self.assertContains(pagina, enlace)
                self.assertContains(pagina, encargo.producto.nombre)
                self.assertContains(pagina, f"<td>{encargo.cantidad}</td>", html=True)
                self.assertContains(pagina, encargo.fecha_retiro.strftime("%d/%m/%Y"))
                self.assertContains(pagina, "$7.000 CLP" if encargo.cantidad == 2 else "$3.500 CLP")
                self.assertContains(self.client.get(enlace), str(encargo.codigo))
            for ajeno in Encargo.objects.exclude(usuario=cliente):
                self.assertNotContains(pagina, str(ajeno.codigo))
                respuesta = self.client.get(reverse("comprobante", args=[ajeno.codigo]))
                self.assertEqual(respuesta.status_code, 404)
                self.assertNotIn(ajeno.correo.encode(), respuesta.content)

    def test_comprobante_privado_y_codigo_inexistente(self):
        pedido = Encargo.objects.first()
        ruta = reverse("comprobante", args=[pedido.codigo])
        self.assertRedirects(self.client.get(ruta), reverse("login") + "?next=" + ruta)
        self.client.force_login(pedido.usuario)
        inexistente = reverse("comprobante", args=["00000000-0000-0000-0000-000000000000"])
        self.assertEqual(self.client.get(inexistente).status_code, 404)

    def test_lista_vacia(self):
        self.client.force_login(get_user_model().objects.create_user(username="nuevo"))
        self.assertContains(self.client.get(reverse("mis_encargos")), "Todavía no tienes encargos realizados")
