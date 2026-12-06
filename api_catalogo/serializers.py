from rest_framework import serializers
from pasteleria.models import Linea, Producto


class LineaSerializer(serializers.ModelSerializer):
    class Meta:
        model = Linea
        fields = ['id', 'nombre']


class ProductoSerializer(serializers.ModelSerializer):
    linea = serializers.CharField(source='linea.nombre',  read_only=True)
    agotado = serializers.SerializerMethodField()
    fotografia = serializers.ImageField(read_only=True)

    class Meta:
        model = Producto
        fields = ['id', 'nombre', 'linea', 'precio', 'stock', 'disponible', 'agotado', 'fotografia']
        read_only_fields = ['id', 'nombre']

    def get_agotado(self, obj):
        return obj.stock <= 0