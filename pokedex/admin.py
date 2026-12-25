from django.contrib import admin

from .models import Forma, Habilidad, Movimiento, Pokemon, Tipo

admin.site.site_header = "Administración de PokeSearch"
admin.site.site_title = "PokeSearch"


@admin.register(Pokemon)
class PokemonAdmin(admin.ModelAdmin):
    list_display = ("id", "nombre", "tipo1", "tipo2", "generacion", "total", "es_legendario", "es_mitico")
    list_filter = ("generacion", "tipo1", "es_legendario", "es_mitico", "color")
    list_select_related = ("tipo1", "tipo2")
    search_fields = ("id", "busqueda")
    raw_id_fields = ("evoluciona_de",)


@admin.register(Forma)
class FormaAdmin(admin.ModelAdmin):
    list_display = ("nombre", "pokemon", "clase", "tipo1", "tipo2", "total")
    list_filter = ("clase",)
    list_select_related = ("pokemon", "tipo1", "tipo2")
    search_fields = ("nombre",)
    raw_id_fields = ("pokemon",)


@admin.register(Movimiento)
class MovimientoAdmin(admin.ModelAdmin):
    list_display = ("nombre", "tipo", "clase", "potencia", "precision", "pp")
    list_filter = ("clase", "tipo")
    list_select_related = ("tipo",)
    search_fields = ("nombre", "slug")


@admin.register(Habilidad)
class HabilidadAdmin(admin.ModelAdmin):
    list_display = ("nombre", "descripcion")
    search_fields = ("nombre", "slug")


admin.site.register(Tipo)
