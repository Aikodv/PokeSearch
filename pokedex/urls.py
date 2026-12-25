from django.urls import path

from . import views

urlpatterns = [
    path("pokedex/", views.pokedex, name="pokedex"),
    path("pokedex/al-azar/", views.al_azar, name="al_azar"),
    path("pokedex/<slug:slug>/", views.pokemon, name="pokemon"),
    path("favorito/<int:numero>/", views.favorito, name="favorito"),
    path("tipos/", views.tabla_tipos, name="tipos"),
    path("comparar/", views.comparar, name="comparar"),
    path("acerca/", views.acerca, name="acerca"),
    path("arte/<int:numero>/<int:tam>/<slug:variante>.webp", views.imagen, name="imagen"),
    path("api/indice/", views.api_indice, name="api_indice"),
    path("api/pokemon/<slug:slug>/", views.api_pokemon, name="api_pokemon"),
]
