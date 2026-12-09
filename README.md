# Pastelería con cuentas y encargos

TI3041 · Programación Back End · INACAP
Bastián Madariaga y Jorge Vallejos Torrejón

El sitio permite consultar el catálogo, reservar productos y revisar los comprobantes de la cuenta. La API ofrece el mismo flujo a clientes externos. Usamos Python, Django 6.1.4, Django REST Framework, Simple JWT, SQLite, Pillow y Bootstrap.

**Sitio en PythonAnywhere** — [Abrir Pastelería](https://jorgeyork06.pythonanywhere.com/). El 9 de diciembre de 2026 respondían el catálogo y la API de productos. Queda pendiente publicar las cuentas y la API de encargos de main y verificar la persistencia.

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

Para un servidor nuevo con almacenamiento vacío y la aplicación detenida, ejecuta desde la raíz del proyecto lo siguiente. Si ya hay datos, sigue la sección de actualización al final del documento.

~~~sh
python preparar_datos.py
python manage.py migrate --noinput
python manage.py collectstatic --noinput
python manage.py check --deploy
~~~

El inicializador copia la SQLite y las fotos que falten. Conserva los archivos existentes entre versiones. Mantén una copia de seguridad del volumen y utiliza una sola instancia de la aplicación con SQLite. Configura /static/ para servir staticfiles/ y /media/ para servir únicamente la subcarpeta media/ del volumen. Mantén la base y la clave fuera de las rutas públicas.

Verifica el certificado, el acceso al panel con estilos, las fotografías, los formularios y las dos APIs. Tras reiniciar, compara cuentas, códigos de pedidos, stock y fotos. Revisa HSTS para subdominios y precarga solo con el alcance del dominio confirmado.

## Actualizar el sitio existente de PythonAnywhere

1. En Web, identifica el código, el virtualenv, el archivo WSGI y los directorios de estáticos y multimedia. Con el mismo entorno que usa WSGI, confirma el archivo SQLite real y MEDIA_ROOT. Comprueba la rama, el commit y los cambios locales con git status y git log -1. Si los datos viven dentro del repositorio, evita actualizar ese directorio en el sitio.
2. Pausa las escrituras. En una carpeta privada fuera del código y de las rutas web, guarda una copia coherente de SQLite mediante sqlite3.Connection.backup, el directorio media, WSGI y la configuración del panel. Comprueba PRAGMA integrity_check y compara cuentas, permisos, pedidos, UUID, stock y fotos. Mantén la versión anterior disponible para volver atrás.
3. Clona main en otra carpeta. Instala requirements.txt en un entorno compatible con el Python de la aplicación. Usa una copia de los datos del servidor en un directorio persistente separado. Antes de migrar, confirma que DJANGO_DATA_DIR apunta a esa copia y que contiene db.sqlite3 y media. Compara el resultado de showmigrations y migrate --plan con el esquema existente. Si hay pedidos adicionales sin dueño, revisa su atribución antes de aplicar 0003, que vincula los pedidos antiguos a una cuenta histórica inactiva.
4. Con las mismas variables en consola y WSGI, ejecuta los comandos siguientes sobre esa copia revisada.

~~~sh
python manage.py migrate --noinput
python manage.py completar_demo
python manage.py check --deploy
python manage.py collectstatic --noinput
~~~

El comando completar_demo conserva los pedidos existentes y completa hasta dos por cliente, descontando stock. Si una cuenta coincide por nombre pero sus credenciales o perfil no corresponden a la demostración, detiene la operación para revisión.

5. Configura DJANGO_DEBUG=0, DJANGO_ALLOWED_HOSTS=jorgeyork06.pythonanywhere.com y DJANGO_CSRF_TRUSTED_ORIGINS=https://jorgeyork06.pythonanywhere.com. Mantén la clave privada fuera de Git. Verifica permisos, datos y fotos antes de cambiar WSGI y el virtualenv. Actualiza las rutas /static/ y /media/ en Web. Pulsa Reload y revisa los registros de errores.
6. Verifica que /cuentas/registro/ responda 200, /mis-encargos/ redirija al inicio de sesión y /api/encargos/ devuelva 401 sin token. Prueba ambos clientes, la compra, la renovación y el bloqueo del pedido ajeno. Repite la comparación de datos y fotos tras un segundo Reload. Si falla el cambio, restaura la configuración y el directorio de datos anteriores antes de reabrir las escrituras.
