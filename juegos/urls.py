from django.urls import path

from . import adivinador, diario, quien

urlpatterns = [
    path("adivinador/", adivinador.pagina, name="adivinador"),
    path("adivinador/jugar/", adivinador.jugar, name="adivinador_jugar"),
    path("quien-es/", quien.pagina, name="quien"),
    path("quien-es/jugar/", quien.jugar, name="quien_jugar"),
    path("quien-es/silueta/<str:ficha>/", quien.silueta, name="silueta"),
    path("quien-es/grito/<str:ficha>/", quien.grito_oculto, name="grito_oculto"),
    path("diario/", diario.pagina, name="diario"),
    path("diario/jugar/", diario.jugar, name="diario_jugar"),
    path("ranking/", quien.ranking, name="ranking"),
]
