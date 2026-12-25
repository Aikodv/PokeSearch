"""Búsqueda, filtros y orden de la Pokédex a partir de la URL."""

from django.db.models import F, Q

from .models import COLORES, REGIONES, Pokemon, normalizar
from .tipos import todos

GRUPOS = {
    "inicial": "Iniciales",
    "legendario": "Legendarios",
    "mitico": "Míticos",
    "bebe": "Bebés",
    "fosil": "Fósiles",
    "ultraente": "Ultraentes",
    "paradoja": "Paradoja",
}
FORMAS = {"mega": "Con Mega", "gigamax": "Con Gigamax", "regional": "Con forma regional"}
MIOS = {"favoritos": "Mis favoritos", "capturados": "Capturados", "faltan": "Me faltan"}

ORDENES = {
    "numero": ("Número", "id"),
    "nombre": ("Nombre", "nombre"),
    "total": ("Más fuertes", "-total"),
    "velocidad": ("Más rápidos", "-velocidad"),
    "ataque": ("Más ataque", "-ataque"),
    "altura": ("Más altos", "-altura"),
    "peso": ("Más pesados", "-peso"),
    "livianos": ("Más livianos", "peso"),
}


def buscar(qs, texto):
    texto = normalizar(texto)
    if not texto:
        return qs
    if texto.isdigit():
        return qs.filter(id=int(texto)) if len(texto) < 6 else qs.none()
    return qs.filter(busqueda__contains=texto)


def filtrar(params, coleccion):
    """Devuelve (consulta, filtros limpios). Ignora los valores que no existen."""
    slugs = {t.slug for t in todos()}
    f = {
        "q": params.get("q", "").strip()[:40],
        "tipo": [t for t in dict.fromkeys(params.getlist("tipo")) if t in slugs][:2],
        "gen": [int(g) for g in dict.fromkeys(params.getlist("gen")) if g in map(str, REGIONES)],
        "color": params.get("color") if params.get("color") in COLORES else "",
        "grupo": params.get("grupo") if params.get("grupo") in GRUPOS | FORMAS else "",
        "mios": params.get("mios") if params.get("mios") in MIOS else "",
        "orden": params.get("orden") if params.get("orden") in ORDENES else "numero",
    }
    qs = buscar(Pokemon.objects.con_tipos(), f["q"])
    for t in f["tipo"]:
        qs = qs.filter(Q(tipo1__slug=t) | Q(tipo2__slug=t))
    if f["gen"]:
        qs = qs.filter(generacion__in=f["gen"])
    if f["color"]:
        qs = qs.filter(color=f["color"])
    if f["grupo"] in GRUPOS:
        qs = qs.filter(**{f"es_{f['grupo']}": True})
    elif f["grupo"]:
        qs = qs.filter(**{f"tiene_{f['grupo']}": True})
    if f["mios"] == "favoritos":
        qs = qs.filter(id__in=coleccion.favoritos)
    elif f["mios"] == "capturados":
        qs = qs.filter(id__in=coleccion.capturados)
    elif f["mios"] == "faltan":
        qs = qs.exclude(id__in=coleccion.capturados)

    campo = ORDENES[f["orden"]][1]
    orden = F(campo[1:]).desc() if campo.startswith("-") else F(campo).asc()
    return qs.order_by(orden, "id"), f
