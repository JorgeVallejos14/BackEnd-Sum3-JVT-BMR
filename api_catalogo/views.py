from rest_framework import generics
from rest_framework.permissions import AllowAny
from pasteleria.models import Linea, Producto
from .serializers import LineaSerializer, ProductoSerializer

# Create your views here.
class LineaListView(generics.ListAPIView):
    queryset = Linea.objects.all()
    serializer_class = LineaSerializer
    permission_classes = [AllowAny]


class ProductoListView(generics.ListAPIView):
    serializer_class = ProductoSerializer
    permission_classes = [AllowAny]

    def get_queryset(self):
        return Producto.objects.filter(disponible=True).select_related('linea')


class ProductoDetailView(generics.RetrieveAPIView):
    serializer_class = ProductoSerializer
    permission_classes = [AllowAny]

    def get_queryset(self):
        return Producto.objects.filter(disponible=True).select_related('linea')