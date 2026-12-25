from django.contrib.auth import views as auth
from django.urls import path

from . import views
from .forms import EntrarForm

urlpatterns = [
    path("coleccion/", views.perfil, name="perfil"),
    path("equipo/", views.equipo, name="equipo"),
    path("equipo/cambiar/", views.equipo_cambiar, name="equipo_cambiar"),
    path("equipo/guardar/", views.equipo_guardar, name="equipo_guardar"),
    path("equipo/borrar/<int:pk>/", views.equipo_borrar, name="equipo_borrar"),
    path("cuenta/registro/", views.registro, name="registro"),
    path(
        "cuenta/entrar/",
        auth.LoginView.as_view(
            template_name="cuentas/entrar.html", authentication_form=EntrarForm, redirect_authenticated_user=True
        ),
        name="entrar",
    ),
    path("cuenta/salir/", auth.LogoutView.as_view(), name="salir"),
]
