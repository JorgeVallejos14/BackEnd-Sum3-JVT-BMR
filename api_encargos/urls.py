from django.urls import path

from .views import DetalleEncargo, ListaCrearEncargo

urlpatterns = [
    path("", ListaCrearEncargo.as_view(), name="api_encargos"),
    path("<int:pk>/", DetalleEncargo.as_view(), name="api_encargo"),
]
