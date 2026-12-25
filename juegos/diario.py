"""El Pokémon secreto del día: el mismo para todos, ocho intentos."""

import hashlib

from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.http import require_GET

from cuentas.coleccion import Coleccion
from pokedex.models import Pokemon

from .ayudas import Jugada, jugada_json, resumen
from .models import ResultadoDiario

INTENTOS = 8
SESION = "diario"


def _elegido(fecha, sal):
    ids = list(Pokemon.objects.order_by("id").values_list("id", flat=True))
    semilla = hashlib.sha256(f"{sal}:{fecha.isoformat()}".encode()).digest()
    return ids[int.from_bytes(semilla[:8]) % len(ids)]


def secreto(fecha):
    return Pokemon.objects.con_tipos().get(id=_elegido(fecha, "secreto"))


def destacado(fecha):
    """El Pokémon del día de la portada. Nunca es el secreto, para no arruinarlo."""
    numero = _elegido(fecha, "portada")
    if numero == _elegido(fecha, "secreto"):
        numero = _elegido(fecha, "portada-otro")
    return Pokemon.objects.con_tipos().get(id=numero)


def _partida(request):
    hoy = timezone.localdate().isoformat()
    partida = request.session.get(SESION)
    return partida if partida and partida["fecha"] == hoy else {"fecha": hoy, "intentos": []}


def _flecha(mio, real):
    return "sube" if real > mio else "baja" if real < mio else ""


def comparar(p, real):
    """Cada celda: texto, estado (si, cerca, no) y hacia dónde está el valor real."""

    def igual(texto, a, b, cerca=False):
        return {"texto": texto, "estado": "si" if a == b else "cerca" if cerca else "no"}

    def medida(texto, a, b, margen):
        return igual(texto, a, b, abs(a - b) <= margen * b) | {"flecha": _flecha(a, b)}

    reales = {real.tipo1_id, real.tipo2_id}
    return {
        "pokemon": resumen(p),
        "celdas": [
            igual(p.tipo1.nombre, p.tipo1_id, real.tipo1_id, p.tipo1_id in reales),
            igual(p.tipo2.nombre if p.tipo2 else "Ninguno", p.tipo2_id, real.tipo2_id, p.tipo2_id in reales - {None}),
            igual(p.region, p.generacion, real.generacion) | {"flecha": _flecha(p.generacion, real.generacion)},
            igual(p.get_color_display(), p.color, real.color),
            igual(f"Etapa {p.etapa}", p.etapa, real.etapa) | {"flecha": _flecha(p.etapa, real.etapa)},
            medida(f"{p.altura_m:g} m".replace(".", ","), p.altura, real.altura, 0.25),
            medida(f"{p.peso_kg:g} kg".replace(".", ","), p.peso, real.peso, 0.25),
        ],
    }


def _publico(partida, real):
    vistos = Pokemon.objects.con_tipos().in_bulk(partida["intentos"])
    gano = real.id in partida["intentos"]
    fin = gano or len(partida["intentos"]) >= INTENTOS
    return {
        "filas": [comparar(vistos[i], real) for i in partida["intentos"]],
        "quedan": INTENTOS - len(partida["intentos"]),
        "fin": fin,
        "gano": gano,
        "secreto": resumen(real) if fin else None,
        "fecha": partida["fecha"],
    }


@require_GET
def pagina(request):
    fecha = timezone.localdate()
    return render(
        request,
        "juegos/diario.html",
        {"estado": _publico(_partida(request), secreto(fecha)), "fecha": fecha, "intentos": INTENTOS},
    )


@jugada_json
def jugar(request, datos):
    partida, real = _partida(request), secreto(timezone.localdate())
    if real.id in partida["intentos"] or len(partida["intentos"]) >= INTENTOS:
        raise Jugada("El de hoy ya está jugado. Mañana hay otro.")
    numero = datos.get("numero")
    if not isinstance(numero, int) or not Pokemon.objects.filter(id=numero).exists():
        raise Jugada("Elige un Pokémon de la lista.")
    if numero in partida["intentos"]:
        raise Jugada("Ese ya lo probaste.")
    partida["intentos"].append(numero)
    request.session[SESION] = partida

    salida = _publico(partida, real)
    if salida["gano"]:
        salida["nuevo"] = Coleccion(request).capturar(real.id)
    if salida["fin"] and request.user.is_authenticated:
        ResultadoDiario.objects.get_or_create(
            usuario=request.user,
            fecha=timezone.localdate(),
            defaults={"intentos": len(partida["intentos"]), "ganado": salida["gano"]},
        )
    return salida
