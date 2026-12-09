from django.core.exceptions import ValidationError as ErrorDeCompra
from rest_framework import serializers

from pasteleria.encargos import registrar_encargo, validar_fecha_retiro
from pasteleria.models import Encargo


class EncargoSerializer(serializers.ModelSerializer):
    fecha_retiro = serializers.DateField(validators=[validar_fecha_retiro])
    total = serializers.IntegerField(read_only=True)

    class Meta:
        model = Encargo
        fields = ("id", "codigo", "producto", "cantidad", "fecha_retiro", "total", "fecha_encargo")
        read_only_fields = ("id", "codigo", "fecha_encargo")

    def validate(self, attrs):
        adicionales = set(self.initial_data) - {"producto", "cantidad", "fecha_retiro"}
        if adicionales:
            raise serializers.ValidationError({
                campo: "Este campo no se puede enviar." for campo in adicionales
            })
        return attrs

    def create(self, validated_data):
        try:
            return registrar_encargo(**validated_data)
        except ErrorDeCompra as error:
            raise serializers.ValidationError({"producto": error.messages}) from error
