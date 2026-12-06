from rest_framework import generics
from rest_framework.authentication import BasicAuthentication  # TEMPORAL: se cambia por JWT en el Commit 3
from rest_framework.permissions import AllowAny
from pasteleria.models import Linea, Producto
from .permissions import LecturaPublicaEscrituraStaff
from .serializers import LineaSerializer, ProductoSerializer


class LineaListView(generics.ListAPIView):
    queryset = Linea.objects.all()
    serializer_class = LineaSerializer
    permission_classes = [AllowAny]


class ProductoBaseMixin:
    serializer_class = ProductoSerializer
    authentication_classes = [BasicAuthentication]  # TEMPORAL
    permission_classes = [LecturaPublicaEscrituraStaff]

    def get_queryset(self):
        qs = Producto.objects.select_related('linea')
        user = self.request.user
        if not (user and user.is_authenticated and user.is_staff):
            qs = qs.filter(disponible=True)  # el público solo ve disponibles
        return qs


class ProductoListView(ProductoBaseMixin, generics.ListAPIView):
    def get_queryset(self):
        qs = super().get_queryset()
        linea = self.request.query_params.get('linea')
        buscar = self.request.query_params.get('buscar')
        if linea:
            qs = qs.filter(linea_id=linea) if linea.isdigit() else qs.none()
        if buscar:
            qs = qs.filter(nombre__icontains=buscar)
        return qs


class ProductoDetailView(ProductoBaseMixin, generics.RetrieveUpdateAPIView):
    http_method_names = ['get', 'patch', 'head', 'options']  # PUT y DELETE responden 405