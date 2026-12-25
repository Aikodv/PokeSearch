"""Pasa pokedex/datos/pokedex.json a la base de datos."""

import json
from pathlib import Path

from django.db import transaction

from .models import Efectividad, Forma, Habilidad, HabilidadPokemon, Movimiento, Pokemon, Tipo, normalizar

DATOS = Path(__file__).resolve().parent / "datos" / "pokedex.json"
STATS = ("ps", "ataque", "defensa", "ataque_esp", "defensa_esp", "velocidad")


def guardar(modelo, objetos):
    """Inserta o actualiza sin borrar, para no perder favoritos ni partidas."""
    campos = [c.name for c in modelo._meta.concrete_fields if not c.primary_key]
    modelo.objects.bulk_create(
        objetos, batch_size=200, update_conflicts=True, unique_fields=["id"], update_fields=campos
    )


def textos_de_busqueda(p):
    """Todas las formas de escribir el nombre: 'mr mime' y también 'mrmime'."""
    nombres = [normalizar(n) for n in (p["nombre"], p["en"], p["slug"])]
    return " ".join(dict.fromkeys([*nombres, *(n.replace(" ", "") for n in nombres)]))


def combate(d):
    tipos = [*d["tipos"], None][:2]
    return {
        "nombre": d["nombre"],
        "tipo1_id": tipos[0],
        "tipo2_id": tipos[1],
        "altura": d["altura"],
        "peso": d["peso"],
        "total": sum(d["stats"]),
        **dict(zip(STATS, d["stats"], strict=True)),
    }


@transaction.atomic
def cargar():
    datos = json.loads(DATOS.read_text(encoding="utf-8"))

    guardar(Tipo, [Tipo(**t) for t in datos["tipos"]])
    Efectividad.objects.all().delete()
    Efectividad.objects.bulk_create(
        Efectividad(atacante_id=a, defensor_id=d, factor=f) for a, d, f in datos["efectividad"]
    )
    guardar(Habilidad, [Habilidad(**h) for h in datos["habilidades"]])
    guardar(Movimiento, [Movimiento(tipo_id=m.pop("tipo"), **m) for m in datos["movimientos"]])

    clases = {(f["pokemon"], f["clase"]) for f in datos["formas"]}
    guardar(
        Pokemon,
        [
            Pokemon(
                id=p["id"],
                slug=p["slug"],
                nombre_en=p["en"],
                nombre_ja=p["ja"],
                busqueda=textos_de_busqueda(p),
                categoria=p["categoria"],
                descripcion=p["descripcion"],
                generacion=p["generacion"],
                color=p["color"],
                cuerpo=p["cuerpo"],
                habitat=p["habitat"],
                **{f"es_{m}": True for m in p["marcas"]},
                tiene_mega=(p["id"], "mega") in clases,
                tiene_gigamax=(p["id"], "gigamax") in clases,
                tiene_regional=(p["id"], "regional") in clases,
                cadena=p["cadena"],
                evoluciona_de_id=p["padre"],
                etapa=p["etapa"],
                es_final=p["final"],
                condicion=p["condicion"],
                ratio_captura=p["captura"],
                ratio_hembra=p["hembra"],
                grupos_huevo=p["huevo"],
                movimientos=p["movimientos"],
                **combate(p),
            )
            for p in datos["pokemon"]
        ],
    )
    HabilidadPokemon.objects.all().delete()
    HabilidadPokemon.objects.bulk_create(
        [
            HabilidadPokemon(pokemon_id=p["id"], habilidad_id=h, oculta=bool(oculta), orden=i)
            for p in datos["pokemon"]
            for i, (h, oculta) in enumerate(p["habilidades"])
        ],
        batch_size=500,
    )
    Forma.objects.exclude(id__in=[f["id"] for f in datos["formas"]]).delete()
    guardar(
        Forma,
        [
            Forma(id=f["id"], slug=f["slug"], pokemon_id=f["pokemon"], clase=f["clase"], **combate(f))
            for f in datos["formas"]
        ],
    )
    return len(datos["pokemon"])
