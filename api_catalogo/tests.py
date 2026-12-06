import base64
from datetime import timedelta
from django.utils import timezone
from rest_framework_simplejwt.tokens import AccessToken
import tempfile
from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from rest_framework.test import APITestCase
from pasteleria.models import Linea, Producto


def crear_foto():
    # Una foto distinta por producto para no reutilizar el mismo archivo
    return SimpleUploadedFile('t.jpg', b'\xff\xd8\xff', content_type='image/jpeg')


def crear_producto(nombre, linea, disponible=True, stock=3, precio=18990):
    return Producto.objects.create(
        nombre=nombre, descripcion='Descripcion de prueba', linea=linea,
        precio=precio, porciones=10, apto_celiacos=False,
        stock=stock, disponible=disponible, fotografia=crear_foto(),
    )


@override_settings(MEDIA_ROOT=tempfile.mkdtemp())
class ApiCatalogoPublicaTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.tortas = Linea.objects.create(nombre='Tortas')
        cls.kuchenes = Linea.objects.create(nombre='Kuchenes')

        cls.disponible = crear_producto('Torta de mil hojas', cls.tortas)
        cls.oculto = crear_producto('Torta oculta', cls.tortas, disponible=False)
        cls.kuchen = crear_producto('Kuchen de nuez', cls.kuchenes)

        cls.cocina = User.objects.create_user('cocina', password='x', is_staff=True)
        cls.cliente = User.objects.create_user('cliente', password='x', is_staff=False)

    def nombres(self, respuesta):
        return [p['nombre'] for p in respuesta.json()]

    # ---------- Commit 1: lectura pública ----------

    def test_lineas_sin_token(self):
        r = self.client.get('/api/lineas/')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r['Content-Type'], 'application/json')
        self.assertEqual(len(r.json()), 2)

    def test_productos_solo_disponibles(self):
        nombres = self.nombres(self.client.get('/api/productos/'))
        self.assertIn('Torta de mil hojas', nombres)
        self.assertNotIn('Torta oculta', nombres)

    def test_producto_trae_linea_legible_y_foto_absoluta(self):
        r = self.client.get(f'/api/productos/{self.disponible.pk}/')
        data = r.json()
        self.assertEqual(data['linea'], 'Tortas')
        self.assertFalse(data['agotado'])
        self.assertTrue(data['fotografia'].startswith('http'))

    def test_producto_no_disponible_da_404(self):
        self.assertEqual(self.client.get(f'/api/productos/{self.oculto.pk}/').status_code, 404)

    def test_producto_inexistente_da_404(self):
        self.assertEqual(self.client.get('/api/productos/9999/').status_code, 404)

    def test_agotado_cuando_stock_cero(self):
        self.disponible.stock = 0
        self.disponible.save()
        r = self.client.get(f'/api/productos/{self.disponible.pk}/')
        self.assertTrue(r.json()['agotado'])

    # ---------- Commit 2: filtros y búsqueda ----------

    def test_filtro_por_linea(self):
        nombres = self.nombres(self.client.get(f'/api/productos/?linea={self.kuchenes.pk}'))
        self.assertEqual(nombres, ['Kuchen de nuez'])

    def test_busqueda_por_nombre(self):
        nombres = self.nombres(self.client.get('/api/productos/?buscar=mil'))
        self.assertEqual(nombres, ['Torta de mil hojas'])

    def test_filtro_y_busqueda_a_la_vez(self):
        r = self.client.get(f'/api/productos/?linea={self.tortas.pk}&buscar=torta')
        self.assertEqual(self.nombres(r), ['Torta de mil hojas'])  # la oculta no aparece al público
        r = self.client.get(f'/api/productos/?linea={self.kuchenes.pk}&buscar=torta')
        self.assertEqual(self.nombres(r), [])

    def test_linea_invalida_devuelve_lista_vacia(self):
        r = self.client.get('/api/productos/?linea=abc')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json(), [])

    # ---------- Commit 2: PATCH solo staff ----------

    def test_patch_sin_autenticacion_da_401(self):
        r = self.client.patch(f'/api/productos/{self.disponible.pk}/', {'stock': 5}, format='json')
        self.assertEqual(r.status_code, 401)

    def test_patch_usuario_normal_da_403(self):
        self.client.force_authenticate(user=self.cliente)
        r = self.client.patch(f'/api/productos/{self.disponible.pk}/', {'stock': 5}, format='json')
        self.assertEqual(r.status_code, 403)
        self.disponible.refresh_from_db()
        self.assertEqual(self.disponible.stock, 3)

    def test_patch_staff_modifica_precio_stock_y_disponibilidad(self):
        self.client.force_authenticate(user=self.cocina)
        r = self.client.patch(
            f'/api/productos/{self.disponible.pk}/',
            {'precio': 20000, 'stock': 7, 'disponible': False},
            format='json',
        )
        self.assertEqual(r.status_code, 200)
        self.disponible.refresh_from_db()
        self.assertEqual(self.disponible.precio, 20000)
        self.assertEqual(self.disponible.stock, 7)
        self.assertFalse(self.disponible.disponible)

    def test_patch_no_modifica_el_nombre(self):
        self.client.force_authenticate(user=self.cocina)
        self.client.patch(f'/api/productos/{self.disponible.pk}/', {'nombre': 'Hackeado'}, format='json')
        self.disponible.refresh_from_db()
        self.assertEqual(self.disponible.nombre, 'Torta de mil hojas')

    # ---------- Commit 2: staff ve no disponibles, público no ----------

    def test_staff_ve_productos_no_disponibles(self):
        self.client.force_authenticate(user=self.cocina)
        self.assertIn('Torta oculta', self.nombres(self.client.get('/api/productos/')))
        self.assertEqual(self.client.get(f'/api/productos/{self.oculto.pk}/').status_code, 200)

    def test_publico_no_ve_productos_no_disponibles(self):
        self.assertNotIn('Torta oculta', self.nombres(self.client.get('/api/productos/')))
        self.assertEqual(self.client.get(f'/api/productos/{self.oculto.pk}/').status_code, 404)

    # ---------- Commit 2: sin eliminar ni crear ----------

    def test_delete_staff_da_405_y_no_elimina(self):
        self.client.force_authenticate(user=self.cocina)
        r = self.client.delete(f'/api/productos/{self.disponible.pk}/')
        self.assertEqual(r.status_code, 405)
        self.assertTrue(Producto.objects.filter(pk=self.disponible.pk).exists())

    def test_delete_sin_autenticar_no_elimina(self):
        r = self.client.delete(f'/api/productos/{self.disponible.pk}/')
        self.assertEqual(r.status_code, 401)
        self.assertTrue(Producto.objects.filter(pk=self.disponible.pk).exists())

    def test_put_staff_da_405(self):
        self.client.force_authenticate(user=self.cocina)
        r = self.client.put(f'/api/productos/{self.disponible.pk}/', {'stock': 1}, format='json')
        self.assertEqual(r.status_code, 405)

    def test_post_productos_staff_da_405(self):
        self.client.force_authenticate(user=self.cocina)
        r = self.client.post('/api/productos/', {'nombre': 'Nuevo'}, format='json')
        self.assertEqual(r.status_code, 405)
        self.assertFalse(Producto.objects.filter(nombre='Nuevo').exists())

    def test_post_lineas_da_405(self):
        r = self.client.post('/api/lineas/', {'nombre': 'Nueva'}, format='json')
        self.assertEqual(r.status_code, 405)
        self.assertFalse(Linea.objects.filter(nombre='Nueva').exists())

@override_settings(MEDIA_ROOT=tempfile.mkdtemp())
class ApiJWTTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        linea = Linea.objects.create(nombre='Tortas')
        cls.producto = crear_producto('Torta de mil hojas', linea)
        cls.cocina = User.objects.create_user('cocina', password='Inacap.2026', is_staff=True)
        cls.cliente = User.objects.create_user('cliente', password='Inacap.2026')

    def pedir_tokens(self, username, password='Inacap.2026'):
        return self.client.post('/api/token/', {'username': username, 'password': password}, format='json')

    def autenticar(self, username):
        access = self.pedir_tokens(username).json()['access']
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {access}')

    def url(self):
        return f'/api/productos/{self.producto.pk}/'

    def test_obtener_access_y_refresh(self):
        r = self.pedir_tokens('cocina')
        self.assertEqual(r.status_code, 200)
        self.assertIn('access', r.json())
        self.assertIn('refresh', r.json())

    def test_password_incorrecta_da_401(self):
        self.assertEqual(self.pedir_tokens('cocina', 'mala').status_code, 401)

    def test_access_dura_maximo_30_minutos(self):
        access = AccessToken(self.pedir_tokens('cocina').json()['access'])
        self.assertLessEqual(access['exp'] - access['iat'], 30 * 60)

    def test_renovar_access(self):
        refresh = self.pedir_tokens('cocina').json()['refresh']
        r = self.client.post('/api/token/refresh/', {'refresh': refresh}, format='json')
        self.assertEqual(r.status_code, 200)
        self.assertIn('access', r.json())

    def test_publico_sigue_funcionando_sin_token(self):
        self.assertEqual(self.client.get('/api/productos/').status_code, 200)
        self.assertEqual(self.client.get('/api/lineas/').status_code, 200)

    def test_patch_sin_token_da_401(self):
        r = self.client.patch(self.url(), {'stock': 5}, format='json')
        self.assertEqual(r.status_code, 401)

    def test_patch_con_token_invalido_da_401(self):
        self.client.credentials(HTTP_AUTHORIZATION='Bearer token-falso')
        r = self.client.patch(self.url(), {'stock': 5}, format='json')
        self.assertEqual(r.status_code, 401)

    def test_patch_con_token_vencido_da_401(self):
        token = AccessToken.for_user(self.cocina)
        token.set_exp(from_time=timezone.now() - timedelta(hours=1), lifetime=timedelta(minutes=30))
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {token}')
        r = self.client.patch(self.url(), {'stock': 5}, format='json')
        self.assertEqual(r.status_code, 401)

    def test_patch_cliente_con_token_da_403(self):
        self.autenticar('cliente')
        r = self.client.patch(self.url(), {'stock': 5}, format='json')
        self.assertEqual(r.status_code, 403)
        self.producto.refresh_from_db()
        self.assertEqual(self.producto.stock, 3)

    def test_patch_cocina_con_token_modifica_producto(self):
        self.autenticar('cocina')
        r = self.client.patch(
            self.url(), {'precio': 21000, 'stock': 9, 'disponible': False}, format='json'
        )
        self.assertEqual(r.status_code, 200)
        self.producto.refresh_from_db()
        self.assertEqual(self.producto.precio, 21000)
        self.assertEqual(self.producto.stock, 9)
        self.assertFalse(self.producto.disponible)

    def test_basic_auth_ya_no_funciona(self):
        cred = base64.b64encode(b'cocina:Inacap.2026').decode()
        self.client.credentials(HTTP_AUTHORIZATION=f'Basic {cred}')
        r = self.client.patch(self.url(), {'stock': 5}, format='json')
        self.assertEqual(r.status_code, 401)