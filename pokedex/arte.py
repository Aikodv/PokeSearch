"""
Ilustraciones de los Pokémon.

No se guardan en el repo: se bajan de PokeAPI la primera vez que alguien las
pide, se achican a WebP y quedan en .cache/ para las siguientes.
"""

import http.client
import io
import os
import tempfile
import urllib.error
import urllib.request

from django.conf import settings
from PIL import Image

SPRITES = "https://raw.githubusercontent.com/PokeAPI/sprites/master/sprites/pokemon/"
GRITOS = "https://raw.githubusercontent.com/PokeAPI/cries/main/cries/pokemon/latest/"
ORIGINAL = 475
TAMANOS = (128, 256, ORIGINAL)
VARIANTES = ("normal", "shiny")


class ArteNoDisponible(Exception):
    """No se pudo bajar. `definitivo` indica que PokeAPI no tiene ese archivo."""

    def __init__(self, definitivo=False):
        self.definitivo = definitivo


def bajar(url):
    pedido = urllib.request.Request(url, headers={"User-Agent": "PokeSearch"})
    try:
        with urllib.request.urlopen(pedido, timeout=12) as r:
            return r.read()
    except urllib.error.HTTPError as e:
        raise ArteNoDisponible(definitivo=e.code == 404) from e
    except (OSError, http.client.HTTPException) as e:
        raise ArteNoDisponible from e


def escribir(ruta, contenido):
    """Escribe de una sola vez, para que nadie lea un archivo a medias."""
    ruta.parent.mkdir(parents=True, exist_ok=True)
    fd, temporal = tempfile.mkstemp(dir=ruta.parent)
    with os.fdopen(fd, "wb") as f:
        f.write(contenido)
    try:
        os.replace(temporal, ruta)
    except PermissionError:  # en Windows pasa si otro pedido ya lo dejó listo y lo está leyendo
        os.unlink(temporal)


def a_webp(imagen):
    salida = io.BytesIO()
    imagen.save(salida, "WEBP", quality=86, method=4)
    return salida.getvalue()


def _bajar_ilustracion(numero, variante):
    brillo = "shiny/" if variante == "shiny" else ""
    fuentes = [f"other/official-artwork/{brillo}{numero}.png", f"other/home/{brillo}{numero}.png", f"{numero}.png"]
    for i, fuente in enumerate(fuentes):
        try:
            return bajar(SPRITES + fuente)
        except ArteNoDisponible as e:
            if not e.definitivo or i == len(fuentes) - 1:
                raise


def ilustracion(numero, tam=ORIGINAL, variante="normal"):
    """Ruta en disco de la ilustración, bajándola si hace falta."""
    base = settings.CACHE_ARTE
    ruta = base / variante / str(tam) / f"{numero}.webp"
    if ruta.exists():
        return ruta
    if tam == ORIGINAL:
        contenido = _bajar_ilustracion(numero, variante)
        try:
            original = Image.open(io.BytesIO(contenido)).convert("RGBA")
        except OSError as e:  # lo que llegó no es una imagen, o llegó cortada
            raise ArteNoDisponible from e
        # Todas al mismo cuadrado, para que la silueta calce justo con la imagen real.
        original.thumbnail((ORIGINAL, ORIGINAL), Image.LANCZOS)
        lienzo = Image.new("RGBA", (ORIGINAL, ORIGINAL), (0, 0, 0, 0))
        lienzo.paste(original, ((ORIGINAL - original.width) // 2, (ORIGINAL - original.height) // 2))
        escribir(ruta, a_webp(lienzo))
        return ruta
    with Image.open(ilustracion(numero, ORIGINAL, variante)) as grande:
        escribir(ruta, a_webp(grande.convert("RGBA").resize((tam, tam), Image.LANCZOS)))
    return ruta


def silueta(numero):
    """La forma del Pokémon en azul oscuro. No contiene ningún dato que lo delate."""
    ruta = settings.CACHE_ARTE / "silueta" / f"{numero}.webp"
    if not ruta.exists():
        with Image.open(ilustracion(numero)) as real:
            alfa = real.convert("RGBA").getchannel("A")
        sombra = Image.new("RGBA", alfa.size, (16, 28, 61, 0))
        sombra.putalpha(alfa.point(lambda a: 255 if a > 60 else 0))
        escribir(ruta, a_webp(sombra))
    return ruta


def grito(numero):
    ruta = settings.CACHE_ARTE / "grito" / f"{numero}.ogg"
    if not ruta.exists():
        escribir(ruta, bajar(f"{GRITOS}{numero}.ogg"))
    return ruta
