import json
import random
from datetime import date, timedelta
from unittest import mock

from django.test import Client
from django.urls import reverse

from config.pruebas import PruebaConDatos
from pokedex import arte
from pokedex.models import Pokemon
from pokedex.tests import png

from . import diario, motor, quien
from .models import PartidaAdivinador, Puntaje, ResultadoDiario

HOY = date(2026, 1, 15)


def postear(cliente, ruta, cuerpo):
    return cliente.post(reverse(ruta), cuerpo, content_type="application/json")


class AdivinadorBase(PruebaConDatos):
    def setUp(self):
        super().setUp()
        random.seed(2022)  # las tres primeras preguntas se eligen con algo de azar

    def jugar(self, accion, estado=200, **datos):
        return self.jugada("adivinador_jugar", estado, accion=accion, **datos)

    def responder_como(self, numero, texto):
        """Lo que contestaría alguien que conoce perfectamente a ese Pokémon."""
        base = motor.base()
        pregunta = next(q for q in base.preguntas.values() if q.texto == texto)
        return "si" if pregunta.prob[base.posicion[numero]] > 0.5 else "no"

    def partida(self, numero, valor=None, negar=False):
        """
        Juega hasta el final pensando en `numero`. Devuelve la última respuesta y
        lo que alcanzó a proponer. Con `valor` contesta siempre eso; con `negar`
        rechaza todas las propuestas, aunque acierte.
        """
        r, propuestos = self.jugar("empezar"), []
        while "fin" not in r and "rendido" not in r:
            if "pregunta" in r:
                r = self.jugar("responder", valor=valor or self.responder_como(numero, r["pregunta"]))
            else:
                propuestos.append(r["propuesta"]["numero"])
                r = self.jugar("propuesta", valor="si" if propuestos[-1] == numero and not negar else "no")
        return r, propuestos


class AdivinadorPunteriaTest(AdivinadorBase):
    def test_adivina_una_muestra_variada_en_cuatro_intentos_o_menos(self):
        muestra = [
            numero
            for gen in range(1, 10)
            for numero in random.sample(list(Pokemon.objects.filter(generacion=gen).values_list("id", flat=True)), 3)
        ]
        fallados = []
        for numero in muestra:
            r, propuestos = self.partida(numero)
            if not r.get("acertado"):
                fallados.append((numero, propuestos))
        self.assertEqual(fallados, [])
        self.assertEqual(PartidaAdivinador.objects.filter(acertado=True).count(), len(muestra))


class AdivinadorTest(AdivinadorBase):
    def test_pagina(self):
        PartidaAdivinador.objects.create(pokemon_id=1, acertado=True, preguntas=8)
        PartidaAdivinador.objects.create(pokemon_id=2, acertado=False, preguntas=8)
        r = self.client.get(reverse("adivinador"))
        self.assertEqual(r.status_code, 200)
        self.assertEqual((r.context["partidas"], r.context["aciertos"]), (2, 50))
        self.assertEqual(len(r.context["colores"]), 1025)

    def test_textos_de_preguntas_unicos_y_probabilidades_validas(self):
        preguntas = motor.base().preguntas.values()
        self.assertEqual(len({q.texto for q in preguntas}), len(preguntas))
        self.assertTrue(all(0 < p < 1 for q in preguntas for p in q.prob))

    def test_los_pesos_suman_uno_y_descartan(self):
        w = motor.pesos([("tipo-electric", "si"), ("bebe", "no_se")], [25])
        self.assertAlmostEqual(sum(w), 1)
        self.assertEqual(w[24], 0)
        self.assertGreater(w[25], w[0])  # Raichu antes que Bulbasaur

    def test_los_populares_parten_con_ventaja(self):
        PartidaAdivinador.objects.create(pokemon_id=25, acertado=True, preguntas=8)
        w = motor.pesos([], [])
        self.assertGreater(w[24], w[0])

    def test_partida_completa(self):
        r = self.jugar("empezar")
        self.assertEqual((r["numero"], r["quedan"], r["puede_deshacer"]), (1, 1025, False))
        self.assertRegex(r["mapa"], r"^\d{1025}$")
        r, _ = self.partida(25)
        self.assertTrue(r["fin"] and r["acertado"] and r["nuevo"])
        self.assertEqual(r["pokemon"]["nombre"], "Pikachu")
        guardada = PartidaAdivinador.objects.get()
        self.assertEqual((guardada.pokemon_id, guardada.acertado, guardada.preguntas), (25, True, r["preguntas"]))
        self.assertEqual(self.client.session["capturados"], [25])
        for accion in ("responder", "deshacer", "propuesta", "revelar"):
            self.jugar(accion, 400, valor="si", numero=25)
        self.assertEqual(PartidaAdivinador.objects.count(), 1)
        self.assertFalse(self.partida(25)[0]["nuevo"])

    def test_aguanta_un_error(self):
        r, n = self.jugar("empezar"), 0
        while "fin" not in r and "rendido" not in r:
            if "pregunta" in r:
                valor, n = self.responder_como(143, r["pregunta"]), n + 1
                r = self.jugar("responder", valor={"si": "no", "no": "si"}[valor] if n == 2 else valor)
            else:
                r = self.jugar("propuesta", valor="si" if r["propuesta"]["numero"] == 143 else "no")
        self.assertTrue(r.get("acertado"))

    def test_deshacer(self):
        self.jugar("empezar")
        self.jugar("deshacer", 400)
        antes = self.jugar("responder", valor="si")
        self.assertTrue(antes["puede_deshacer"])
        self.jugar("responder", valor="no")
        vuelta = self.jugar("deshacer")
        for dato in ("numero", "quedan", "mapa"):
            self.assertEqual(vuelta[dato], antes[dato])
        self.assertEqual(len(self.client.session["adivinador"]["respuestas"]), 1)
        self.assertEqual(self.jugar("deshacer")["quedan"], 1025)
        self.jugar("deshacer", 400)

    def test_deshacer_despues_de_una_propuesta_rechazada(self):
        r = self.jugar("empezar")
        while "propuesta" not in r:
            r = self.jugar("responder", valor=self.responder_como(25, r["pregunta"]))
        rechazado = r["propuesta"]["numero"]
        self.jugar("propuesta", valor="no")
        self.assertIn("pregunta", self.jugar("deshacer"))
        self.assertEqual(self.client.session["adivinador"]["descartados"], [rechazado])

    def test_no_repite_lo_que_le_rechazan_y_termina_rindiendose(self):
        r, propuestos = self.partida(25, negar=True)
        self.assertEqual(r, {"rendido": True})
        self.assertEqual(len(propuestos), len(set(propuestos)))
        self.assertEqual(len(propuestos), motor.MAX_INTENTOS)
        self.assertEqual(PartidaAdivinador.objects.count(), 0)

    def test_si_nunca_sabe_nada_igual_termina(self):
        r, propuestos = self.partida(None, valor="no_se")
        self.assertEqual(r, {"rendido": True})
        self.assertEqual(len(propuestos), 1)
        self.assertEqual(len(self.client.session["adivinador"]["respuestas"]), motor.MAX_PREGUNTAS)

    def test_rendirse_y_revelar_con_contradicciones(self):
        self.partida(25, negar=True)
        for accion in ("responder", "propuesta"):
            self.jugar(accion, 400, valor="si")
        for malo in (None, "1", 0, 9999, 10**30, [1]):
            self.jugar("revelar", 400, numero=malo)
        r = self.jugar("revelar", numero=143)  # Snorlax, muy distinto de Pikachu
        self.assertEqual((r["fin"], r["acertado"], r["pokemon"]["numero"]), (True, False, 143))
        textos = {q.texto: q for q in motor.base().preguntas.values()}
        self.assertTrue(r["contradicciones"])
        for c in r["contradicciones"]:
            real = textos[c["pregunta"]].prob[142]
            self.assertEqual((c["dijiste"], c["era"]), ("no", "sí") if real > 0.5 else ("sí", "no"))
        self.assertFalse(PartidaAdivinador.objects.get().acertado)
        self.jugar("revelar", 400, numero=143)

    def test_sin_errores_no_hay_contradicciones(self):
        self.partida(25, negar=True)
        self.assertEqual(self.jugar("revelar", numero=25)["contradicciones"], [])

    def test_jugadas_fuera_de_orden(self):
        for accion in ("responder", "deshacer", "propuesta", "revelar", "bailar", None):
            self.jugar(accion, 400, valor="si", numero=25)
        self.jugar("empezar")
        self.jugar("propuesta", 400, valor="si")  # todavía no propone
        for malo in ("quizás", None, 1, True):
            self.jugar("responder", 400, valor=malo)
        self.assertEqual(self.client.session["adivinador"]["respuestas"], [])

    def test_valor_que_no_es_texto_da_400(self):
        self.jugar("empezar")
        for malo in ([], ["si"], {"si": 1}):
            with self.subTest(malo):
                self.jugar("responder", 400, valor=malo)

    def test_json_invalido_da_400(self):
        for ruta in ("adivinador_jugar", "quien_jugar", "diario_jugar"):
            for cuerpo in ("{", "[]", "1", "null", '"hola"', b"\xff\xfe", "{'accion': 'empezar'}", ""):
                with self.subTest(ruta=ruta, cuerpo=cuerpo):
                    r = postear(self.client, ruta, cuerpo)
                    self.assertEqual(r.status_code, 400)
                    self.assertTrue(r.json()["error"])
            self.assertEqual(self.client.get(reverse(ruta)).status_code, 405)

    def test_json_demasiado_anidado_da_400(self):
        self.assertEqual(postear(self.client, "adivinador_jugar", "[" * 200_000).status_code, 400)


class QuienTest(PruebaConDatos):
    PUBLICO = {
        "puntos", "racha", "vidas", "aciertos", "ronda", "terminada",
        "reto", "modo", "medio", "opciones", "pistas_quedan",
    }  # fmt: skip

    def setUp(self):
        super().setUp()
        self.reloj = self.enterContext(mock.patch("juegos.quien.time"))
        self.reloj.time.return_value = 1000.0

    def jugar(self, accion, estado=200, cliente=None, sala="quien", **datos):
        return self.jugada("quien_jugar", estado, cliente, accion=accion, sala=sala, **datos)

    def real(self, cliente=None, sala="quien"):
        return Pokemon.objects.con_tipos().get(id=(cliente or self.client).session[f"quien_{sala}"]["numero"])

    def acertar(self, **datos):
        return self.jugar("responder", texto=self.real().nombre, **datos)

    def fallar(self):
        return self.jugar("responder", texto="zzz")

    def perder(self, aciertos=0):
        """Partida entera: esos aciertos y después tres fallos."""
        self.jugar("nueva")
        for _ in range(aciertos):
            self.acertar()
            self.jugar("siguiente")
        for i in range(3):
            r = self.fallar()
            if i < 2:
                self.jugar("siguiente")
        return r

    def test_pagina(self):
        r = self.client.get(reverse("quien"))
        self.assertEqual(r.status_code, 200)
        self.assertEqual((len(r.context["vidas"]), len(r.context["regiones"])), (3, 9))

    def test_la_ronda_no_filtra_la_respuesta(self):
        for modo in ("opciones", "escribir"):
            for reto in ("silueta", "grito"):
                r = self.jugar("nueva", modo=modo, reto=reto)
                for _ in range(5):
                    p, ficha = self.real(), self.client.session["quien_quien"]["ficha"]
                    with self.subTest(modo=modo, reto=reto, pokemon=p.nombre):
                        self.assertEqual(set(r), self.PUBLICO)
                        self.assertEqual((r["modo"], r["reto"]), (modo, reto))
                        ruta = "silueta" if reto == "silueta" else "grito_oculto"
                        self.assertEqual(r["medio"], reverse(ruta, args=[ficha]))
                        texto = json.dumps(r | {"medio": "", "opciones": []}).lower()
                        for delata in (p.nombre.lower(), p.nombre_en.lower(), p.slug):
                            self.assertNotIn(delata, texto)
                        if modo == "opciones":
                            self.assertEqual(len(set(r["opciones"])), 4)
                            self.assertIn(p.nombre, r["opciones"])
                        else:
                            self.assertEqual(r["opciones"], [])
                    self.jugar("responder", texto=p.nombre)
                    r = self.jugar("siguiente")

    def test_silueta_y_grito_solo_para_quien_juega(self):
        self.bajar.side_effect = lambda url: b"OggS" if url.endswith(".ogg") else png()
        for reto, tipo in (("silueta", "image/webp"), ("grito", "audio/ogg")):
            medio = self.jugar("nueva", reto=reto)["medio"]
            r = self.client.get(medio)
            self.assertEqual((r.status_code, r["Content-Type"]), (200, tipo))
            self.assertIn("no-store", r["Cache-Control"])
            self.assertNotIn("Content-Disposition", r)
            otro = Client()
            self.assertEqual(otro.get(medio).status_code, 404)
            self.jugar("nueva", cliente=otro, reto=reto)
            self.assertEqual(otro.get(medio).status_code, 404)
            self.acertar()
            self.jugar("siguiente")
            self.assertEqual(self.client.get(medio).status_code, 404)  # ficha de la ronda pasada

    def test_ficha_con_letras_raras_da_404(self):
        self.jugar("nueva")
        for ruta in ("silueta", "grito_oculto"):
            for ficha in ("zzz", "ñandú"):
                with self.subTest(ruta=ruta, ficha=ficha):
                    self.assertEqual(self.client.get(reverse(ruta, args=[ficha])).status_code, 404)

    def test_medio_sin_red_da_502(self):
        self.bajar.side_effect = arte.ArteNoDisponible()
        for reto in ("silueta", "grito"):
            self.assertEqual(self.client.get(self.jugar("nueva", reto=reto)["medio"]).status_code, 502)

    def test_puntos_y_racha(self):
        self.jugar("nueva")
        r = self.acertar()
        self.assertTrue(r["acierto"] and r["nuevo"])
        self.assertEqual((r["ganados"], r["puntos"], r["racha"], r["aciertos"]), (150, 150, 1, 1))
        self.jugar("siguiente")
        self.reloj.time.return_value += 10  # más lento: 30 puntos menos de rapidez, 10 más por racha
        self.assertEqual(self.acertar()["ganados"], 130)
        self.jugar("siguiente")
        self.reloj.time.return_value += 9999
        self.jugar("pista")
        r = self.acertar()
        self.assertEqual((r["ganados"], r["puntos"]), (100 + 20 - 30, 370))
        self.jugar("siguiente")
        r = self.fallar()
        self.assertFalse(r["acierto"])
        self.assertEqual((r["ganados"], r["puntos"], r["racha"], r["vidas"], r["aciertos"]), (0, 370, 0, 2, 3))
        self.jugar("siguiente")
        self.assertEqual(self.acertar()["ganados"], 150)

    def test_escribir_vale_el_doble(self):
        self.jugar("nueva", modo="escribir")
        self.assertEqual(self.jugar("responder", texto=self.real().nombre_en.upper())["ganados"], 300)

    def test_tres_vidas(self):
        r = self.perder(aciertos=2)
        self.assertEqual((r["vidas"], r["terminada"], r["mejor"], r["puesto"]), (0, True, 2, 1))
        for accion in ("siguiente", "responder", "pista"):
            self.jugar(accion, 400, texto="x")
        self.assertEqual(self.jugar("nueva")["vidas"], 3)

    def test_pistas(self):
        self.jugar("nueva", modo="escribir")
        p = self.real()
        pistas = [self.jugar("pista") for _ in range(3)]
        self.assertEqual([x["pistas_quedan"] for x in pistas], [2, 1, 0])
        self.assertIn(p.tipo1.nombre, pistas[0]["pista"])
        self.assertIn(p.region, pistas[1]["pista"])
        self.assertIn(f"empieza con {p.nombre[0]}", pistas[2]["pista"])
        self.jugar("pista", 400)
        self.assertEqual(self.acertar()["ganados"], (100 + 50 - 90) * 2)
        self.jugar("pista", 400)
        self.assertEqual(self.jugar("siguiente")["pistas_quedan"], 3)

    def test_ninguna_pista_contiene_el_nombre(self):
        for p in Pokemon.objects.con_tipos():
            for cual in range(quien.PISTAS):
                self.assertNotIn(p.nombre.lower(), quien._pista(p, cual).lower())

    def test_no_se_responde_dos_veces_la_misma_ronda(self):
        self.jugar("nueva")
        self.acertar()
        self.jugar("responder", 400, texto=self.real().nombre)
        self.assertEqual(self.client.session["quien_quien"]["puntos"], 150)
        self.jugar("siguiente")
        self.fallar()
        self.jugar("responder", 400, texto=self.real().nombre)
        self.assertEqual(self.client.session["quien_quien"]["vidas"], 2)

    def test_siguiente_sin_responder_no_cambia_de_pokemon(self):
        r = self.jugar("nueva")
        self.assertEqual(self.jugar("siguiente"), r)

    def test_guardar_puntaje(self):
        self.jugar("nueva")
        self.acertar()
        self.jugar("guardar", 400, nombre="Ash")  # en curso
        self.perder(aciertos=1)
        self.jugar("guardar", 400, nombre="   ")
        self.jugar("guardar", nombre="  Ash   Ketchum de Pueblo Paleta ")
        self.jugar("guardar", 400, nombre="Ash")  # ya guardado
        p = Puntaje.objects.get()
        self.assertEqual((p.nombre, p.puntos, p.aciertos, p.mejor_racha), ("Ash Ketchum de Puebl", 150, 1, 1))
        self.assertEqual((p.reto, p.usuario), ("silueta", None))
        self.perder()
        self.jugar("guardar", 400, nombre="Ash")  # cero puntos

    def test_guardar_con_cuenta_usa_su_nombre(self):
        ash = self.crear_usuario()
        self.client.force_login(ash)
        self.perder(aciertos=1)
        self.jugar("guardar", nombre="Gary")
        p = Puntaje.objects.get()
        self.assertEqual((p.nombre, p.usuario), ("ash", ash))

    def test_guardar_un_nombre_con_un_emoji_cortado_no_revienta(self):
        """JavaScript puede cortar un emoji por la mitad y mandar `\\ud83d` suelto."""
        self.perder(aciertos=1)
        r = postear(self.client, "quien_jugar", r'{"sala": "quien", "accion": "guardar", "nombre": "Ash \ud83d"}')
        self.assertIn(r.status_code, (200, 400))

    def test_filtro_por_generacion(self):
        self.jugar("nueva", gens=[9])
        nombres = set(Pokemon.objects.filter(generacion=9).values_list("nombre", flat=True))
        for _ in range(6):
            self.assertLessEqual(set(self.jugar("siguiente")["opciones"]), nombres)
            self.assertEqual(self.real().generacion, 9)
            self.acertar()
        for gens in ([], [99, "9", None], "9", None, {"9": 1}):  # nada válido: juegan todas
            self.jugar("nueva", gens=gens)
            self.assertEqual(self.client.session["quien_quien"]["gens"], [])

    def test_generaciones_que_no_son_numeros_no_revientan(self):
        for gens in ([[1]], [{}]):
            with self.subTest(gens):
                self.jugar("nueva", gens=gens)

    def test_no_repite_hasta_haberlos_visto_todos(self):
        self.jugar("nueva", gens=[6])
        ids = list(Pokemon.objects.filter(generacion=6).values_list("id", flat=True))
        partida = self.client.session["quien_quien"]
        self.en_sesion(quien_quien=partida | {"vistos": ids[:-1], "respondida": True})
        self.jugar("siguiente")
        self.assertEqual(self.real().id, ids[-1])
        self.acertar()
        self.jugar("siguiente")
        self.assertEqual(len(self.client.session["quien_quien"]["vistos"]), 1)

    def test_las_salas_no_se_mezclan(self):
        self.jugar("nueva", sala="portada")
        self.jugar("siguiente", 400)
        self.jugar("nueva")
        self.jugar("responder", sala="portada", texto=self.real(sala="portada").nombre)
        self.assertEqual(self.client.session["quien_quien"]["puntos"], 0)
        for sala in ("otra", None, [], {}):
            self.jugar("nueva", 400, sala=sala)

    def test_jugadas_fuera_de_orden(self):
        for accion in ("siguiente", "pista", "responder", "guardar", "bailar", None):
            self.jugar(accion, 400)
        self.jugar("nueva")
        self.jugar("bailar", 400)
        self.assertFalse(self.jugar("responder", texto=["x"])["acierto"])

    def test_ranking(self):
        for reto, puntos in (("silueta", 100), ("silueta", 900), ("grito", 500), *[("grito", 10)] * 12):
            Puntaje.objects.create(reto=reto, nombre="Ash", puntos=puntos, aciertos=1, mejor_racha=1)
        r = self.client.get(reverse("ranking"))
        self.assertEqual(r.status_code, 200)
        silueta, grito = (list(tabla) for _, tabla in r.context["tablas"])
        self.assertEqual([p.puntos for p in silueta], [900, 100])
        self.assertEqual((len(grito), grito[0].puntos), (10, 500))
        self.assertEqual(self.perder(aciertos=1)["puesto"], 2)


class DiarioTest(PruebaConDatos):
    def setUp(self):
        super().setUp()
        self.hoy = self.enterContext(mock.patch("django.utils.timezone.localdate", return_value=HOY))
        self.secreto = diario.secreto(HOY)
        self.otros = [n for n in range(1, 30) if n != self.secreto.id]

    def jugar(self, numero, estado=200, cliente=None):
        return self.jugada("diario_jugar", estado, cliente, numero=numero)

    def test_pagina(self):
        self.jugar(self.otros[0])
        r = self.client.get(reverse("diario"))
        self.assertEqual(r.status_code, 200)
        self.assertEqual((r.context["fecha"], r.context["intentos"]), (HOY, 8))
        self.assertEqual((len(r.context["estado"]["filas"]), r.context["estado"]["quedan"]), (1, 7))
        self.assertIsNone(r.context["estado"]["secreto"])

    def test_el_mismo_secreto_para_todos(self):
        for cliente in (Client(), Client()):
            r = self.jugar(self.secreto.id, cliente=cliente)
            self.assertTrue(r["gano"] and r["fin"] and r["nuevo"])
            self.assertEqual(r["secreto"]["numero"], self.secreto.id)
            self.assertEqual({c["estado"] for c in r["filas"][0]["celdas"]}, {"si"})
            self.jugar(self.otros[0], 400, cliente)

    def test_cambia_cada_dia_y_nunca_es_el_destacado(self):
        dias = [HOY + timedelta(days=i) for i in range(200)]
        secretos = [diario.secreto(d).id for d in dias]
        self.assertGreater(len(set(secretos)), 150)
        for dia, numero in zip(dias, secretos, strict=True):
            self.assertNotEqual(diario.destacado(dia).id, numero)

    def test_si_coinciden_la_portada_muestra_otro(self):
        elegidos = {"secreto": 5, "portada": 5, "portada-otro": 9}
        with mock.patch("juegos.diario._elegido", side_effect=lambda fecha, sal: elegidos[sal]):
            self.assertEqual((diario.secreto(HOY).id, diario.destacado(HOY).id), (5, 9))

    def comparar(self, uno, real):
        p, r = (Pokemon.objects.con_tipos().get(slug=s) for s in (uno, real))
        return [(c["texto"], c["estado"], c.get("flecha")) for c in diario.comparar(p, r)["celdas"]]

    def test_estados_y_flechas(self):
        self.assertEqual(
            self.comparar("pidgeot", "charizard"),
            [
                ("Normal", "no", None),
                ("Volador", "si", None),
                ("Kanto", "si", ""),
                ("Marrón", "no", None),
                ("Etapa 3", "si", ""),
                ("1,5 m", "cerca", "sube"),
                ("39,5 kg", "no", "sube"),
            ],
        )
        celdas = self.comparar("tornadus", "charizard")  # Volador está, pero en el otro puesto
        self.assertEqual(celdas[0], ("Volador", "cerca", None))
        self.assertEqual(celdas[1], ("Ninguno", "no", None))
        self.assertEqual(celdas[2], ("Unova", "no", "baja"))
        self.assertEqual(celdas[4], ("Etapa 1", "no", "sube"))
        self.assertEqual(self.comparar("pikachu", "eevee")[1], ("Ninguno", "si", None))

    def test_ocho_intentos_y_fin(self):
        for i, numero in enumerate(self.otros[:8], 1):
            r = self.jugar(numero)
            self.assertEqual((r["quedan"], r["fin"], r["gano"], len(r["filas"])), (8 - i, i == 8, False, i))
            if i < 8:
                self.assertIsNone(r["secreto"])
                self.assertNotIn(self.secreto.nombre, json.dumps(r, ensure_ascii=False))
        self.assertEqual(r["secreto"]["numero"], self.secreto.id)
        self.jugar(self.secreto.id, 400)
        self.assertNotIn("capturados", self.client.session)

    def test_no_repetir_ni_inventar(self):
        self.jugar(self.otros[0])
        self.jugar(self.otros[0], 400)
        for malo in (None, "25", 0, -1, 9999, 10**30, 1.5, [25]):
            self.jugar(malo, 400)
        self.assertEqual(self.jugar(self.otros[1])["quedan"], 6)

    def test_al_otro_dia_empieza_de_nuevo(self):
        self.jugar(self.secreto.id)
        manana = HOY + timedelta(days=1)
        self.hoy.return_value = manana
        r = self.jugar(next(n for n in self.otros if n != diario.secreto(manana).id))
        self.assertEqual((r["fecha"], r["quedan"], len(r["filas"])), (manana.isoformat(), 7, 1))

    def test_con_cuenta_guarda_el_resultado_una_sola_vez(self):
        ash = self.crear_usuario()
        self.client.force_login(ash)
        self.jugar(self.otros[0])
        self.assertFalse(ResultadoDiario.objects.exists())
        self.jugar(self.secreto.id)
        otro_equipo = Client()  # el mismo día, desde otro navegador
        otro_equipo.force_login(ash)
        self.jugar(self.secreto.id, cliente=otro_equipo)
        r = ResultadoDiario.objects.get()
        self.assertEqual((r.usuario, r.fecha, r.intentos, r.ganado), (ash, HOY, 2, True))

    def test_con_cuenta_tambien_guarda_las_derrotas(self):
        self.client.force_login(self.crear_usuario())
        for numero in self.otros[:8]:
            self.jugar(numero)
        r = ResultadoDiario.objects.get()
        self.assertEqual((r.intentos, r.ganado), (8, False))

    def test_sin_cuenta_no_guarda_nada(self):
        self.jugar(self.secreto.id)
        self.assertFalse(ResultadoDiario.objects.exists())
