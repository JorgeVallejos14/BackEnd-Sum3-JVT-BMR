
from django.contrib import admin
from django.conf import settings
from django.conf.urls.static import static
from django.urls import include, path

from pasteleria import views
from django.contrib.auth.views import LoginView, LogoutView
from pasteleria.cuentas import InicioSesionForm, RegistroView


urlpatterns = [
    path("api/encargos/", include("api_encargos.urls")),
    path("api/", include("api_catalogo.urls")),
    path("mis-encargos/", views.mis_encargos, name="mis_encargos"),
    path("cuentas/registro/", RegistroView.as_view(), name="registro"),
    path("cuentas/entrar/", LoginView.as_view(
        template_name="pasteleria/cuenta.html",
        authentication_form=InicioSesionForm,
        extra_context={"titulo": "Iniciar sesión"},
        next_page="catalogo",
    ), name="login"),
    path("cuentas/salir/", LogoutView.as_view(next_page="catalogo"), name="logout"),
    path(
        "admin/",
        admin.site.urls
    ),

    path(
        "",
        views.catalogo,
        name="catalogo"
    ),

    path(
        "producto/<int:producto_id>/",
        views.detalle_producto,
        name="detalle_producto"
    ),

    path(
        "producto/<int:producto_id>/encargar/",
        views.crear_encargo,
        name="crear_encargo"
    ),

    path(
        "comprobante/<uuid:codigo>/",
        views.comprobante,
        name="comprobante"
    ),
]


if settings.DEBUG:
    urlpatterns += static(
        settings.MEDIA_URL,
        document_root=settings.MEDIA_ROOT
    )
