from django.shortcuts import render
from django.views.decorators.http import require_GET

from cuentas.coleccion import Coleccion
from pokedex.models import COLORES, Pokemon

from . import motor
from .ayudas import Jugada, jugada_json, resumen
from .models import PartidaAdivinador

SESION = "adivinador"


@require_GET
def pagina(request):
    total = PartidaAdivinador.objects.count()
    return render(
        request,
        "juegos/adivinador.html",
        {
            "colores": [COLORES[c][1] for c in motor.base().colores],
            "partidas": total,
            "aciertos": round(100 * PartidaAdivinador.objects.filter(acertado=True).count() / total) if total else 0,
        },
    )


def _estado(partida):
    """Decide qué viene ahora y lo deja anotado en la partida."""
    w = motor.pesos(partida["respuestas"], partida["descartados"])
    n = len(partida["respuestas"])
    comun = {"numero": n + 1, "quedan": motor.candidatos_vivos(w), "mapa": motor.mapa(w), "puede_deshacer": n > 0}
    que, valor = motor.decidir(w, partida["respuestas"], n - partida["ultimo_intento"])
    partida["pregunta"], partida["propuesta"] = (valor, None) if que == "pregunta" else (None, valor)
    if que == "pregunta":
        return comun | {"pregunta": motor.base().preguntas[valor].texto}
    return comun | {"propuesta": resumen(Pokemon.objects.con_tipos().get(id=valor))}


def _anotar(request, partida, pokemon, acertado):
    PartidaAdivinador.objects.create(pokemon=pokemon, acertado=acertado, preguntas=len(partida["respuestas"]))
    partida["terminada"] = True
    nuevo = Coleccion(request).capturar(pokemon.id)
    return {"fin": True, "acertado": acertado, "pokemon": resumen(pokemon), "nuevo": nuevo,
            "preguntas": len(partida["respuestas"])}  # fmt: skip


@jugada_json
def jugar(request, datos):
    accion = datos.get("accion")
    if accion == "empezar":
        partida = {"respuestas": [], "descartados": [], "ultimo_intento": 0, "terminada": False}
    else:
        partida = request.session.get(SESION)
        if not partida or partida["terminada"]:
            raise Jugada("La partida ya terminó. Empieza una nueva.")

    if accion == "responder":
        if datos.get("valor") not in list(motor.RESPUESTAS) or not partida["pregunta"]:
            raise Jugada("Esa respuesta no corresponde a la pregunta actual.")
        partida["respuestas"].append([partida["pregunta"], datos["valor"]])
    elif accion == "deshacer":
        if not partida["respuestas"]:
            raise Jugada("Todavía no has respondido nada.")
        partida["respuestas"].pop()
        partida["ultimo_intento"] = min(partida["ultimo_intento"], len(partida["respuestas"]))
    elif accion == "propuesta":
        if not partida["propuesta"]:
            raise Jugada("Todavía no te he propuesto ninguno.")
        if datos.get("valor") == "si":
            real = Pokemon.objects.con_tipos().get(id=partida["propuesta"])
            salida = _anotar(request, partida, real, acertado=True)
            request.session[SESION] = partida
            return salida
        partida["descartados"].append(partida["propuesta"])
        partida["ultimo_intento"] = len(partida["respuestas"])
        if len(partida["descartados"]) >= motor.MAX_INTENTOS or len(partida["respuestas"]) >= motor.MAX_PREGUNTAS:
            partida["pregunta"] = partida["propuesta"] = None
            request.session[SESION] = partida
            return {"rendido": True}
    elif accion == "revelar":
        real = Pokemon.objects.con_tipos().filter(id=datos.get("numero") if isinstance(datos.get("numero"), int) else 0).first()
        if not real:
            raise Jugada("Elige un Pokémon de la lista.")
        salida = _anotar(request, partida, real, acertado=False)
        salida["contradicciones"] = motor.contradicciones(partida["respuestas"], real.id)
        request.session[SESION] = partida
        return salida
    elif accion != "empezar":
        raise Jugada("No se entendió la jugada.")

    salida = _estado(partida)
    request.session[SESION] = partida
    return salida
