from datetime import timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.db import IntegrityError
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import AccessToken

from pasteleria.models import Encargo, Linea, Producto


class ApiEncargosTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.uno = get_user_model().objects.create_user(
            username="cliente1", first_name="Ana", email="ana@example.org",
        )
        cls.dos = get_user_model().objects.create_user(username="cliente2")
        cls.producto = Producto.objects.create(
            linea=Linea.objects.create(nombre="Tortas"), nombre="Chocolate", precio=3500, stock=6,
        )

    def setUp(self):
        self.lista = reverse("api_encargos")
        self.datos = {"producto": self.producto.pk, "cantidad": 1,
                      "fecha_retiro": timezone.localdate().isoformat()}

    def autenticar(self, usuario):
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {AccessToken.for_user(usuario)}")

    def comprar(self, **cambios):
        return self.client.post(self.lista, {**self.datos, **cambios}, format="json")

    def test_exige_token_incluso_con_sesion(self):
        self.assertEqual(self.client.get(self.lista).status_code, 401)
        self.assertEqual(self.comprar().status_code, 401)
        self.client.force_login(self.uno)
        self.assertEqual(self.client.get(self.lista).status_code, 401)
        vencido = AccessToken.for_user(self.uno)
        vencido.set_exp(lifetime=timedelta(minutes=-1))
        for token in ("invalido", str(vencido)):
            self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
            self.assertEqual(self.client.get(self.lista).status_code, 401)
        self.autenticar(self.uno)
        respuesta = self.client.get(self.lista)
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta.json(), [])

    def test_creacion_y_privacidad(self):
        propios = {}
        for usuario in (self.uno, self.dos):
            self.autenticar(usuario)
            propios[usuario.pk] = []
            for _ in range(2):
                respuesta = self.comprar()
                self.assertEqual(respuesta.status_code, 201, respuesta.data)
                datos = respuesta.json()
                pedido = Encargo.objects.get(pk=datos["id"])
                self.assertEqual(pedido.usuario, usuario)
                self.assertEqual(pedido.correo, usuario.email)
                self.assertEqual(pedido.nombre_comprador, usuario.first_name or usuario.username)
                self.assertEqual(datos["total"], 3500)
                self.assertEqual(datos["codigo"], str(pedido.codigo))
                propios[usuario.pk].insert(0, datos)
        for usuario, otro in ((self.uno, self.dos), (self.dos, self.uno)):
            self.autenticar(usuario)
            self.assertEqual(self.client.get(self.lista).json(), propios[usuario.pk])
            propio = propios[usuario.pk][0]
            self.assertEqual(self.client.get(reverse("api_encargo", args=[propio["id"]])).json(), propio)
            for pk in (propios[otro.pk][0]["id"], 99999):
                self.assertEqual(self.client.get(reverse("api_encargo", args=[pk])).status_code, 404)
        self.producto.refresh_from_db()
        self.assertEqual(self.producto.stock, 2)

    def test_rechazos_conservan_stock_y_pedidos(self):
        self.autenticar(self.uno)
        for cambios, stock, disponible in [
            ({"usuario": self.dos.pk}, 4, True), ({"cantidad": 0}, 4, True),
            ({"cantidad": 4}, 4, True), ({"fecha_retiro": timezone.localdate()-timedelta(days=1)}, 4, True),
            ({"producto": 99999}, 4, True), ({}, 0, True), ({"cantidad": 2}, 1, True),
            ({}, 4, False),
        ]:
            with self.subTest(cambios=cambios, stock=stock, disponible=disponible):
                Producto.objects.update(stock=stock, disponible=disponible)
                respuesta = self.comprar(**cambios)
                self.assertEqual(respuesta.status_code, 400, respuesta.data)
                self.assertTrue(respuesta.json())
                self.producto.refresh_from_db()
                self.assertEqual(self.producto.stock, stock)
                self.assertFalse(Encargo.objects.exists())

    def test_revierte_descuento_si_falla_el_guardado(self):
        self.autenticar(self.uno)
        with patch.object(Encargo, "save", side_effect=IntegrityError), self.assertRaises(IntegrityError):
            self.comprar()
        self.producto.refresh_from_db()
        self.assertEqual(self.producto.stock, 6)
        self.assertFalse(Encargo.objects.exists())

    def test_metodos_prohibidos(self):
        self.autenticar(self.uno)
        detalle = reverse("api_encargo", args=[self.comprar().json()["id"]])
        for metodo in (self.client.put, self.client.patch, self.client.delete):
            self.assertEqual(metodo(detalle).status_code, 405)
        self.assertEqual(self.client.delete(self.lista).status_code, 405)
