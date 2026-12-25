from django.utils.functional import SimpleLazyObject

from .coleccion import Coleccion


def entrenador(request):
    """`coleccion` en todas las plantillas; solo consulta la base si se usa."""
    if not hasattr(request, "session"):
        return {}
    return {"coleccion": SimpleLazyObject(lambda: Coleccion(request))}
