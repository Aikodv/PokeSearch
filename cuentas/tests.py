from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.messages import get_messages
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from config.pruebas import CLAVE, PruebaConDatos
from juegos.models import Puntaje, ResultadoDiario

from .models import EquipoGuardado, Entrenador


class CuentasBase(PruebaConDatos):
    def mandar(self, ruta, *args, cliente=None, **datos):
        return (cliente or self.client).post(reverse(ruta, args=args), datos)

    def registrar(self, nombre="misty", clave=CLAVE):
        return self.mandar("registro", username=nombre, password1=clave, password2=clave)

    def perfil_de(self, nombre):
        return Entrenador.objects.get(usuario__username=nombre)

    def va_a(self, respuesta, ruta):
        self.assertRedirects(respuesta, reverse(ruta), fetch_redirect_response=False)


class CuentasTest(CuentasBase):
    def test_paginas(self):
        for ruta in ("registro", "entrar"):
            r = self.client.get(reverse(ruta))
            self.assertEqual(r.status_code, 200)
            self.assertIn("form", r.context)

    def test_registro_suma_la_sesion_sin_duplicar(self):
        self.en_sesion(favoritos=[25, 1], capturados=[25, 25, 4], equipo=[6, 9])
        self.va_a(self.registrar(), "perfil")
        perfil = self.perfil_de("misty")
        self.assertEqual((perfil.favoritos, perfil.capturados, perfil.equipo), ([25, 1], [25, 4], [6, 9]))
        for lista in ("favoritos", "capturados", "equipo"):
            self.assertNotIn(lista, self.client.session)

    def test_registrarse_no_pierde_la_partida_en_curso(self):
        self.jugada("quien_jugar", sala="quien", accion="nueva")
        ficha = self.client.session["quien_quien"]["ficha"]
        self.registrar()
        self.assertEqual(self.client.session["quien_quien"]["ficha"], ficha)

    def test_entrar_fusiona_y_respeta_el_equipo_de_la_cuenta(self):
        ash = self.crear_usuario()
        Entrenador.objects.create(usuario=ash, favoritos=[1, 2], capturados=[1], equipo=[150])
        self.en_sesion(favoritos=[2, 3], capturados=[1, 7], equipo=[25])
        self.va_a(self.mandar("entrar", username="ash", password=CLAVE), "perfil")
        perfil = self.perfil_de("ash")
        self.assertEqual((perfil.favoritos, perfil.capturados, perfil.equipo), ([1, 2, 3], [1, 7], [150]))

    def test_al_salir_no_queda_nada_de_la_cuenta(self):
        self.registrar()
        self.mandar("favorito", 25)
        self.va_a(self.mandar("salir"), "portada")
        self.assertEqual(self.client.get(reverse("perfil")).context["favoritos"], [])
        self.assertEqual(self.perfil_de("misty").favoritos, [25])

    def test_registro_invalido_no_crea_la_cuenta(self):
        self.crear_usuario()
        for nombre, clave in (("ash", CLAVE), ("x" * 21, CLAVE), ("", CLAVE), ("brock", "123"), ("brock", "")):
            with self.subTest(nombre=nombre, clave=clave):
                r = self.registrar(nombre, clave)
                self.assertEqual(r.status_code, 200)
                self.assertTrue(r.context["form"].errors)
        self.assertEqual(get_user_model().objects.count(), 1)

    def test_con_sesion_no_se_vuelve_a_registrar(self):
        self.client.force_login(self.crear_usuario())
        self.va_a(self.client.get(reverse("registro")), "perfil")

    def test_perfil_sin_cuenta(self):
        self.en_sesion(capturados=[25, 1, 152], favoritos=[4, 99999])
        r = self.client.get(reverse("perfil"))
        self.assertEqual(r.status_code, 200)
        self.assertEqual((r.context["total"], r.context["capturados"]), (1025, 3))
        self.assertEqual([p.id for p in r.context["ultimos"]], [152, 1, 25])
        self.assertEqual([p.id for p in r.context["favoritos"]], [4])
        self.assertEqual([x["tengo"] for x in r.context["regiones"]][:3], [2, 1, 0])

    def test_perfil_con_cuenta(self):
        ash, gary = self.crear_usuario(), self.crear_usuario("gary")
        hoy = timezone.localdate()
        for dias, ganado in ((1, True), (2, True), (3, False), (4, True)):  # hoy todavía no juega
            ResultadoDiario.objects.create(usuario=ash, fecha=hoy - timedelta(days=dias), intentos=3, ganado=ganado)
        for quien in (ash, gary):
            Puntaje.objects.create(usuario=quien, nombre=quien, reto="grito", puntos=9, aciertos=1, mejor_racha=1)
        self.client.force_login(ash)
        r = self.client.get(reverse("perfil"))
        self.assertEqual(r.status_code, 200)
        self.assertEqual((r.context["racha_diaria"], r.context["diarios_ganados"]), (2, 3))
        self.assertEqual([p.usuario for p in r.context["puntajes"]], [ash])

    def test_favorito_alterna_y_exige_post(self):
        url = reverse("favorito", args=[25])
        self.assertEqual(self.client.get(url).status_code, 405)
        self.assertRedirects(self.client.post(url), "/pokedex/pikachu/", fetch_redirect_response=False)
        self.assertEqual(self.client.session["favoritos"], [25])
        json = {"Accept": "application/json"}
        self.assertEqual(self.client.post(url, headers=json).json(), {"favorito": False})
        self.assertEqual(self.client.post(url, headers=json).json(), {"favorito": True})
        self.assertEqual(self.mandar("favorito", 9999).status_code, 404)

    def test_favorito_con_cuenta_se_guarda_en_la_base(self):
        self.client.force_login(self.crear_usuario())
        self.mandar("favorito", 25)
        self.assertEqual(self.perfil_de("ash").favoritos, [25])
        self.assertNotIn("favoritos", self.client.session)

    def test_csrf_activo(self):
        estricto = Client(enforce_csrf_checks=True)
        for ruta, *args in (
            ("favorito", 25), ("equipo_cambiar",), ("equipo_guardar",), ("equipo_borrar", 1), ("registro",),
            ("entrar",), ("salir",), ("adivinador_jugar",), ("quien_jugar",), ("diario_jugar",),
        ):  # fmt: skip
            with self.subTest(ruta):
                self.assertEqual(self.mandar(ruta, *args, cliente=estricto).status_code, 403)
        llave = "a" * 32
        estricto.cookies["csrftoken"] = llave
        r = estricto.post(reverse("favorito", args=[25]), headers={"X-CSRFToken": llave})
        self.assertEqual(r.status_code, 302)


class EquipoTest(CuentasBase):
    def cambiar(self, accion, cliente=None, **datos):
        r = self.mandar("equipo_cambiar", cliente=cliente, accion=accion, **datos)
        self.va_a(r, "equipo")
        return [str(m) for m in get_messages(r.wsgi_request)]

    def equipo(self):
        return self.client.session.get("equipo", [])

    def test_agregar_quitar_y_vaciar(self):
        self.cambiar("agregar", numero=25)
        self.cambiar("agregar", numero=6)
        self.cambiar("agregar", numero=25)
        self.assertEqual(self.equipo(), [25, 6])
        self.cambiar("quitar", numero=25)
        self.assertEqual(self.equipo(), [6])
        self.cambiar("vaciar")
        self.assertEqual(self.equipo(), [])

    def test_a_lo_mas_seis(self):
        for numero in range(1, 9):
            avisos = self.cambiar("agregar", numero=numero)
        self.assertEqual(self.equipo(), [1, 2, 3, 4, 5, 6])
        self.assertIn("ya tiene seis", avisos[-1])
        self.cambiar("usar", ids="10,10,11,12,13,14,15,16")
        self.assertEqual(self.equipo(), [10, 11, 12, 13, 14, 15])

    def test_cambios_invalidos_no_hacen_nada(self):
        self.en_sesion(equipo=[25])
        for accion, numero in (("agregar", ""), ("agregar", "abc"), ("agregar", "-1"), ("bailar", "1"), ("", "")):
            self.cambiar(accion, numero=numero)
        self.assertEqual(self.mandar("equipo_cambiar", accion="agregar", numero="9999").status_code, 404)
        self.assertEqual(self.equipo(), [25])
        self.assertEqual(self.client.get(reverse("equipo_cambiar")).status_code, 405)

    def test_agregar_un_numero_enorme_no_revienta(self):
        for cifras in (30, 5000):
            with self.subTest(cifras=cifras):
                r = self.mandar("equipo_cambiar", accion="agregar", numero="9" * cifras)
                self.assertIn(r.status_code, (302, 404))
        self.assertEqual(self.equipo(), [])

    def test_pagina(self):
        self.assertEqual(len(self.client.get(reverse("equipo")).context["vacios"]), 6)
        self.en_sesion(equipo=[445, 149])  # Garchomp y Dragonite sufren con el hielo
        r = self.client.get(reverse("equipo"))
        self.assertEqual(r.status_code, 200)
        self.assertEqual([p.id for p in r.context["miembros"]], [445, 149])
        self.assertIn("ice", [f["tipo"].slug for f in r.context["peligros"]])
        self.assertEqual(r.context["sugerencia"]["tipo"].slug, "ice")
        self.assertEqual(len(r.context["sugerencia"]["pokemon"]), 4)
        self.assertTrue(r.context["enlace"].endswith("/equipo/?ids=445,149"))

    def test_enlace_compartido_no_cambia_el_equipo_propio(self):
        self.en_sesion(equipo=[25])
        for ids, esperado in {
            "1,4,7": [1, 4, 7],
            "1,1,4": [1, 4],
            "1,2,3,4,5,6,7,8": [1, 2, 3, 4, 5, 6],
            "": [],
            ",,,": [],
            "abc,-1,1e3,²,<script>,25": [25],
            "99999," + "9" * 5000 + ",0,150": [150],
            "\x00": [],
        }.items():
            with self.subTest(ids[:30]):
                r = self.client.get(reverse("equipo"), {"ids": ids})
                self.assertEqual(r.status_code, 200)
                self.assertTrue(r.context["compartido"])
                self.assertEqual([p.id for p in r.context["miembros"]], esperado)
        self.assertEqual(self.equipo(), [25])

    def test_guardar_exige_sesion(self):
        self.en_sesion(equipo=[25])
        r = self.mandar("equipo_guardar", nombre="Rayos")
        self.assertEqual(r.status_code, 302)
        self.assertTrue(r.url.startswith(reverse("entrar") + "?next="))
        self.assertFalse(EquipoGuardado.objects.exists())

    def test_entrar_despues_de_querer_guardar_no_deja_en_un_error(self):
        self.crear_usuario()
        self.en_sesion(equipo=[25])
        destino = self.mandar("equipo_guardar", nombre="Rayos").url
        r = self.client.post(destino, {"username": "ash", "password": CLAVE}, follow=True)
        self.assertEqual(r.status_code, 200)

    def test_guardar(self):
        self.client.force_login(self.crear_usuario())
        self.mandar("equipo_guardar", nombre="Vacío")
        self.cambiar("agregar", numero=25)
        self.mandar("equipo_guardar", nombre="   ")
        self.assertFalse(EquipoGuardado.objects.exists())
        self.va_a(self.mandar("equipo_guardar", nombre="  Los   " + "x" * 60), "equipo")
        guardado = EquipoGuardado.objects.get()
        self.assertEqual((guardado.nombre, guardado.miembros), ("Los " + "x" * 36, [25]))
        r = self.client.get(reverse("equipo"))
        self.assertEqual([(e.pk, [p.id for p in ps]) for e, ps in r.context["guardados"]], [(guardado.pk, [25])])

    def test_no_se_borra_el_equipo_de_otro(self):
        ash, gary = self.crear_usuario(), self.crear_usuario("gary")
        de_gary = EquipoGuardado.objects.create(usuario=gary, nombre="Eevees", miembros=[133])
        self.assertEqual(self.mandar("equipo_borrar", de_gary.pk).status_code, 302)  # sin cuenta: a entrar
        self.client.force_login(ash)
        self.assertEqual(self.mandar("equipo_borrar", de_gary.pk).status_code, 404)
        self.assertTrue(EquipoGuardado.objects.filter(pk=de_gary.pk).exists())
        self.client.force_login(gary)
        self.assertEqual(self.client.get(reverse("equipo_borrar", args=[de_gary.pk])).status_code, 405)
        self.va_a(self.mandar("equipo_borrar", de_gary.pk), "equipo")
        self.assertFalse(EquipoGuardado.objects.exists())
