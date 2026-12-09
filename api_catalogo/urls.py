from django.urls import path
from . import views
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

urlpatterns = [
    path('lineas/', views.LineaListView.as_view(), name='api-lineas'),
    path('productos/', views.ProductoListView.as_view(), name='api-productos'),
    path('productos/<int:pk>/', views.ProductoDetailView.as_view(), name='api-producto-detalle'),
    path('token/', TokenObtainPairView.as_view(), name='token_obtain_pair'),
    path('token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),
]