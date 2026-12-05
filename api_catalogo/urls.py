from django.urls import path
from . import views

urlpatterns = [
    path('lineas/', views.LineaListView.as_view(), name='api-lineas'),
    path('productos/', views.ProductoListView.as_view(), name='api-productos'),
    path('productos/<int:pk>/', views.ProductoDetailView.as_view(), name='api-producto-detalle'),
]