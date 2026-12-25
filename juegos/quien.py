"""
¿Quién es ese Pokémon?

La respuesta vive en la sesión del servidor. El navegador solo recibe una ficha
al azar para pedir la silueta o el grito, así que no se puede hacer trampa
mirando la dirección de la imagen (en 2022 el nombre venía en la página).
"""

import random
import secrets
import time

from django.http import Http404, HttpResponse
from django.shortcuts import render
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

from cuentas.coleccion import Coleccion
from pokedex import arte
from pokedex.models import REGIONES, Pokemon

from .ayudas import Jugada, jugada_json, resumen
from .models import Puntaje

VIDAS = 3
SALAS = ("portada", "quien")
PISTAS = 3


@require_GET
def pagina(request):
    return render(request, "juegos/quien.html", {"regiones": REGIONES.items(), "vidas": range(VIDAS)})


def _nueva_ronda(partida):
    qs = Pokemon.objects.con_tipos()
    if partida["gens"]:
        qs = qs.filter(generacion__in=partida["gens"])
    ids = list(qs.values_list("id", flat=True))
    if len(partida["vistos"]) >= len(ids):
        partida["vistos"] = []
    real = Pokemon.objects.con_tipos().get(id=random.choice(sorted(set(ids) - set(partida["vistos"]))))
    partida["vistos"].append(real.id)

    opciones = []
    if partida["modo"] == "opciones":
        # Distractores parecidos: de los mismos tipos primero, para que no sea regalado.
        parecidos = list(qs.filter(tipo1=real.tipo1).exclude(id=real.id).order_by("?")[:2])
        fuera = [real.id, *(p.id for p in parecidos)]
        parecidos += list(qs.exclude(id__in=fuera).order_by("?")[: 3 - len(parecidos)])
        opciones = [real.nombre, *(p.nombre for p in parecidos)]
        random.shuffle(opciones)

    partida |= {
        "ficha": secrets.token_urlsafe(9),
        "numero": real.id,
        "opciones": opciones,
        "pistas": 0,
        "inicio": time.time(),
        "respondida": False,
        "ronda": partida["ronda"] + 1,
    }
    return partida


def _marcador(partida):
    return {k: partida[k] for k in ("puntos", "racha", "vidas", "aciertos", "ronda", "terminada")}


def _ronda_publica(partida):
    ruta = "grito_oculto" if partida["reto"] == "grito" else "silueta"
    return _marcador(partida) | {
        "reto": partida["reto"],
        "modo": partida["modo"],
        "medio": reverse(ruta, args=[partida["ficha"]]),
        "opciones": partida["opciones"],
        "pistas_quedan": PISTAS - partida["pistas"],
    }


def _pista(p, cual):
    return [
        f"Es de tipo {' y '.join(t.nombre for t in p.tipos)}.",
        f"Es el {p.categoria}, de {p.region}.",
        f"Su nombre empieza con {p.nombre[0]} y tiene {sum(c.isalnum() for c in p.nombre)} letras.",
    ][cual]


@jugada_json
def jugar(request, datos):
    sala = datos.get("sala")
    if sala not in SALAS:
        raise Jugada("No se entendió la jugada.")
    llave, accion = f"quien_{sala}", datos.get("accion")

    if accion == "nueva":
        gens = datos.get("gens") if isinstance(datos.get("gens"), list) else []
        partida = _nueva_ronda(
            {
                "modo": "escribir" if datos.get("modo") == "escribir" else "opciones",
                "reto": "grito" if datos.get("reto") == "grito" else "silueta",
                "gens": [g for g in gens if isinstance(g, int) and g in REGIONES],
                "puntos": 0, "racha": 0, "mejor": 0, "aciertos": 0, "vidas": VIDAS, "ronda": 0,
                "vistos": [], "terminada": False, "guardada": False,
            }  # fmt: skip
        )
        request.session[llave] = partida
        return _ronda_publica(partida)

    partida = request.session.get(llave)
    if not partida:
        raise Jugada("No hay una partida en curso. Empieza una nueva.")

    if accion == "siguiente":
        if partida["terminada"]:
            raise Jugada("La partida ya terminó. Empieza una nueva.")
        if partida["respondida"]:
            _nueva_ronda(partida)
        salida = _ronda_publica(partida)

    elif accion == "pista":
        if partida["respondida"] or partida["pistas"] >= PISTAS:
            raise Jugada("No quedan pistas para este Pokémon.")
        real = Pokemon.objects.con_tipos().get(id=partida["numero"])
        salida = {"pista": _pista(real, partida["pistas"])}
        partida["pistas"] += 1
        salida["pistas_quedan"] = PISTAS - partida["pistas"]

    elif accion == "responder":
        if partida["respondida"]:
            raise Jugada("Ese Pokémon ya lo respondiste.")
        real = Pokemon.objects.con_tipos().get(id=partida["numero"])
        acierto = real.acepta(str(datos.get("texto") or "")[:60])
        ganados, nuevo = 0, False
        if acierto:
            partida["racha"] += 1
            partida["aciertos"] += 1
            partida["mejor"] = max(partida["mejor"], partida["racha"])
            rapidez = max(0, 50 - int(3 * (time.time() - partida["inicio"])))
            ganados = 100 + rapidez + 10 * min(partida["racha"] - 1, 10) - 30 * partida["pistas"]
            ganados = round(ganados * (2 if partida["modo"] == "escribir" else 1))
            partida["puntos"] += ganados
            nuevo = Coleccion(request).capturar(real.id)
        else:
            partida["racha"] = 0
            partida["vidas"] -= 1
            partida["terminada"] = partida["vidas"] == 0
        partida["respondida"] = True
        salida = _marcador(partida) | {"acierto": acierto, "ganados": ganados, "nuevo": nuevo, "pokemon": resumen(real)}
        if partida["terminada"]:
            salida["mejor"] = partida["mejor"]
            salida["puesto"] = Puntaje.objects.filter(reto=partida["reto"], puntos__gt=partida["puntos"]).count() + 1

    elif accion == "guardar":
        if not partida["terminada"] or partida["guardada"] or not partida["puntos"]:
            raise Jugada("Este puntaje no se puede guardar.")
        usuario = request.user if request.user.is_authenticated else None
        nombre = usuario.username if usuario else " ".join(str(datos.get("nombre") or "").encode("utf-8", "ignore").decode().split())
        if not nombre:
            raise Jugada("Escribe un nombre para el ranking.")
        Puntaje.objects.create(
            reto=partida["reto"], usuario=usuario, nombre=nombre[:20], puntos=partida["puntos"],
            aciertos=partida["aciertos"], mejor_racha=partida["mejor"],
        )  # fmt: skip
        partida["guardada"] = True
        salida = {"guardado": True}
    else:
        raise Jugada("No se entendió la jugada.")

    request.session[llave] = partida
    return salida


def _numero_de(request, ficha):
    for sala in SALAS:
        partida = request.session.get(f"quien_{sala}")
        if partida and secrets.compare_digest(partida["ficha"].encode(), ficha.encode()):
            return partida["numero"]
    raise Http404


@never_cache
@require_GET
def silueta(request, ficha):
    try:
        return HttpResponse(arte.silueta(_numero_de(request, ficha)).read_bytes(), content_type="image/webp")
    except arte.ArteNoDisponible:
        return HttpResponse(status=502)


@never_cache
@require_GET
def grito_oculto(request, ficha):
    try:
        return HttpResponse(arte.grito(_numero_de(request, ficha)).read_bytes(), content_type="audio/ogg")
    except arte.ArteNoDisponible:
        return HttpResponse(status=502)


@require_GET
def ranking(request):
    return render(
        request,
        "juegos/ranking.html",
        {"tablas": [(r.label, Puntaje.objects.filter(reto=r)[:10]) for r in Puntaje.Reto]},
    )
