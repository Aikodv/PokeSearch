from django.contrib import admin
from django.urls import include, path
from django.views.generic import RedirectView

from pokedex.views import portada


def antigua(nombre):
    """Las direcciones de la versión de 2022 siguen funcionando."""
    return RedirectView.as_view(pattern_name=nombre, permanent=True)


urlpatterns = [
    path("", portada, name="portada"),
    path("", include("pokedex.urls")),
    path("", include("juegos.urls")),
    path("", include("cuentas.urls")),
    path("search/", antigua("adivinador")),
    path("guess/", antigua("quien")),
    path("about_us/", antigua("acerca")),
    path("admin/", admin.site.urls),
]
