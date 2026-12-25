import http.client
import io
import urllib.error
from types import SimpleNamespace
from unittest import mock

from django.http import QueryDict
from django.test import SimpleTestCase
from django.urls import reverse
from PIL import Image

from config.pruebas import PruebaConDatos
from cuentas.models import Entrenador
from juegos.models import PartidaAdivinador

from . import arte, tipos, views
from .carga import cargar
from .filtros import ORDENES, filtrar
from .models import Efectividad, Forma, Habilidad, HabilidadPokemon, Movimiento, Pokemon, Tipo, normalizar

bajar_real = arte.bajar  # la base de los tests reemplaza `arte.bajar` por un simulacro

ENORME = "9" * 5000  # Python se niega a convertir números de más de 4300 cifras


def png(tam=475):
    """Un dibujo de varios colores sobre fondo transparente."""
    imagen = Image.new("RGBA", (tam, tam), (0, 0, 0, 0))
    mitad = tam // 2
    imagen.paste((230, 40, 30, 255), (tam // 5, tam // 5, mitad, tam - tam // 5))
    imagen.paste((30, 200, 90, 255), (mitad, tam // 5, tam - tam // 5, mitad))
    imagen.paste((250, 220, 20, 255), (mitad, mitad, tam - tam // 5, tam - tam // 5))
    salida = io.BytesIO()
    imagen.save(salida, "PNG")
    return salida.getvalue()


class NormalizarTest(SimpleTestCase):
    def test_quita_tildes_signos_y_mayusculas(self):
        for texto, limpio in {
            "Flabébé": "flabebe",
            "  Mr.  MIME ": "mr mime",
            "Nidoran♀": "nidoran hembra",
            "Nidoran♂": "nidoran macho",
            "Ho-Oh": "ho oh",
            "¡¿?!": "",
            "": "",
        }.items():
            with self.subTest(texto):
                self.assertEqual(normalizar(texto), limpio)


class CargaTest(PruebaConDatos):
    def test_cantidades(self):
        self.assertEqual(Pokemon.objects.count(), 1025)
        self.assertEqual(Tipo.objects.count(), 18)
        self.assertEqual(Efectividad.objects.count(), 18 * 18)
        self.assertEqual(Pokemon.objects.filter(generacion=1).count(), 151)

    def test_cargar_de_nuevo_no_duplica_ni_borra_lo_de_la_gente(self):
        modelos = (Tipo, Efectividad, Habilidad, Movimiento, Pokemon, HabilidadPokemon, Forma)
        antes = {m: m.objects.count() for m in modelos}
        ficha = Pokemon.objects.filter(id=6).values().get()
        PartidaAdivinador.objects.create(pokemon_id=25, acertado=True, preguntas=9)
        perfil = Entrenador.objects.create(usuario=self.crear_usuario(), favoritos=[25], capturados=[1, 25])
        Pokemon.objects.filter(id=6).update(nombre="Otro", total=1)

        self.assertEqual(cargar(), 1025)

        self.assertEqual({m: m.objects.count() for m in modelos}, antes)
        self.assertEqual(Pokemon.objects.filter(id=6).values().get(), ficha)
        self.assertEqual(PartidaAdivinador.objects.get().pokemon_id, 25)
        perfil.refresh_from_db()
        self.assertEqual((perfil.favoritos, perfil.capturados), ([25], [1, 25]))

    def test_marcas_y_formas(self):
        self.assertTrue(Pokemon.objects.get(id=150).es_legendario)
        self.assertTrue(Pokemon.objects.get(id=151).es_mitico)
        charizard = Pokemon.objects.get(id=6)
        self.assertTrue(charizard.es_inicial and charizard.tiene_mega and charizard.tiene_gigamax)
        self.assertFalse(charizard.tiene_regional)
        self.assertEqual(charizard.total, sum(e["valor"] for e in charizard.estadisticas))


class NombresYTiposTest(PruebaConDatos):
    def acepta(self, slug, *textos):
        p = Pokemon.objects.get(slug=slug)
        for texto in textos:
            with self.subTest(texto):
                self.assertTrue(p.acepta(texto))

    def rechaza(self, slug, *textos):
        p = Pokemon.objects.get(slug=slug)
        for texto in textos:
            with self.subTest(texto):
                self.assertFalse(p.acepta(texto))

    def test_acepta_tildes_signos_y_mayusculas(self):
        self.acepta("flabebe", "Flabébé", "flabebe", "FLABEBE", " flabébé ")
        self.acepta("mr-mime", "Mr. Mime", "mr mime", "MrMime", "mr-mime")
        self.acepta("farfetchd", "Farfetch'd", "Farfetch’d", "farfetchd", "farfetch d")
        self.acepta("ho-oh", "Ho-Oh", "hooh", "ho oh")

    def test_acepta_espanol_e_ingles(self):
        self.acepta("great-tusk", "Colmilargo", "Great Tusk", "greattusk", "colmilargo")

    def test_nidoran_hembra_y_macho_no_se_confunden(self):
        self.acepta("nidoran-f", "Nidoran♀", "nidoran hembra", "nidoran-f")
        self.acepta("nidoran-m", "Nidoran♂", "nidoran macho", "nidoran-m")
        self.rechaza("nidoran-f", "Nidoran♂", "nidoran macho", "nidoran-m")
        self.rechaza("nidoran-m", "Nidoran♀", "nidoran hembra", "nidoran-f")

    def test_rechaza_vacios_y_nombres_a_medias(self):
        self.rechaza("mewtwo", "", "   ", "¿?", "mew", "150")

    def test_ningun_nombre_sirve_para_dos_pokemon(self):
        dueno = {}
        for p in Pokemon.objects.all():
            for nombre in {normalizar(n).replace(" ", "") for n in (p.nombre, p.nombre_en, p.slug)}:
                self.assertEqual(dueno.setdefault(nombre, p.id), p.id, nombre)

    def multiplicador(self, atacante, *defensores):
        t = {t.slug: t for t in tipos.todos()}
        return tipos.multiplicador(t[atacante], [t[d] for d in defensores])

    def test_efectividades(self):
        for combate, esperado in {
            ("ground", "flying"): 0,
            ("ground", "fire", "flying"): 0,
            ("ice", "dragon", "ground"): 4,
            ("fire", "water", "dragon"): 0.25,
            ("water", "fire"): 2,
            ("ghost", "normal"): 0,
            ("fairy", "dragon"): 2,
            ("dragon", "fairy"): 0,
            ("normal", "water"): 1,
        }.items():
            with self.subTest(combate):
                self.assertEqual(self.multiplicador(*combate), esperado)

    def test_defensas_agrupa_cada_tipo_una_vez(self):
        garchomp = Pokemon.objects.con_tipos().get(slug="garchomp")
        grupos = {g["factor"]: {t.slug for t in g["tipos"]} for g in tipos.defensas(garchomp.tipos)}
        self.assertEqual(
            grupos, {4: {"ice"}, 2: {"dragon", "fairy"}, 0.5: {"poison", "rock", "fire"}, 0: {"electric"}}
        )

    def test_mejor_ataque_y_analisis_del_equipo(self):
        garchomp, dragonite, pikachu = (Pokemon.objects.con_tipos().get(slug=s) for s in ("garchomp", "dragonite", "pikachu"))
        golpe, tipo = tipos.mejor_ataque(garchomp, pikachu)
        self.assertEqual((golpe, tipo.slug), (2, "ground"))
        filas = {f["tipo"].slug: f for f in tipos.analizar_equipo([garchomp, dragonite])}
        self.assertEqual(filas["ice"]["recibidos"], [4, 4])
        self.assertTrue(filas["ice"]["peligro"])
        self.assertFalse(filas["ground"]["peligro"])
        self.assertTrue(filas["electric"]["cubierto"])
        self.assertFalse(filas["water"]["cubierto"])


class FiltrosTest(PruebaConDatos):
    def filtrar(self, consulta, favoritos=(), capturados=()):
        qs, activos = filtrar(QueryDict(consulta), SimpleNamespace(favoritos=favoritos, capturados=capturados))
        return list(qs), activos

    def slugs(self, consulta, **coleccion):
        return [p.slug for p in self.filtrar(consulta, **coleccion)[0]]

    def test_por_tipo_generacion_color_y_grupo(self):
        self.assertEqual(self.slugs("tipo=fire&tipo=flying&gen=1"), ["charizard", "moltres"])
        self.assertEqual(self.slugs("tipo=flying&tipo=fire&gen=1"), ["charizard", "moltres"])
        self.assertEqual(len(self.slugs("gen=1")), 151)
        self.assertEqual(len(self.slugs("gen=1&gen=2")), 251)
        self.assertTrue(all(p.color == "pink" for p in self.filtrar("color=pink")[0]))
        self.assertEqual(self.slugs("grupo=mitico&gen=1"), ["mew"])
        self.assertIn("charizard", self.slugs("grupo=mega"))
        self.assertNotIn("bulbasaur", self.slugs("grupo=mega"))

    def test_busqueda_por_nombre_y_numero(self):
        self.assertEqual(self.slugs("q=25"), ["pikachu"])
        self.assertEqual(self.slugs("q=0025"), ["pikachu"])
        self.assertEqual(self.slugs("q=FLABÉBÉ"), ["flabebe"])
        self.assertEqual(self.slugs("q=great+tusk"), ["great-tusk"])
        self.assertEqual(self.slugs("q=colmilargo"), ["great-tusk"])
        self.assertEqual(self.slugs("q=mew"), ["mewtwo", "mew"])
        for nada in ("0", "1026", "99999999999", "zzzz"):
            self.assertEqual(self.slugs(f"q={nada}"), [], nada)

    def test_busqueda_sin_espacios(self):
        for texto, slug in (("hooh", "ho-oh"), ("mrmime", "mr-mime"), ("greattusk", "great-tusk")):
            with self.subTest(texto):
                self.assertIn(slug, self.slugs(f"q={texto}"))

    def test_busqueda_con_el_apostrofo_del_teclado(self):
        self.assertEqual(self.slugs("q=farfetch’d"), ["farfetchd"])
        self.assertEqual(self.slugs("q=farfetch'd"), ["farfetchd"])

    def test_los_mios(self):
        self.assertEqual(self.slugs("mios=favoritos", favoritos=[25, 4]), ["charmander", "pikachu"])
        self.assertEqual(self.slugs("mios=capturados", capturados=[151]), ["mew"])
        self.assertEqual(len(self.slugs("mios=faltan", capturados=[1, 2])), 1023)

    def test_ordenes(self):
        for orden, (_, campo) in ORDENES.items():
            with self.subTest(orden):
                valores = [getattr(p, campo.lstrip("-")) for p in self.filtrar(f"orden={orden}")[0]]
                self.assertEqual(valores, sorted(valores, reverse=campo.startswith("-")))

    def test_ignora_valores_que_no_existen(self):
        todos, activos = self.filtrar("tipo=zzz&gen=abc&gen=99&gen=-1&gen=²&color=x&grupo=x&mios=x&orden=x")
        self.assertEqual(len(todos), 1025)
        self.assertEqual(
            activos, {"q": "", "tipo": [], "gen": [], "color": "", "grupo": "", "mios": "", "orden": "numero"}
        )

    def test_a_lo_mas_dos_tipos_sin_repetir(self):
        _, activos = self.filtrar("tipo=fire&tipo=fire&tipo=zzz&tipo=flying&tipo=water")
        self.assertEqual(activos["tipo"], ["fire", "flying"])


class PaginasTest(PruebaConDatos):
    def ver(self, ruta, *args, estado=200, **params):
        r = self.client.get(reverse(ruta, args=args), params)
        self.assertEqual(r.status_code, estado)
        return r

    def test_portada(self):
        r = self.ver("portada")
        self.assertEqual(sum(n for _, _, n, _ in r.context["regiones"]), 1025)
        self.assertEqual(len(r.context["colores"]), 1025)
        self.assertTrue(r.context["del_dia"].nombre)

    def test_paginacion(self):
        primera, segunda = self.ver("pokedex"), self.ver("pokedex", pagina=2)
        self.assertEqual([p.id for p in primera.context["pagina"]], list(range(1, 61)))
        self.assertEqual([p.id for p in segunda.context["pagina"]], list(range(61, 121)))
        self.assertEqual(primera.context["total"], 1025)
        ultima = self.ver("pokedex", pagina=18)
        self.assertEqual([p.id for p in ultima.context["pagina"]], list(range(1021, 1026)))
        self.assertEqual(ultima.context["siguiente"], "")

    def test_la_pagina_siguiente_conserva_los_filtros(self):
        siguiente = QueryDict(self.ver("pokedex", gen=1, orden="peso").context["siguiente"])
        self.assertEqual(siguiente.dict(), {"gen": "1", "orden": "peso", "pagina": "2"})

    def test_parcial_trae_solo_tarjetas(self):
        r = self.client.get(reverse("pokedex"), {"q": "pikachu"}, headers={"X-Parcial": "1"})
        self.assertContains(r, "Pikachu")
        self.assertNotContains(r, "<html")
        self.assertIn("X-Parcial", r["Vary"])

    def test_ficha(self):
        r = self.ver("pokemon", "pikachu")
        self.assertEqual((r.context["p"].id, r.context["v"].id), (25, 25))
        self.assertEqual((r.context["anterior"].id, r.context["siguiente"].id), (24, 26))
        self.assertTrue(r.context["movimientos"])
        self.assertIsNone(self.ver("pokemon", "bulbasaur").context["anterior"])
        self.assertIsNone(self.ver("pokemon", Pokemon.objects.get(id=1025).slug).context["siguiente"])

    def test_ficha_con_forma(self):
        r = self.ver("pokemon", "charizard", forma="charizard-mega-x")
        self.assertEqual((r.context["p"].slug, r.context["v"].slug), ("charizard", "charizard-mega-x"))
        self.assertEqual([t.slug for t in r.context["v"].tipos], ["fire", "dragon"])
        debil = {t.slug for g in r.context["defensas"] if g["factor"] == 2 for t in g["tipos"]}
        self.assertEqual(debil, {"ground", "rock", "dragon"})
        for otra in ("raichu-alola", "zzz", ""):  # de otro Pokémon o inventada: la normal
            self.assertEqual(self.ver("pokemon", "charizard", forma=otra).context["v"].slug, "charizard")

    def test_ficha_por_numero_redirige_y_lo_inexistente_da_404(self):
        self.assertRedirects(
            self.client.get("/pokedex/25/"), "/pokedex/pikachu/", 301, fetch_redirect_response=False
        )
        for malo in ("0", "1026", "9" * 30, "missingno"):
            self.assertEqual(self.client.get(f"/pokedex/{malo}/").status_code, 404, malo)

    def familia(self, slug):
        def arbol(nodos):
            return {p.slug: arbol(p.ramas) for p in nodos}

        return arbol(views._familia(Pokemon.objects.get(slug=slug)))

    def test_arbol_de_eevee(self):
        ramas = "vaporeon jolteon flareon espeon umbreon leafeon glaceon sylveon".split()
        for slug in ("eevee", "sylveon"):
            self.assertEqual(self.familia(slug), {"eevee": {r: {} for r in ramas}})

    def test_arbol_de_wurmple(self):
        esperado = {"wurmple": {"silcoon": {"beautifly": {}}, "cascoon": {"dustox": {}}}}
        for slug in ("wurmple", "dustox"):
            self.assertEqual(self.familia(slug), esperado)

    def test_sin_evoluciones_no_hay_arbol(self):
        self.assertEqual(self.familia("mew"), {})

    def test_tabla_de_tipos(self):
        r = self.ver("tipos")
        self.assertEqual((len(r.context["filas"]), r.context["elegidos"]), (18, []))
        r = self.ver("tipos", tipo=["dragon", "ground"])
        self.assertEqual([t.slug for t in r.context["elegidos"]], ["dragon", "ground"])
        self.assertIn("garchomp", [p.slug for p in r.context["ejemplos"]])

    def test_comparar(self):
        r = self.ver("comparar", a="colmilargo", b="25")
        self.assertEqual((r.context["a"].slug, r.context["b"].slug), ("great-tusk", "pikachu"))
        self.assertEqual(r.context["primero"].slug, "pikachu")
        self.assertEqual(len(r.context["filas"]), 6)
        self.assertEqual(self.ver("comparar", a="mew", b="mewtwo").context["a"].slug, "mew")
        self.assertIsNone(self.ver("comparar", a="zzzz").context["a"])

    def test_comparar_un_texto_sin_letras_no_encuentra_a_nadie(self):
        self.assertIsNone(self.ver("comparar", a="???", b="pikachu").context["a"])

    def test_acerca_y_al_azar(self):
        self.assertEqual(len(self.ver("acerca").context["creadores"]), 4)
        self.assertRegex(self.ver("al_azar", estado=302).url, r"^/pokedex/[\w-]+/$")

    def test_basura_en_la_url_no_revienta(self):
        basura = ("", "zzz", "-1", "0", "²", "٣", "🔥", "\x00", "1e9", "%", "'\"<script>", "9" * 30)
        for ruta, params in {
            "pokedex": ("q", "tipo", "gen", "color", "grupo", "mios", "orden", "pagina"),
            "tipos": ("tipo",),
            "comparar": ("a", "b"),
        }.items():
            for valor in basura:
                with self.subTest(ruta=ruta, valor=valor):
                    self.ver(ruta, **dict.fromkeys(params, valor))

    def test_numeros_de_miles_de_cifras_no_revientan(self):
        for url, estado in {
            f"/pokedex/?gen={ENORME}": 200,
            f"/pokedex/?pagina={ENORME}": 200,
            f"/pokedex/?q={ENORME}": 200,
            f"/pokedex/{ENORME}/": 404,
            f"/api/pokemon/{ENORME}/": 404,
        }.items():
            with self.subTest(url[:25]):
                self.assertEqual(self.client.get(url).status_code, estado)

    def test_error_404_con_plantilla_propia(self):
        r = self.client.get("/no-existe/")
        self.assertEqual(r.status_code, 404)
        self.assertTemplateUsed(r, "404.html")

    def test_direcciones_de_2022(self):
        for vieja, nueva in {"/search/": "adivinador", "/guess/": "quien", "/about_us/": "acerca"}.items():
            self.assertRedirects(self.client.get(vieja), reverse(nueva), 301, fetch_redirect_response=False)


class ApiTest(PruebaConDatos):
    def test_indice(self):
        r = self.client.get(reverse("api_indice"))
        lista = r.json()["pokemon"]
        self.assertEqual(len(lista), 1025)
        self.assertEqual(lista[24], [25, "Pikachu", "pikachu", "pikachu", "electric"])
        self.assertIn("max-age", r["Cache-Control"])

    def test_pokemon_por_slug_y_numero(self):
        uno, otro = (self.client.get(reverse("api_pokemon", args=[x])).json() for x in ("ivysaur", "2"))
        self.assertEqual(uno, otro)
        self.assertEqual((uno["numero"], uno["nombre"], uno["region"]), (2, "Ivysaur", "Kanto"))
        self.assertEqual(uno["tipos"], ["Planta", "Veneno"])
        self.assertEqual(uno["habilidades"], ["Espesura", "Clorofila"])
        self.assertEqual(uno["evoluciona_de"], "Bulbasaur")
        self.assertEqual(uno["total"], sum(uno["estadisticas"].values()))
        self.assertTrue(uno["url"].endswith("/pokedex/ivysaur/"))

    def test_inexistente_da_404(self):
        for malo in ("missingno", "0", "1026", "9" * 30):
            self.assertEqual(self.client.get(reverse("api_pokemon", args=[malo])).status_code, 404, malo)


class ArteTest(PruebaConDatos):
    def pedir(self, numero=25, tam=256, variante="normal", estado=200):
        r = self.client.get(reverse("imagen", args=[numero, tam, variante]))
        self.assertEqual(r.status_code, estado)
        return r

    def test_lo_que_no_existe_da_404_sin_salir_a_buscarlo(self):
        for args in ((25, 300), (25, 0), (25, 256, "dorado"), (0, 256), (1026, 256), (10**30, 256)):
            with self.subTest(args):
                self.pedir(*args, estado=404)
        self.bajar.assert_not_called()

    def test_entrega_webp_del_tamano_pedido_y_baja_una_sola_vez(self):
        self.bajar.side_effect = lambda url: png()
        for tam in (128, 256, 475, 256):
            r = self.pedir(tam=tam)
            self.assertEqual(r["Content-Type"], "image/webp")
            self.assertIn("max-age", r["Cache-Control"])
            with Image.open(io.BytesIO(r.getvalue())) as imagen:
                self.assertEqual((imagen.format, imagen.size), ("WEBP", (tam, tam)))
        self.assertEqual(self.bajar.call_count, 1)

    def test_shiny_y_formas(self):
        self.bajar.side_effect = lambda url: png(96)
        self.pedir(variante="shiny").close()
        self.assertIn("/shiny/25.png", self.bajar.call_args.args[0])
        self.pedir(numero=10034).close()
        self.assertIn("/10034.png", self.bajar.call_args.args[0])

    def test_fallo_de_red_da_502_y_despues_se_recupera(self):
        self.bajar.side_effect = arte.ArteNoDisponible()
        self.pedir(estado=502)
        self.assertEqual(self.bajar.call_count, 1)
        self.assertFalse(any(self.cache.rglob("*.webp")))
        self.bajar.side_effect = lambda url: png()
        self.pedir().close()

    def test_si_falta_una_fuente_prueba_las_otras(self):
        self.bajar.side_effect = [arte.ArteNoDisponible(definitivo=True), png()]
        self.pedir().close()
        self.assertIn("/home/", self.bajar.call_args.args[0])
        self.bajar.side_effect = arte.ArteNoDisponible(definitivo=True)
        self.pedir(numero=26, estado=404)

    def test_una_descarga_que_no_es_imagen_da_502(self):
        """Pasa en redes con portal de acceso: contestan 200 con una página web."""
        self.bajar.side_effect = lambda url: b"<html>Inicia sesion en el wifi</html>"
        self.pedir(estado=502)

    def test_la_silueta_no_filtra_colores(self):
        self.bajar.side_effect = lambda url: png()
        with Image.open(arte.ilustracion(25)) as real, Image.open(arte.silueta(25)) as sombra:
            self.assertGreater(len({p[:3] for _, p in real.convert("RGBA").getcolors(999999) if p[3]}), 2)
            self.assertEqual(sombra.size, real.size)
            pixeles = {p for _, p in sombra.convert("RGBA").getcolors(999999)}
            self.assertEqual(len({p[:3] for p in pixeles if p[3]}), 1)
            self.assertEqual({p[3] for p in pixeles}, {0, 255})

    def test_bajar_distingue_lo_que_no_existe_de_un_fallo_de_red(self):
        def error(codigo):
            return urllib.error.HTTPError("https://x", codigo, "", {}, None)

        cortada = mock.MagicMock()
        cortada.__enter__.return_value.read.side_effect = http.client.IncompleteRead(b"mitad")
        for caso, definitivo in (
            (error(404), True),
            (error(503), False),
            (urllib.error.URLError("sin internet"), False),
            (TimeoutError(), False),
            ([cortada], False),
        ):
            with self.subTest(repr(caso)), mock.patch("urllib.request.urlopen", side_effect=caso):
                with self.assertRaises(arte.ArteNoDisponible) as e:
                    bajar_real("https://x")
                self.assertEqual(e.exception.definitivo, definitivo)
