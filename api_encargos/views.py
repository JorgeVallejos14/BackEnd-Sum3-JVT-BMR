from rest_framework import generics
from rest_framework.permissions import IsAuthenticated
from rest_framework.renderers import JSONRenderer
from rest_framework_simplejwt.authentication import JWTAuthentication

from .serializers import EncargoSerializer


class EncargosPropios:
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]
    renderer_classes = [JSONRenderer]
    serializer_class = EncargoSerializer

    def get_queryset(self):
        return self.request.user.encargos.select_related("producto").order_by("-fecha_encargo", "-pk")


class ListaCrearEncargo(EncargosPropios, generics.ListCreateAPIView):
    def perform_create(self, serializer):
        serializer.save(usuario=self.request.user)


class DetalleEncargo(EncargosPropios, generics.RetrieveAPIView):
    pass
