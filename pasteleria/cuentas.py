from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.db import IntegrityError, transaction
from django.urls import reverse_lazy
from django.views.generic import CreateView


class EstiloFormulario:
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for campo in self.fields.values():
            campo.widget.attrs["class"] = "form-control"


class InicioSesionForm(EstiloFormulario, AuthenticationForm):
    pass


class RegistroForm(EstiloFormulario, UserCreationForm):
    first_name = forms.CharField(label="Nombre", max_length=150)
    email = forms.EmailField(label="Correo electrónico", max_length=254)
    correo_duplicado = "Ya existe una cuenta con este correo electrónico."

    class Meta(UserCreationForm.Meta):
        model = get_user_model()
        fields = ("username", "first_name", "email")

    def clean_email(self):
        correo = self.cleaned_data["email"].lower()
        if self.Meta.model.objects.filter(email__iexact=correo).exists():
            raise forms.ValidationError(self.correo_duplicado)
        return correo


class RegistroView(CreateView):
    form_class = RegistroForm
    template_name = "pasteleria/cuenta.html"
    extra_context = {"titulo": "Registrarse"}
    success_url = reverse_lazy("login")

    def form_valid(self, form):
        try:
            with transaction.atomic():
                return super().form_valid(form)
        except IntegrityError:
            # Otra solicitud pudo registrar el mismo correo o usuario.
            if form.Meta.model.objects.filter(email__iexact=form.cleaned_data["email"]).exists():
                form.add_error("email", form.correo_duplicado)
            elif form.Meta.model.objects.filter(username=form.cleaned_data["username"]).exists():
                form.add_error("username", "Este nombre de usuario ya está en uso.")
            else:
                raise
            return self.form_invalid(form)
