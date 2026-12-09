
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import redirect_to_login
from django.urls import reverse
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect, render

from .encargos import registrar_encargo
from .forms import EncargoForm
from .models import Linea, Producto, Encargo


def formato_clp(valor):
    return f"${valor:,.0f}".replace(",", ".")


def catalogo(request):
    productos = Producto.objects.filter(
        disponible=True
    ).select_related("linea")

    lineas = Linea.objects.all()

    busqueda = request.GET.get("q", "").strip()
    linea_id = request.GET.get("linea", "").strip()

    if busqueda:
        productos = productos.filter(
            nombre__icontains=busqueda
        )

    if linea_id:
        productos = productos.filter(
            linea_id=linea_id
        )

    contexto = {
        "productos": productos,
        "lineas": lineas,
        "busqueda": busqueda,
        "linea_seleccionada": linea_id,
    }

    return render(
        request,
        "pasteleria/catalogo.html",
        contexto,
    )


def detalle_producto(request, producto_id):
    producto = get_object_or_404(
        Producto.objects.select_related("linea"),
        id=producto_id,
        disponible=True,
    )

    return render(
        request,
        "pasteleria/detalle_producto.html",
        {
            "producto": producto,
            "form": EncargoForm(),
            "precio_clp": formato_clp(producto.precio),
        },
    )


def crear_encargo(request, producto_id):
    if not request.user.is_authenticated:
        detalle = reverse("detalle_producto", args=[producto_id])
        return redirect_to_login(detalle, login_url="login")

    producto = get_object_or_404(
        Producto.objects.select_related("linea"),
        id=producto_id,
        disponible=True,
    )

    if request.method != "POST":
        return redirect(
            "detalle_producto",
            producto_id=producto.id
        )

    form = EncargoForm(request.POST)

    if form.is_valid():
        try:
            encargo = registrar_encargo(request.user, producto, **form.cleaned_data)
        except ValidationError as error:
            form.add_error("cantidad", error)
            producto.refresh_from_db()
        else:
            return redirect("comprobante", codigo=encargo.codigo)

    return render(
        request,
        "pasteleria/detalle_producto.html",
        {
            "producto": producto,
            "form": form,
            "precio_clp": formato_clp(producto.precio),
        },
    )


@login_required(login_url="login")
def mis_encargos(request):
    encargos = request.user.encargos.select_related("producto").order_by("-fecha_encargo", "-pk")
    for encargo in encargos:
        encargo.total_clp = formato_clp(encargo.total)
    return render(request, "pasteleria/mis_encargos.html", {"encargos": encargos})


@login_required(login_url="login")
def comprobante(request, codigo):
    encargo = get_object_or_404(
        Encargo.objects.select_related("producto"),
        codigo=codigo,
        usuario=request.user,
    )

    return render(
        request,
        "pasteleria/comprobante.html",
        {
            "encargo": encargo,
            "total_clp": formato_clp(encargo.total),
        },
    )
