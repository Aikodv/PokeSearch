"""Cálculos de la tabla de tipos."""

from functools import cache

from .models import Efectividad, Tipo


@cache
def todos():
    return list(Tipo.objects.all())


@cache
def tabla():
    """{(atacante, defensor): multiplicador}"""
    return {(e.atacante_id, e.defensor_id): e.factor / 100 for e in Efectividad.objects.all()}


def multiplicador(atacante, defensores):
    total = 1.0
    for d in defensores:
        total *= tabla()[atacante.id, d.id]
    return total


GRUPOS = [
    (4, "×4", "Muy débil"),
    (2, "×2", "Débil"),
    (0.5, "×½", "Resiste"),
    (0.25, "×¼", "Resiste mucho"),
    (0, "×0", "Inmune"),
]


def defensas(defensores):
    """Cuánto daño recibe esta combinación de tipos, agrupado por multiplicador."""
    grupos = [
        {
            "signo": signo,
            "texto": texto,
            "factor": f,
            "tipos": [t for t in todos() if multiplicador(t, defensores) == f],
        }
        for f, signo, texto in GRUPOS
    ]
    return [g for g in grupos if g["tipos"]]


def mejor_ataque(atacante, defensor):
    """El mejor multiplicador que consigue un Pokémon con ataques de sus propios tipos."""
    return max(((multiplicador(t, defensor.tipos), t) for t in atacante.tipos), key=lambda x: x[0])


def analizar_equipo(equipo):
    """Para cada tipo atacante: cuántos del equipo sufren, resisten o le pegan fuerte."""
    filas = []
    for t in todos():
        recibidos = [multiplicador(t, p.tipos) for p in equipo]
        filas.append(
            {
                "tipo": t,
                "recibidos": recibidos,
                "debiles": sum(m > 1 for m in recibidos),
                "resisten": sum(m < 1 for m in recibidos),
                "cubierto": any(multiplicador(propio, [t]) > 1 for p in equipo for propio in p.tipos),
            }
        )
    for f in filas:
        f["peligro"] = f["debiles"] >= 2 and f["debiles"] > f["resisten"]
    return filas
