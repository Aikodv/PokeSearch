"""Base de los tests: datos cargados una vez por clase, sin internet y sin tocar .cache/."""

import tempfile
from pathlib import Path
from unittest import mock

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from pokedex.carga import cargar

CLAVE = "charmander-2022"


# El cifrado real de contraseñas es lento a propósito; aquí no aporta nada.
@override_settings(PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"])
class PruebaConDatos(TestCase):
    @classmethod
    def setUpTestData(cls):
        cargar()

    def setUp(self):
        carpeta = self.enterContext(tempfile.TemporaryDirectory(ignore_cleanup_errors=True))
        self.cache = Path(carpeta)
        self.enterContext(self.settings(CACHE_ARTE=self.cache))
        # Quien necesite una imagen cambia `side_effect`; al resto le falla con ruido.
        self.bajar = self.enterContext(
            mock.patch("pokedex.arte.bajar", side_effect=AssertionError("Un test intentó salir a internet"))
        )

    def jugada(self, ruta, estado=200, cliente=None, **datos):
        """Manda una jugada en JSON, revisa el código de respuesta y devuelve el JSON."""
        r = (cliente or self.client).post(reverse(ruta), datos, content_type="application/json")
        self.assertEqual(r.status_code, estado, r.content.decode()[:300])
        return r.json()

    def en_sesion(self, cliente=None, **valores):
        sesion = (cliente or self.client).session
        sesion.update(valores)
        sesion.save()

    def crear_usuario(self, nombre="ash"):
        return get_user_model().objects.create_user(nombre, password=CLAVE)
