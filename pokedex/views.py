import random

from django.core.paginator import Paginator
from django.db.models import Count
from django.http import FileResponse, Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.cache import patch_cache_control
from django.views.decorators.http import require_GET, require_POST

from cuentas.coleccion import Coleccion
from juegos import motor
from juegos.diario import destacado

from . import arte, filtros, tipos
from .models import COLORES, REGIONES, Forma, HabilidadPokemon, Movimiento, Pokemon, normalizar

POR_PAGINA = 60
CREADORES = [
    ("Javier Alarcón", "RoKunaa", 116017858),
    ("Sebastián Villarroel", "Sivdotdev", 116016825),
    ("Álvaro Alcaino", "Aikodv", 112638686),
    ("Luis Vergara", "The30thHunter", 116296560),
]

INICIALES = {
    1: (1, 4, 7), 2: (152, 155, 158), 3: (252, 255, 258), 4: (387, 390, 393), 5: (495, 498, 501),
    6: (650, 653, 656), 7: (722, 725, 728), 8: (810, 813, 816), 9: (906, 909, 912),
}  # fmt: skip


@require_GET
def portada(request):
    cuantos = Pokemon.objects.values("generacion").annotate(n=Count("id")).order_by("generacion")
    return render(
        request,
        "portada.html",
        {
            "del_dia": destacado(timezone.localdate()),
            "regiones": [(g["generacion"], REGIONES[g["generacion"]], g["n"], INICIALES[g["generacion"]]) for g in cuantos],
            "colores": [COLORES[c][1] for c in motor.base().colores],
        },
    )


@require_GET
def pokedex(request):
    coleccion = Coleccion(request)
    consulta, activos = filtros.filtrar(request.GET, coleccion)
    pagina = Paginator(consulta, POR_PAGINA).get_page(request.GET.get("pagina"))
    siguiente = request.GET.copy()
    if pagina.has_next():
        siguiente["pagina"] = pagina.next_page_number()
    contexto = {
        "pagina": pagina,
        "total": pagina.paginator.count,
        "f": activos,
        "siguiente": siguiente.urlencode() if pagina.has_next() else "",
        "capturados": set(coleccion.capturados),
        "favoritos": set(coleccion.favoritos),
    }
    if request.headers.get("X-Parcial"):
        respuesta = render(request, "pokedex/_tarjetas.html", contexto)
    else:
        contexto |= {
            "tipos": tipos.todos(),
            "regiones": REGIONES.items(),
            "colores": [(k, *v) for k, v in COLORES.items()],
            "grupos": (filtros.GRUPOS | filtros.FORMAS).items(),
            "mios": filtros.MIOS.items(),
            "ordenes": [(k, v[0]) for k, v in filtros.ORDENES.items()],
            "hay_filtros": any(v for k, v in activos.items() if k not in ("orden", "q")),
        }
        respuesta = render(request, "pokedex/lista.html", contexto)
    respuesta["Vary"] = "X-Parcial, Cookie"
    return respuesta


def _familia(pokemon):
    """La línea evolutiva como árbol: cada nodo trae sus evoluciones en `ramas`."""
    miembros = list(Pokemon.objects.filter(cadena=pokemon.cadena).con_tipos().order_by("etapa", "id"))
    por_id = {p.id: p for p in miembros}
    for p in miembros:
        p.ramas = []
    raices = []
    for p in miembros:
        padre = por_id.get(p.evoluciona_de_id)
        (padre.ramas if padre else raices).append(p)
    return raices if len(miembros) > 1 else []


@require_GET
def pokemon(request, slug):
    if slug.isdecimal() and len(slug) < 6:
        return redirect(get_object_or_404(Pokemon, id=int(slug)), permanent=True)
    p = get_object_or_404(Pokemon.objects.con_tipos(), slug=slug)
    formas = list(p.formas.select_related("tipo1", "tipo2"))
    visible = next((f for f in formas if f.slug == request.GET.get("forma")), p)

    aprende = Movimiento.objects.select_related("tipo").in_bulk([m for _, m in p.movimientos])
    coleccion = Coleccion(request)
    vecinos = {v.id: v for v in Pokemon.objects.filter(id__in=[p.id - 1, p.id + 1])}
    return render(
        request,
        "pokedex/ficha.html",
        {
            "p": p,
            "v": visible,
            "formas": formas,
            "defensas": tipos.defensas(visible.tipos),
            "habilidades": HabilidadPokemon.objects.filter(pokemon=p).select_related("habilidad"),
            "movimientos": [(nivel, aprende[m]) for nivel, m in p.movimientos if m in aprende],
            "familia": _familia(p),
            "anterior": vecinos.get(p.id - 1),
            "siguiente": vecinos.get(p.id + 1),
            "es_favorito": p.id in coleccion.favoritos,
            "capturado": p.id in coleccion.capturados,
            "en_equipo": p.id in coleccion.equipo,
            "puesto": Pokemon.objects.filter(total__gt=p.total).count() + 1,
        },
    )


@require_GET
def al_azar(request):
    ids = Pokemon.objects.values_list("id", flat=True)
    return redirect(Pokemon.objects.get(id=random.choice(ids)))


@require_POST
def favorito(request, numero):
    p = get_object_or_404(Pokemon, id=numero)
    quedo = Coleccion(request).alternar_favorito(p.id)
    if "application/json" in request.headers.get("Accept", ""):
        return JsonResponse({"favorito": quedo})
    return redirect(p)


@require_GET
def tabla_tipos(request):
    lista = tipos.todos()
    por_slug = {t.slug: t for t in lista}
    elegidos = [por_slug[s] for s in dict.fromkeys(request.GET.getlist("tipo")) if s in por_slug][:2]
    contexto = {
        "tipos": lista,
        "elegidos": elegidos,
        "defensas": tipos.defensas(elegidos) if elegidos else [],
        "ejemplos": [],
        "filas": [(a, [(d, tipos.multiplicador(a, [d])) for d in lista]) for a in lista],
    }
    if elegidos:
        qs = Pokemon.objects.con_tipos()
        qs = (
            qs.filter(tipo1__in=elegidos, tipo2__in=elegidos)
            if len(elegidos) == 2
            else qs.filter(tipo1=elegidos[0], tipo2=None)
        )
        contexto["ejemplos"] = qs.order_by("-total")[:8]
    return render(request, "pokedex/tipos.html", contexto)


def _por_nombre(texto):
    """Encuentra un Pokémon por slug, número o nombre escrito a mano."""
    texto = (texto or "").strip()[:60]
    if not normalizar(texto):
        return None
    qs = filtros.buscar(Pokemon.objects.con_tipos(), texto)
    candidatos = list(qs[:60])
    return next((p for p in candidatos if p.acepta(texto)), candidatos[0] if candidatos else None)


@require_GET
def comparar(request):
    a, b = _por_nombre(request.GET.get("a")), _por_nombre(request.GET.get("b"))
    contexto = {"a": a, "b": b, "texto_a": request.GET.get("a", ""), "texto_b": request.GET.get("b", "")}
    if a and b:
        filas = []
        for x, y in zip(a.estadisticas, b.estadisticas, strict=True):
            filas.append({"nombre": x["nombre"], "a": x, "b": y, "gana": (x["valor"] > y["valor"]) - (x["valor"] < y["valor"])})
        (golpe_a, tipo_a), (golpe_b, tipo_b) = tipos.mejor_ataque(a, b), tipos.mejor_ataque(b, a)
        contexto |= {
            "filas": filas,
            "duelo": [(a, b, golpe_a, tipo_a), (b, a, golpe_b, tipo_b)],
            "primero": a if a.velocidad > b.velocidad else b if b.velocidad > a.velocidad else None,
        }
    return render(request, "pokedex/comparar.html", contexto)


@require_GET
def acerca(request):
    return render(request, "acerca.html", {"creadores": CREADORES})


# --- Imágenes y datos -------------------------------------------------------


def _archivo(ruta, tipo):
    respuesta = FileResponse(ruta.open("rb"), content_type=tipo)
    patch_cache_control(respuesta, public=True, max_age=60 * 60 * 24 * 30)
    return respuesta


@require_GET
def imagen(request, numero, tam, variante):
    if tam not in arte.TAMANOS or variante not in arte.VARIANTES:
        raise Http404
    existe = Pokemon.objects.filter(id=numero).exists() or Forma.objects.filter(id=numero).exists()
    if not existe:
        raise Http404
    try:
        return _archivo(arte.ilustracion(numero, tam, variante), "image/webp")
    except arte.ArteNoDisponible as e:
        if e.definitivo:
            raise Http404 from e
        return HttpResponse(status=502)


@require_GET
def api_indice(request):
    """Todos los Pokémon en corto. Lo usa el buscador para responder al instante."""
    datos = [
        [p.id, p.nombre, p.slug, p.busqueda, p.tipo1.slug]
        for p in Pokemon.objects.select_related("tipo1").only("id", "nombre", "slug", "busqueda", "tipo1__slug")
    ]
    respuesta = JsonResponse({"pokemon": datos})
    patch_cache_control(respuesta, public=True, max_age=60 * 60)
    return respuesta


@require_GET
def api_pokemon(request, slug):
    llave = {"id": int(slug)} if slug.isdecimal() and len(slug) < 6 else {"slug": slug}
    p = get_object_or_404(Pokemon.objects.con_tipos(), **llave)
    return JsonResponse(
        {
            "numero": p.id,
            "nombre": p.nombre,
            "nombre_en": p.nombre_en,
            "nombre_ja": p.nombre_ja,
            "categoria": p.categoria,
            "descripcion": p.descripcion,
            "tipos": [t.nombre for t in p.tipos],
            "generacion": p.generacion,
            "region": p.region,
            "altura_m": p.altura_m,
            "peso_kg": p.peso_kg,
            "estadisticas": {c["clave"]: c["valor"] for c in p.estadisticas},
            "total": p.total,
            "habilidades": [h.nombre for h in p.habilidades.order_by("habilidadpokemon__orden")],
            "legendario": p.es_legendario,
            "mitico": p.es_mitico,
            "evoluciona_de": p.evoluciona_de.nombre if p.evoluciona_de else None,
            "como_evoluciona": p.condicion or None,
            "url": request.build_absolute_uri(p.get_absolute_url()),
        },
        json_dumps_params={"ensure_ascii": False},
    )
