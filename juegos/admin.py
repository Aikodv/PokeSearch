from django.contrib import admin

from .models import PartidaAdivinador, Puntaje, ResultadoDiario


@admin.register(Puntaje)
class PuntajeAdmin(admin.ModelAdmin):
    list_display = ("nombre", "reto", "puntos", "aciertos", "mejor_racha", "creado")
    list_filter = ("reto",)
    search_fields = ("nombre",)


@admin.register(PartidaAdivinador)
class PartidaAdivinadorAdmin(admin.ModelAdmin):
    list_display = ("pokemon", "acertado", "preguntas", "creado")
    list_filter = ("acertado",)
    list_select_related = ("pokemon",)


@admin.register(ResultadoDiario)
class ResultadoDiarioAdmin(admin.ModelAdmin):
    list_display = ("usuario", "fecha", "intentos", "ganado")
    list_filter = ("ganado",)
