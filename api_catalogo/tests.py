import tempfile
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from rest_framework.test import APITestCase
from pasteleria.models import Linea, Producto

# Create your tests here.
@override_settings(MEDIA_ROOT=tempfile.mkdtemp())
class ApiCatalogoPublicaTests(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.linea = Linea.objects.create(nombre='Tortas')
        foto = SimpleUploadedFile('t.jpg', b'\xff\xd8\xff', content_type='image/jpeg')
        # Ajusta los campos a tu modelo (porciones, apto celíacos, etc.)
        cls.disponible = Producto.objects.create(
            nombre='Torta de mil hojas', linea=cls.linea, precio=18990,
            porciones=10, apto_celiacos=False, stock=3, disponible=True, fotografia=foto,
        )
        cls.oculto = Producto.objects.create(
            nombre='Torta oculta', linea=cls.linea, precio=15000,
            porciones=8, apto_celiacos=False, stock=2, disponible=False, fotografia=foto,
        )

    def test_lineas_sin_token(self):
        r = self.client.get('/api/lineas/')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r['Content-Type'], 'application/json')
        self.assertEqual(len(r.json()), 1)  # si activas paginación, usa r.json()['results']

    def test_productos_solo_disponibles(self):
        r = self.client.get('/api/productos/')
        nombres = [p['nombre'] for p in r.json()]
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