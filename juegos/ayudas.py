import json
from functools import wraps

from django.http import JsonResponse
from django.urls import reverse
from django.views.decorators.http import require_POST


class Jugada(Exception):
    """Una jugada que no se puede hacer ahora; el texto se le muestra a la persona."""


def jugada_json(vista):
    """Vista que recibe y devuelve JSON. Los errores del juego salen con código 400."""

    @require_POST
    @wraps(vista)
    def envuelta(request):
        try:
            datos = json.loads(request.body or "{}")
            if not isinstance(datos, dict):
                raise ValueError
        except (ValueError, RecursionError):
            return JsonResponse({"error": "No se entendió la jugada."}, status=400)
        try:
            return JsonResponse(vista(request, datos))
        except Jugada as e:
            return JsonResponse({"error": str(e)}, status=400)

    return envuelta


def resumen(p):
    """Lo mínimo de un Pokémon para mostrarlo en un juego."""
    return {
        "numero": p.id,
        "nombre": p.nombre,
        "ja": p.nombre_ja,
        "categoria": p.categoria,
        "tipos": [{"slug": t.slug, "nombre": t.nombre} for t in p.tipos],
        "imagen": reverse("imagen", args=[p.id, 475, "normal"]),
        "mini": reverse("imagen", args=[p.id, 128, "normal"]),
        "url": p.get_absolute_url(),
    }
