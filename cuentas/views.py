from datetime import timedelta

from django.contrib import messages
from django.contrib.auth import login
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from juegos.models import Puntaje
from pokedex import tipos
from pokedex.models import REGIONES, Pokemon

from .coleccion import MAX_EQUIPO, Coleccion
from .forms import RegistroForm
from .models import EquipoGuardado


@require_http_methods(["GET", "POST"])
def registro(request):
    if request.user.is_authenticated:
        return redirect("perfil")
    form = RegistroForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        login(request, form.save())
        messages.success(request, "Cuenta creada. Lo que ya tenías quedó guardado en ella.")
        return redirect("perfil")
    return render(request, "cuentas/registro.html", {"form": form})


def _racha_diaria(usuario):
    """Días seguidos ganando el diario, contando hoy o hasta ayer."""
    ganados = set(usuario.diarios.filter(ganado=True).values_list("fecha", flat=True))
    dia = timezone.localdate()
    if dia not in ganados:
        dia -= timedelta(days=1)
    racha = 0
    while dia in ganados:
        racha += 1
        dia -= timedelta(days=1)
    return racha


@require_GET
def perfil(request):
    """La colección. También funciona sin cuenta, con lo guardado en la sesión."""
    coleccion = Coleccion(request)
    capturados, favoritos = coleccion.capturados, coleccion.favoritos
    por_region = (
        Pokemon.objects.values("generacion")
        .annotate(total=Count("id"), tengo=Count("id", filter=Q(id__in=capturados)))
        .order_by("generacion")
    )
    encontrados = Pokemon.objects.con_tipos().in_bulk({*favoritos, *capturados[-12:]})
    contexto = {
        "total": Pokemon.objects.count(),
        "capturados": len(capturados),
        "ultimos": [encontrados[n] for n in reversed(capturados[-12:]) if n in encontrados],
        "favoritos": [encontrados[n] for n in favoritos if n in encontrados],
        "regiones": [
            r | {"nombre": REGIONES[r["generacion"]], "ancho": round(100 * r["tengo"] / r["total"], 1)}
            for r in por_region
        ],
    }
    if request.user.is_authenticated:
        contexto |= {
            "puntajes": Puntaje.objects.filter(usuario=request.user)[:5],
            "racha_diaria": _racha_diaria(request.user),
            "diarios_ganados": request.user.diarios.filter(ganado=True).count(),
        }
    return render(request, "cuentas/perfil.html", contexto)


# --- Equipo -----------------------------------------------------------------


def _miembros(numeros):
    encontrados = Pokemon.objects.con_tipos().in_bulk(numeros)
    return [encontrados[n] for n in numeros if n in encontrados]


def _sugerencias(filas, equipo):
    """Para el peor hueco del equipo, Pokémon fuertes que resisten ese tipo."""
    peligros = sorted((f for f in filas if f["peligro"]), key=lambda f: f["resisten"] - f["debiles"])
    if not peligros or len(equipo) >= MAX_EQUIPO:
        return None
    amenazas = [f["tipo"] for f in peligros[:3]]
    candidatos = Pokemon.objects.con_tipos().filter(es_final=True, es_legendario=False, es_mitico=False, total__gte=480)
    puntajes = []
    for p in candidatos.exclude(id__in=[m.id for m in equipo]):
        ayuda = sum(tipos.multiplicador(a, p.tipos) < 1 for a in amenazas)
        if tipos.multiplicador(amenazas[0], p.tipos) < 1:
            puntajes.append((ayuda, p.total, p))
    puntajes.sort(key=lambda x: (-x[0], -x[1], x[2].id))
    return {"tipo": amenazas[0], "pokemon": [p for *_, p in puntajes[:4]]}


@require_GET
def equipo(request):
    compartido = request.GET.get("ids")
    if compartido is not None:
        numeros = [int(n) for n in dict.fromkeys(compartido.split(",")) if n.isdecimal() and len(n) < 6][:MAX_EQUIPO]
    else:
        numeros = Coleccion(request).equipo
    miembros = _miembros(numeros)
    filas = tipos.analizar_equipo(miembros) if miembros else []
    return render(
        request,
        "cuentas/equipo.html",
        {
            "miembros": miembros,
            "vacios": range(MAX_EQUIPO - len(miembros)),
            "filas": filas,
            "peligros": [f for f in filas if f["peligro"]],
            "sin_cubrir": [f["tipo"] for f in filas if not f["cubierto"]],
            "sugerencia": None if compartido is not None else _sugerencias(filas, miembros),
            "compartido": compartido is not None,
            "enlace": request.build_absolute_uri(request.path) + "?ids=" + ",".join(str(p.id) for p in miembros),
            "guardados": [(e, _miembros(e.miembros)) for e in request.user.equipos.all()]
            if request.user.is_authenticated
            else [],
        },
    )


@require_POST
def equipo_cambiar(request):
    coleccion, actual = Coleccion(request), Coleccion(request).equipo
    accion, numero = request.POST.get("accion"), request.POST.get("numero", "")
    if accion == "vaciar":
        coleccion.poner_equipo([])
    elif accion == "usar":
        numeros = [int(n) for n in request.POST.get("ids", "").split(",") if n.isdecimal() and len(n) < 6]
        coleccion.poner_equipo([p.id for p in _miembros(numeros)])
        messages.success(request, "Este es ahora tu equipo.")
    elif accion in ("agregar", "quitar") and numero.isdecimal() and len(numero) < 6:
        p = get_object_or_404(Pokemon, id=int(numero))
        if accion == "quitar":
            coleccion.poner_equipo([n for n in actual if n != p.id])
        elif p.id in actual:
            messages.info(request, f"{p.nombre} ya está en tu equipo.")
        elif len(actual) >= MAX_EQUIPO:
            messages.error(request, "Tu equipo ya tiene seis Pokémon. Quita uno para agregar otro.")
        else:
            coleccion.poner_equipo([*actual, p.id])
            messages.success(request, f"{p.nombre} se unió a tu equipo.")
    else:
        messages.error(request, "Elige un Pokémon de la lista.")
    return redirect("equipo")


def _a_entrar():
    return redirect(f"{reverse('entrar')}?next={reverse('equipo')}")


@require_POST
def equipo_guardar(request):
    if not request.user.is_authenticated:
        return _a_entrar()
    actual = Coleccion(request).equipo
    nombre = " ".join(request.POST.get("nombre", "").split())[:40]
    if actual and nombre:
        EquipoGuardado.objects.create(usuario=request.user, nombre=nombre, miembros=actual)
        messages.success(request, f"Equipo «{nombre}» guardado.")
    else:
        messages.error(request, "Ponle un nombre al equipo y agrega al menos un Pokémon.")
    return redirect("equipo")


@require_POST
def equipo_borrar(request, pk):
    if not request.user.is_authenticated:
        return _a_entrar()
    guardado = get_object_or_404(EquipoGuardado, pk=pk, usuario=request.user)
    guardado.delete()
    messages.success(request, f"Equipo «{guardado.nombre}» borrado.")
    return redirect("equipo")
