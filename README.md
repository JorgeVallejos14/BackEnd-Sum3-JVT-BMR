# Pastelería con cuentas y encargos

TI3041 · Programación Back End · INACAP
Bastián Madariaga y Jorge Vallejos Torrejón

El sitio permite consultar el catálogo, reservar productos y revisar los comprobantes de la cuenta. La API ofrece el mismo flujo a clientes externos. Usamos Python, Django 6.1.4, Django REST Framework, Simple JWT, SQLite, Pillow y Bootstrap.

**Publicación** — Pendiente de verificar el dominio HTTPS y la persistencia en el servidor.

## Ejecución local en Windows

En PowerShell con Python 3.14 y Git instalados, ejecuta lo siguiente.

~~~powershell
git clone https://github.com/JorgeVallejos14/BackEnd-Sum3-JVT-BMR.git
Set-Location BackEnd-Sum3-JVT-BMR
py -3.14 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
$env:DJANGO_DEBUG = "1"
python manage.py migrate
python manage.py check
python manage.py test
python manage.py runserver
~~~

Abre el [catálogo local](http://127.0.0.1:8000/) o el [panel de administración](http://127.0.0.1:8000/admin/). La base de desarrollo incluida contiene los pedidos de demostración. Las pruebas automatizadas crean su propia base.

## Cuentas académicas

| Usuario | Contraseña de demostración | Perfil |
|---|---|---|
| admin | Inacap.2026 | Superusuario y staff |
| cocina | Inacap.2026 | Staff del grupo Cocina |
| cliente1 | Inacap.2026 | Cliente con dos encargos |
| cliente2 | Inacap.2026 | Cliente con dos encargos |

Son cuentas públicas de prueba. Utiliza datos ficticios y reserva estas claves para la demostración. La cuenta histórica inactiva conserva cuatro pedidos.

## API REST

En una segunda ventana de PowerShell, prepara los ejemplos con la base incluida. El producto 2 corresponde a Torta tres leches y el encargo 5 pertenece a cliente1. POST y PATCH modifican la base local.

~~~powershell
$base = "http://127.0.0.1:8000/api"
$tokens = curl.exe -s -d "username=cliente1&password=Inacap.2026" "$base/token/" | ConvertFrom-Json
$auth = "Authorization: Bearer $($tokens.access)"
$cocina = curl.exe -s -d "username=cocina&password=Inacap.2026" "$base/token/" | ConvertFrom-Json
$staff = "Authorization: Bearer $($cocina.access)"
$fecha = (Get-Date).AddDays(1).ToString("yyyy-MM-dd")
~~~

| Método | Ruta | Función | JWT y acceso | Ejemplo en PowerShell |
|---|---|---|---|---|
| GET | /api/lineas/ | Listar líneas | Público, sin JWT | `curl.exe "$base/lineas/"` |
| GET | /api/productos/ | Buscar y filtrar | Público, sin JWT | `curl.exe "$base/productos/?linea=1&buscar=torta"` |
| GET | /api/productos/ID/ | Consultar producto | Público, sin JWT | `curl.exe "$base/productos/2/"` |
| PATCH | /api/productos/ID/ | Actualizar precio, stock o disponibilidad | JWT de staff | `curl.exe -X PATCH -H $staff -d "stock=2" "$base/productos/2/"` |
| POST | /api/token/ | Obtener acceso y renovación | Usuario y contraseña | `curl.exe -d "username=cliente1&password=Inacap.2026" "$base/token/"` |
| POST | /api/token/refresh/ | Renovar acceso | Token de renovación en el cuerpo | `curl.exe -d "refresh=$($tokens.refresh)" "$base/token/refresh/"` |
| GET | /api/encargos/ | Listar pedidos propios | JWT de acceso | `curl.exe -H $auth "$base/encargos/"` |
| GET | /api/encargos/ID/ | Consultar pedido propio | JWT del dueño | `curl.exe -H $auth "$base/encargos/5/"` |
| POST | /api/encargos/ | Crear pedido | JWT de acceso | `curl.exe -H $auth -d "producto=2&cantidad=1&fecha_retiro=$fecha" "$base/encargos/"` |

El acceso dura 30 minutos y la renovación un día. Al renovar, usa el nuevo access en la cabecera Bearer. El público ve productos disponibles y el staff autenticado también ve los ocultos. El servidor obtiene el comprador del token o de la sesión web. Un encargo ajeno devuelve 404. El sitio usa UUID para los comprobantes y la API usa el ID numérico.

Se aceptan de una a tres unidades, con retiro desde hoy. Una actualización condicional descuenta stock si el producto sigue disponible y alcanza la cantidad. El pedido se guarda en la misma transacción. Un fallo revierte el descuento.

## Despliegue de Django

El servidor debe ejecutar config.wsgi:application con las dependencias instaladas, detrás de un proxy HTTPS que reemplace la cabecera X-Forwarded-Proto. Configura estas variables en el servicio antes de iniciar Django.

| Variable | Valor en el servidor |
|---|---|
| DJANGO_DEBUG | 0 |
| DJANGO_SECRET_KEY | Clave aleatoria exclusiva guardada en el gestor de secretos del servidor |
| DJANGO_ALLOWED_HOSTS | Dominio real sin protocolo. Django incluye localhost y 127.0.0.1 |
| DJANGO_CSRF_TRUSTED_ORIGINS | Origen HTTPS completo del sitio |
| DJANGO_DATA_DIR | Ruta absoluta de un directorio persistente externo al repositorio |

Con el volumen montado y la aplicación detenida, ejecuta una vez por despliegue desde la raíz del proyecto.

~~~sh
python preparar_datos.py
python manage.py migrate --noinput
python manage.py collectstatic --noinput
python manage.py check --deploy
~~~

El inicializador copia la SQLite y las fotos que falten. Conserva los archivos existentes entre versiones. Mantén una copia de seguridad del volumen y utiliza una sola instancia de la aplicación con SQLite. Configura /static/ para servir staticfiles/ y /media/ para servir únicamente la subcarpeta media/ del volumen. Mantén la base y la clave fuera de las rutas públicas.

Verifica el certificado, el acceso al panel con estilos, las fotografías, los formularios y las dos APIs. Tras reiniciar, compara cuentas, códigos de pedidos, stock y fotos. Revisa HSTS para subdominios y precarga solo con el alcance del dominio confirmado.
