"""
El adivinador.

En 2022 las preguntas iban siempre en el mismo orden (tipo, color, generación...)
y una sola respuesta equivocada arruinaba la partida. Ahora cada Pokémon tiene
una probabilidad, y cada respuesta la sube o la baja sin descartar a nadie del
todo. La siguiente pregunta es la que más información entrega en ese momento
(la que mejor parte en dos lo que queda), así que aguanta errores y "no sé".
"""

import math
import random
from dataclasses import dataclass
from functools import cache
from operator import mul

from django.db.models import Count

from pokedex.models import COLORES, REGIONES, Pokemon, normalizar
from pokedex.tipos import todos

from .models import PartidaAdivinador

# Cuánto pesa cada respuesta: 1 es "seguro que sí", 0 es "seguro que no".
RESPUESTAS = {"si": 1.0, "creo_si": 0.75, "no_se": None, "creo_no": 0.25, "no": 0.0}

SEGURO = 0.72  # probabilidad con la que se anima a adivinar
MIN_PREGUNTAS = 5
MAX_PREGUNTAS = 28
MAX_INTENTOS = 4


@dataclass
class Pregunta:
    id: str
    texto: str
    prob: list  # para cada Pokémon, probabilidad de que la respuesta sea "sí"
    gracia: float = 1.0  # preguntas más entretenidas primero

    def __post_init__(self):
        self.entropia = [_h(x) for x in self.prob]


def _h(p):
    """Entropía de un sí/no, en bits."""
    return 0.0 if p <= 0 or p >= 1 else -(p * math.log2(p) + (1 - p) * math.log2(1 - p))


def _hecho(pokemon, condicion, error=0.03):
    return [1 - error if condicion(p) else error for p in pokemon]


def _umbral(pokemon, valor, corte, ancho=0.12):
    """Cerca del corte la gente duda: la probabilidad sube de a poco, no de golpe."""
    return [
        min(0.97, max(0.03, 1 / (1 + math.exp(-math.log(max(valor(p), 0.1) / corte) / ancho)))) for p in pokemon
    ]


def _preguntas(ps):
    def q(id, texto, prob, gracia=1.0):
        lista.append(Pregunta(id, texto, prob, gracia))

    lista = []
    for t in todos():
        q(f"tipo-{t.slug}", f"¿Es de tipo {t.nombre}?", _hecho(ps, lambda p, t=t: t in p.tipos))
    for slug, (nombre, _) in COLORES.items():
        q(f"color-{slug}", f"¿Su color principal es el {nombre.lower()}?", _hecho(ps, lambda p, c=slug: p.color == c, 0.12))
    for n, region in REGIONES.items():
        q(f"gen-{n}", f"¿Apareció por primera vez en {region}, la región de la {n}.ª generación?",
          _hecho(ps, lambda p, n=n: p.generacion == n, 0.05), 0.95)  # fmt: skip
    for n in (2, 3, 4, 5, 6, 7):
        q(f"hasta-gen-{n}", f"¿Ya existía en la {n}.ª generación ({REGIONES[n]}) o antes?",
          _hecho(ps, lambda p, n=n: p.generacion <= n, 0.05), 0.95)  # fmt: skip

    q("dos-tipos", "¿Tiene dos tipos?", _hecho(ps, lambda p: p.tipo2_id, 0.06))
    q("evoluciona", "¿Puede evolucionar a otro Pokémon?", _hecho(ps, lambda p: not p.es_final))
    q("viene-de", "¿Es la evolución de otro Pokémon?", _hecho(ps, lambda p: p.etapa > 1))
    q("etapa-3", "¿Es la tercera etapa de su línea evolutiva?", _hecho(ps, lambda p: p.etapa == 3, 0.04))
    q("solo", "¿Es un Pokémon sin evoluciones ni preevoluciones?", _hecho(ps, lambda p: p.es_final and p.etapa == 1))
    q("piedra", "¿Evoluciona a partir de otro usando una piedra evolutiva?",
      _hecho(ps, lambda p: p.condicion.startswith("Piedra"), 0.05))  # fmt: skip
    q("intercambio", "¿Hay que intercambiarlo para obtenerlo por evolución?",
      _hecho(ps, lambda p: "Intercambio" in p.condicion, 0.05))  # fmt: skip
    q("amistad", "¿Su preevolución evoluciona por amistad?", _hecho(ps, lambda p: "amistad" in p.condicion, 0.05))

    q("legendario", "¿Es legendario?", _hecho(ps, lambda p: p.es_legendario, 0.04))
    q("mitico", "¿Es un Pokémon mítico, de los que se reparten en eventos?", _hecho(ps, lambda p: p.es_mitico, 0.05))
    q("inicial", "¿Es uno de los iniciales, o la evolución de uno?", _hecho(ps, lambda p: p.es_inicial, 0.02))
    q("bebe", "¿Es un Pokémon bebé?", _hecho(ps, lambda p: p.es_bebe, 0.04))
    q("fosil", "¿Se revive a partir de un fósil?", _hecho(ps, lambda p: p.es_fosil, 0.03))
    q("ultraente", "¿Es un Ultraente?", _hecho(ps, lambda p: p.es_ultraente, 0.03))
    q("paradoja", "¿Es un Pokémon Paradoja, del pasado o del futuro?", _hecho(ps, lambda p: p.es_paradoja, 0.03))
    q("mega", "¿Tiene Megaevolución?", _hecho(ps, lambda p: p.tiene_mega, 0.08))
    q("gigamax", "¿Tiene forma Gigamax?", _hecho(ps, lambda p: p.tiene_gigamax, 0.06))
    q("regional", "¿Tiene una forma regional, como las de Alola o Galar?", _hecho(ps, lambda p: p.tiene_regional, 0.08))
    q("sin-genero", "¿Es de los que no tienen género?", _hecho(ps, lambda p: p.ratio_hembra == -1, 0.08))
    q("un-genero", "¿Existe solo como macho o solo como hembra?", _hecho(ps, lambda p: p.ratio_hembra in (0, 8), 0.06))

    for slug, texto in {
        "quadruped": "¿Camina en cuatro patas?",
        "fish": "¿Tiene cuerpo de pez?",
        "squiggle": "¿Tiene cuerpo largo, como una serpiente?",
        "ball": "¿Es básicamente una cabeza o una bola?",
        "armor": "¿Tiene cuerpo de insecto o de crustáceo?",
        "tentacles": "¿Tiene tentáculos o muchas patas?",
        "heads": "¿Son varios cuerpos o varias cabezas juntas?",
    }.items():
        q(f"cuerpo-{slug}", texto, _hecho(ps, lambda p, s=slug: p.cuerpo == s, 0.1))
    q("cuerpo-alas", "¿Tiene alas grandes?", _hecho(ps, lambda p: p.cuerpo in ("wings", "bug-wings"), 0.14))
    q("cuerpo-de-pie", "¿Se para en dos piernas?", _hecho(ps, lambda p: p.cuerpo in ("humanoid", "upright"), 0.12))
    q("cuerpo-cola", "¿Se para en dos piernas y además tiene cola?", _hecho(ps, lambda p: p.cuerpo == "upright", 0.15))
    q("planta", "¿Se parece a una planta, una flor o un hongo?", _hecho(ps, lambda p: "Planta" in p.grupos_huevo, 0.12))
    q("mineral", "¿Está hecho de piedra, metal o es un objeto?", _hecho(ps, lambda p: "Mineral" in p.grupos_huevo, 0.15))
    q("amorfo", "¿Su cuerpo es como un gas, una sombra o una gelatina?",
      _hecho(ps, lambda p: "Amorfo" in p.grupos_huevo, 0.15))  # fmt: skip
    q("dragon-huevo", "¿Tiene aspecto de dragón o de reptil?", _hecho(ps, lambda p: "Dragón" in p.grupos_huevo, 0.18))

    for m in (0.4, 0.7, 1, 1.5, 2):
        q(f"altura-{m}", f"¿Mide más de {m:g} m?".replace(".", ","), _umbral(ps, lambda p: p.altura_m, m))
    q("altura-3", "¿Es enorme, de más de 3 metros?", _umbral(ps, lambda p: p.altura_m, 3))
    for kg in (5, 15, 30, 60, 100, 200):
        q(f"peso-{kg}", f"¿Pesa más de {kg} kg?", _umbral(ps, lambda p: p.peso_kg, kg, 0.16), 0.9)
    q("rapido", "¿Es de los más rápidos en combate?", _umbral(ps, lambda p: p.velocidad, 95, 0.07), 0.8)
    q("aguanta", "¿Destaca por su defensa?", _umbral(ps, lambda p: p.defensa, 100, 0.07), 0.8)
    q("fuerte", "¿Es de los más fuertes en estadísticas?", _umbral(ps, lambda p: p.total, 515, 0.04), 0.85)

    # Las del nombre son infalibles pero le quitan gracia: quedan para el final.
    inicial = {p.id: normalizar(p.nombre)[0] for p in ps}
    largo = {p.id: len(normalizar(p.nombre).replace(" ", "")) for p in ps}
    for letra in "CFILPST":
        q(f"letra-{letra}", f"¿Su nombre empieza con una letra entre la A y la {letra}?",
          _hecho(ps, lambda p, x=letra.lower(): inicial[p.id] <= x, 0.02), 0.55)  # fmt: skip
    for n in (6, 7, 8, 9):
        q(f"largo-{n}", f"¿Su nombre tiene más de {n} letras?", _hecho(ps, lambda p, n=n: largo[p.id] > n, 0.03), 0.5)
    q("vocal", "¿Su nombre termina en vocal?", _hecho(ps, lambda p: normalizar(p.nombre)[-1] in "aeiou", 0.02), 0.5)
    return lista


@dataclass
class Base:
    ids: list
    preguntas: dict
    posicion: dict
    colores: list


@cache
def base():
    ps = list(Pokemon.objects.con_tipos())
    return Base(
        ids=[p.id for p in ps],
        preguntas={q.id: q for q in _preguntas(ps)},
        posicion={p.id: i for i, p in enumerate(ps)},
        colores=[p.color for p in ps],
    )


def popularidad():
    """Punto de partida: los que la gente más elige arrancan con algo de ventaja."""
    veces = dict(PartidaAdivinador.objects.values_list("pokemon").annotate(n=Count("id")))
    return [1 + math.log1p(veces.get(i, 0)) for i in base().ids]


def pesos(respuestas, descartados, inicio=None):
    """Probabilidad de cada Pokémon según lo respondido (suma 1)."""
    b = base()
    w = list(inicio or popularidad())
    for pregunta, valor in respuestas:
        v = RESPUESTAS[valor]
        if v is not None:
            w = [x * (v * p + (1 - v) * (1 - p)) for x, p in zip(w, b.preguntas[pregunta].prob, strict=True)]
    for numero in descartados:
        w[b.posicion[numero]] = 0.0
    total = sum(w)
    return [x / total for x in w] if total else [1 / len(w)] * len(w)


def siguiente_pregunta(w, hechas, azar=random):
    """La pregunta que más reduce la incertidumbre. Al principio varía un poco para no repetirse."""
    puntajes = []
    for q in base().preguntas.values():
        if q.id not in hechas:
            informacion = _h(sum(map(mul, w, q.prob))) - sum(map(mul, w, q.entropia))
            puntajes.append((informacion * q.gracia, q.id))
    if not puntajes:
        return None
    puntajes.sort(reverse=True)
    if len(hechas) < 3:
        return azar.choice(puntajes[:4])[1]
    return puntajes[0][1]


def candidatos_vivos(w):
    """Entre cuántos Pokémon está dudando de verdad."""
    return max(1, round(2 ** sum(-x * math.log2(x) for x in w if x > 0)))


def mapa(w):
    """Un dígito del 0 al 9 por Pokémon, para dibujar cómo se van apagando."""
    tope = max(w)
    return "".join(str(round(9 * math.sqrt(x / tope))) for x in w)


def decidir(w, respuestas, desde_ultimo_intento, azar=random):
    """('propuesta', número) si ya se anima, o ('pregunta', id)."""
    mejor = max(range(len(w)), key=w.__getitem__)
    n = len(respuestas)
    listo = w[mejor] >= SEGURO and n >= MIN_PREGUNTAS and desde_ultimo_intento >= 1
    pregunta = None if n >= MAX_PREGUNTAS else siguiente_pregunta(w, {q for q, _ in respuestas}, azar)
    if listo or pregunta is None:
        return "propuesta", base().ids[mejor]
    return "pregunta", pregunta


def contradicciones(respuestas, numero):
    """Respuestas que no calzan con el Pokémon real, para explicar por qué falló."""
    b, fallos = base(), []
    for pregunta, valor in respuestas:
        q = b.preguntas[pregunta]
        real = q.prob[b.posicion[numero]]
        if valor in ("si", "creo_si") and real < 0.25:
            fallos.append({"pregunta": q.texto, "dijiste": "sí", "era": "no"})
        elif valor in ("no", "creo_no") and real > 0.75:
            fallos.append({"pregunta": q.texto, "dijiste": "no", "era": "sí"})
    return fallos
