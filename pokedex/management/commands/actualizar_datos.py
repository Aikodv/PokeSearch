"""
Descarga los datos públicos de PokeAPI y genera pokedex/datos/pokedex.json.

Solo hace falta cuando salen Pokémon nuevos: el archivo ya viene en el repo.
"""

import csv
import io
import json
import urllib.request
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from django.core.management.base import BaseCommand

ORIGEN = "https://raw.githubusercontent.com/PokeAPI/pokeapi/master/data/v2/csv/"
DESTINO = Path(__file__).resolve().parents[2] / "datos" / "pokedex.json"

ARCHIVOS = """pokemon pokemon_species pokemon_species_names pokemon_species_flavor_text pokemon_types
pokemon_stats pokemon_abilities pokemon_egg_groups pokemon_evolution pokemon_forms pokemon_form_names
pokemon_moves types type_names type_efficacy abilities ability_names ability_flavor_text moves move_names
item_names egg_group_prose pokemon_colors pokemon_shapes pokemon_habitat_names version_groups
location_names""".split()

ES, EN, JA = "7", "9", "1"

COLOR_TIPO = {
    "normal": "#9aa1ab", "fighting": "#c8375d", "flying": "#8aa6e6", "poison": "#9149b5",
    "ground": "#cf7440", "rock": "#bba873", "bug": "#8db524", "ghost": "#5866b0",
    "steel": "#5d8ca3", "fire": "#f9793a", "water": "#4488dd", "grass": "#55ad52",
    "electric": "#f4c51e", "psychic": "#f3657a", "ice": "#6cc9bd", "dragon": "#1c66c4",
    "dark": "#575266", "fairy": "#e88be0",
}  # fmt: skip

INICIALES = {
    1, 4, 7, 152, 155, 158, 252, 255, 258, 387, 390, 393, 495, 498, 501, 650, 653, 656,
    722, 725, 728, 810, 813, 816, 906, 909, 912,
}  # fmt: skip
FOSILES = {*range(138, 143), *range(345, 349), *range(408, 412), *range(564, 568), *range(696, 700), *range(880, 884)}
ULTRAENTES = {*range(793, 800), *range(803, 807)}
PARADOJAS = {*range(984, 996), *range(1005, 1011), *range(1020, 1024)}

# Variantes que solo cambian el dibujo o repiten datos: no aportan a la ficha.
FORMAS_FUERA = ("-totem", "-cap", "-cosplay", "-rock-star", "-belle", "-pop-star", "-phd", "-libre", "-starter",
                "-build", "-mode-", "minior-", "-meteor", "-battle-bond", "-own-tempo", "-power-construct")  # fmt: skip
REGIONALES = {"-alola": "de Alola", "-galar": "de Galar", "-hisui": "de Hisui", "-paldea": "de Paldea"}


def leer(nombre):
    pedido = urllib.request.Request(ORIGEN + nombre + ".csv", headers={"User-Agent": "PokeSearch"})
    with urllib.request.urlopen(pedido, timeout=90) as r:
        return nombre, list(csv.DictReader(io.StringIO(r.read().decode("utf-8"))))


def entero(v):
    return int(v) if v not in ("", None) else None


def limpio(texto):
    return " ".join(texto.replace("\u00ad", "").split())


def contraste(color):
    """Texto oscuro o blanco, el que se lea mejor sobre ese color."""
    canales = [int(color[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    r, g, b = (c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in canales)
    luz = 0.2126 * r + 0.7152 * g + 0.0722 * b
    return "#ffffff" if 1.05 / (luz + 0.05) >= 4.5 else "#101c3d"


class Constructor:
    def __init__(self, tablas):
        self.t = tablas

    def nombres(self, tabla, clave, idioma=ES, campo="name", col="local_language_id"):
        return {f[clave]: limpio(f[campo]) for f in self.t[tabla] if f[col] == idioma and f[campo]}

    def textos(self, tabla, clave, orden):
        """El texto en español de la versión más reciente."""
        mejor = {}
        for f in self.t[tabla]:
            if f["language_id"] == ES:
                n = int(f[orden])
                if n >= mejor.get(f[clave], (-1, ""))[0]:
                    mejor[f[clave]] = (n, limpio(f["flavor_text"]))
        return {k: v[1] for k, v in mejor.items()}

    def condicion(self, e):
        obj, mov, tipo, esp, lugar = self.objetos, self.movs, self.tipos_es, self.especies_es, self.lugares
        disparo, extra = e["evolution_trigger_id"], []
        veces = e["minimum_move_count"]
        base = {
            "1": f"Nivel {e['minimum_level']}" if e["minimum_level"] else "Subir de nivel",
            "2": "Intercambio",
            "3": obj.get(e["trigger_item_id"], "Objeto evolutivo"),
            "4": "Nivel 20, con un espacio libre en el equipo y una Poké Ball",
            "5": "Girar con un confite equipado",
            "6": "Torre de lo Siniestro",
            "7": "Torre del Agua",
            "8": "Tres golpes críticos en un combate",
            "10": "Subir de nivel durante un combate",
            "9": f"Recibir {e['minimum_damage_taken']} de daño y pasar por un lugar especial",
            "13": f"Perder {e['minimum_damage_taken']} PS por retroceso",
            "15": "Vencer a tres Bisharp líderes",
            "16": "Reunir 999 monedas de Gimmighoul",
            "17": "400 caramelos de Meltan en Pokémon GO",
        }.get(disparo, "Condición especial")
        if disparo in ("11", "12", "14") and e["used_move_id"]:
            base = f"Usar {mov[e['used_move_id']]}" + (f" {veces} veces" if veces else "")
        if e["minimum_happiness"]:
            extra.append("con amistad alta")
        if e["minimum_affection"]:
            extra.append("con mucho cariño")
        if e["minimum_beauty"]:
            extra.append("con belleza alta")
        if e["held_item_id"]:
            extra.append(f"con {obj[e['held_item_id']]} equipado")
        if e["known_move_id"]:
            extra.append(f"sabiendo {mov[e['known_move_id']]}")
        if e["known_move_type_id"]:
            extra.append(f"sabiendo un movimiento de tipo {tipo[e['known_move_type_id']]}")
        if e["party_species_id"]:
            extra.append(f"con {esp[e['party_species_id']]} en el equipo")
        if e["party_type_id"]:
            extra.append(f"con un tipo {tipo[e['party_type_id']]} en el equipo")
        if e["trade_species_id"]:
            extra.append(f"por {esp[e['trade_species_id']]}")
        if e["location_id"] and lugar.get(e["location_id"]):
            extra.append(f"en {lugar[e['location_id']]}")
        if e["relative_physical_stats"]:
            extra.append({"1": "con más Ataque que Defensa", "-1": "con más Defensa que Ataque"}.get(
                e["relative_physical_stats"], "con Ataque y Defensa iguales"))  # fmt: skip
        if e["minimum_steps"]:
            extra.append(f"tras caminar {e['minimum_steps']} pasos juntos")
        if e["needs_overworld_rain"] == "1":
            extra.append("con lluvia")
        if e["turn_upside_down"] == "1":
            extra.append("con la consola al revés")
        if e["gender_id"]:
            extra.append("si es hembra" if e["gender_id"] == "1" else "si es macho")
        if e["time_of_day"]:
            extra.append({"day": "de día", "night": "de noche", "dusk": "al atardecer"}.get(e["time_of_day"], ""))
        if disparo == "5":
            extra = []
        return " ".join([base, *filter(None, extra)])

    def evoluciones(self, formas_base):
        """Una condición por especie: la de la forma normal, y si no hay, la primera."""
        porque = defaultdict(list)
        for e in self.t["pokemon_evolution"]:
            porque[e["evolved_species_id"]].append(e)
        salida = {}
        for especie, filas in porque.items():
            def puntaje(e):
                normal = all(not e[c] or e[c] in formas_base for c in ("required_pokemon_form_id", "evolved_pokemon_form_id"))
                return (normal, e["is_default"] == "1", not e["location_id"], int(e["version_group_id"]))

            mejor = max(filas, key=puntaje)
            iguales = [e for e in filas if puntaje(e) == puntaje(mejor)]
            if len({e["gender_id"] for e in iguales}) > 1:  # vale para cualquier género
                iguales = [e | {"gender_id": ""} for e in iguales]
            salida[especie] = " o ".join(dict.fromkeys(self.condicion(e) for e in iguales[:2]))[:250]
        return salida

    def construir(self):
        t = self.t
        self.objetos = self.nombres("item_names", "item_id")
        self.movs = self.nombres("move_names", "move_id")
        self.tipos_es = self.nombres("type_names", "type_id")
        self.especies_es = self.nombres("pokemon_species_names", "pokemon_species_id")
        self.lugares = self.nombres("location_names", "location_id")

        tipos = [f for f in t["types"] if f["identifier"] in COLOR_TIPO]
        validos = {f["id"] for f in tipos}

        por_pokemon = {k: defaultdict(list) for k in ("tipos", "stats", "habilidades")}
        for f in sorted(t["pokemon_types"], key=lambda f: int(f["slot"])):
            por_pokemon["tipos"][f["pokemon_id"]].append(int(f["type_id"]))
        for f in sorted(t["pokemon_stats"], key=lambda f: int(f["stat_id"])):
            if int(f["stat_id"]) <= 6:
                por_pokemon["stats"][f["pokemon_id"]].append(int(f["base_stat"]))
        for f in sorted(t["pokemon_abilities"], key=lambda f: int(f["slot"])):
            por_pokemon["habilidades"][f["pokemon_id"]].append([int(f["ability_id"]), int(f["is_hidden"])])

        # Movimientos por nivel del juego más reciente en que aparece cada Pokémon.
        orden_version = {f["id"]: int(f["order"]) for f in t["version_groups"]}
        niveles = defaultdict(lambda: defaultdict(set))
        for f in t["pokemon_moves"]:
            if f["pokemon_move_method_id"] == "1" and int(f["pokemon_id"]) < 10000:
                niveles[f["pokemon_id"]][orden_version[f["version_group_id"]]].add((int(f["level"]), int(f["move_id"])))
        movimientos = {p: sorted(v[max(v)]) for p, v in niveles.items()}
        usados = {str(m) for filas in movimientos.values() for _, m in filas}

        grupos_es = self.nombres("egg_group_prose", "egg_group_id")
        grupos = defaultdict(list)
        for f in t["pokemon_egg_groups"]:
            grupos[f["species_id"]].append(grupos_es[f["egg_group_id"]])

        formas_base = {f["id"] for f in t["pokemon_forms"] if int(f["pokemon_id"]) < 10000}
        condiciones = self.evoluciones(formas_base)
        especies = {f["id"]: f for f in t["pokemon_species"]}
        con_hijos = {f["evolves_from_species_id"] for f in especies.values()}
        iniciales = {especies[str(i)]["evolution_chain_id"] for i in INICIALES}

        def etapa(e):
            padre = e["evolves_from_species_id"]
            return 1 + etapa(especies[padre]) if padre else 1

        es, en, ja = (self.nombres("pokemon_species_names", "pokemon_species_id", i) for i in (ES, EN, JA))
        genero = self.nombres("pokemon_species_names", "pokemon_species_id", campo="genus")
        relato = self.textos("pokemon_species_flavor_text", "species_id", "version_id")
        colores = {f["id"]: f["identifier"] for f in t["pokemon_colors"]}
        cuerpos = {f["id"]: f["identifier"] for f in t["pokemon_shapes"]}
        habitats = self.nombres("pokemon_habitat_names", "pokemon_habitat_id")

        nombre_forma = {f["pokemon_form_id"]: limpio(f["form_name"]) for f in t["pokemon_form_names"]
                        if f["local_language_id"] == ES and f["form_name"]}  # fmt: skip
        forma_de = {f["pokemon_id"]: f["id"] for f in t["pokemon_forms"] if f["is_default"] == "1"}

        pokemon, formas = [], []
        for p in t["pokemon"]:
            e, pid = especies[p["species_id"]], p["id"]
            comun = {
                "id": int(pid), "slug": p["identifier"], "altura": int(p["height"]), "peso": int(p["weight"]),
                "tipos": por_pokemon["tipos"][pid], "stats": por_pokemon["stats"][pid],
            }  # fmt: skip
            if p["is_default"] == "1":
                n = int(e["id"])
                pokemon.append(comun | {
                    "slug": e["identifier"], "nombre": es[e["id"]], "en": en[e["id"]], "ja": ja[e["id"]],
                    "categoria": genero.get(e["id"], ""), "descripcion": relato[e["id"]],
                    "generacion": int(e["generation_id"]), "color": colores[e["color_id"]],
                    "cuerpo": cuerpos.get(e["shape_id"], ""), "habitat": habitats.get(e["habitat_id"], ""),
                    "marcas": [m for m, si in {
                        "legendario": e["is_legendary"] == "1", "mitico": e["is_mythical"] == "1",
                        "bebe": e["is_baby"] == "1", "inicial": e["evolution_chain_id"] in iniciales,
                        "fosil": n in FOSILES, "ultraente": n in ULTRAENTES, "paradoja": n in PARADOJAS,
                    }.items() if si],
                    "cadena": int(e["evolution_chain_id"]), "padre": entero(e["evolves_from_species_id"]),
                    "etapa": etapa(e), "final": e["id"] not in con_hijos, "condicion": condiciones.get(e["id"], ""),
                    "captura": int(e["capture_rate"]), "hembra": int(e["gender_rate"]),
                    "huevo": grupos[e["id"]], "habilidades": por_pokemon["habilidades"][pid],
                    "movimientos": movimientos.get(pid, []),
                })  # fmt: skip
                continue

            slug = p["identifier"]
            if any(x in slug for x in FORMAS_FUERA) or len(comun["stats"]) != 6 or not comun["tipos"]:
                continue
            region = next((v for k, v in REGIONALES.items() if k in slug), None)
            propio = nombre_forma.get(forma_de.get(pid, ""), "")
            base = es[e["id"]]
            resto = slug.removeprefix(e["identifier"]).strip("-").replace("-", " ").title()
            if "-mega" in slug:
                clase, nombre = "mega", f"Mega-{base}" + (f" {slug[-1].upper()}" if slug[-2:] in ("-x", "-y", "-z") else "")
            elif slug.endswith("-gmax"):
                clase, nombre = "gigamax", f"{base} Gigamax"
            elif region:
                clase, nombre = "regional", f"{base} {region}"
                if propio and region.split()[-1] not in propio:
                    nombre += f" ({propio})"
            else:
                clase, nombre = "otra", f"{base} ({propio or resto})"
            formas.append(comun | {"pokemon": int(e["id"]), "nombre": nombre, "clase": clase})

        hab_es, hab_en = self.nombres("ability_names", "ability_id"), {f["id"]: f["identifier"] for f in t["abilities"]}
        hab_txt = self.textos("ability_flavor_text", "ability_id", "version_group_id")
        hab_usadas = {str(h) for p in pokemon for h, _ in p["habilidades"]}
        clases = {"1": "estado", "2": "fisico", "3": "especial"}
        return {
            "tipos": [{"id": int(f["id"]), "slug": f["identifier"], "nombre": self.tipos_es[f["id"]],
                       "color": COLOR_TIPO[f["identifier"]], "tinta": contraste(COLOR_TIPO[f["identifier"]])}
                      for f in tipos],
            "efectividad": [[int(f["damage_type_id"]), int(f["target_type_id"]), int(f["damage_factor"])]
                            for f in t["type_efficacy"] if {f["damage_type_id"], f["target_type_id"]} <= validos],
            "habilidades": [{"id": int(h), "slug": hab_en[h], "nombre": hab_es.get(h, hab_en[h].replace("-", " ").title()),
                             "descripcion": hab_txt.get(h, "")} for h in sorted(hab_usadas, key=int)],
            "movimientos": [{"id": int(f["id"]), "slug": f["identifier"], "nombre": self.movs[f["id"]],
                             "tipo": int(f["type_id"]), "clase": clases[f["damage_class_id"]],
                             "potencia": entero(f["power"]), "precision": entero(f["accuracy"]), "pp": entero(f["pp"])}
                            for f in t["moves"] if f["id"] in usados and f["type_id"] in validos],
            "pokemon": sorted(pokemon, key=lambda p: p["id"]),
            "formas": sorted(formas, key=lambda f: f["id"]),
        }  # fmt: skip


class Command(BaseCommand):
    help = "Descarga los datos de PokeAPI y regenera pokedex/datos/pokedex.json"

    def handle(self, **opciones):
        self.stdout.write("Descargando datos de PokeAPI...")
        with ThreadPoolExecutor(8) as hilos:
            tablas = dict(hilos.map(leer, ARCHIVOS))
        datos = Constructor(tablas).construir()
        DESTINO.write_text(json.dumps(datos, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        resumen = ", ".join(f"{len(v)} {k}" for k, v in datos.items())
        self.stdout.write(self.style.SUCCESS(f"Listo ({DESTINO.stat().st_size / 1e6:.1f} MB): {resumen}"))
