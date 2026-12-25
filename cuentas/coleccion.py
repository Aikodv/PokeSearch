"""
Favoritos, capturados y equipo de quien está usando la página.

Con cuenta se guardan en la base de datos; sin cuenta, en la sesión. Al entrar
o registrarse, lo que había en la sesión se suma a la cuenta.
"""

from django.contrib.auth.signals import user_logged_in
from django.dispatch import receiver

from .models import Entrenador

LISTAS = ("favoritos", "capturados", "equipo")
MAX_EQUIPO = 6


class Coleccion:
    def __init__(self, request):
        self.sesion = request.session
        self.perfil = None
        if request.user.is_authenticated:
            self.perfil, _ = Entrenador.objects.get_or_create(usuario=request.user)

    def _leer(self, lista):
        return list(getattr(self.perfil, lista) if self.perfil else self.sesion.get(lista, []))

    def _guardar(self, lista, valores):
        if self.perfil:
            setattr(self.perfil, lista, valores)
            self.perfil.save(update_fields=[lista])
        else:
            self.sesion[lista] = valores

    @property
    def favoritos(self):
        return self._leer("favoritos")

    @property
    def capturados(self):
        return self._leer("capturados")

    @property
    def equipo(self):
        return self._leer("equipo")

    def alternar_favorito(self, numero):
        """Agrega o quita, y dice si quedó como favorito."""
        actuales = self.favoritos
        quedo = numero not in actuales
        self._guardar("favoritos", [*actuales, numero] if quedo else [n for n in actuales if n != numero])
        return quedo

    def capturar(self, numero):
        """Suma a la Pokédex personal. Dice si es la primera vez."""
        actuales = self.capturados
        if numero in actuales:
            return False
        self._guardar("capturados", [*actuales, numero])
        return True

    def poner_equipo(self, numeros):
        self._guardar("equipo", list(dict.fromkeys(numeros))[:MAX_EQUIPO])


@receiver(user_logged_in)
def sumar_sesion_a_la_cuenta(sender, request, user, **kwargs):
    if request is None:
        return
    perfil, _ = Entrenador.objects.get_or_create(usuario=user)
    for lista in LISTAS:
        de_sesion = request.session.pop(lista, [])
        if lista == "equipo" and perfil.equipo:
            continue  # el equipo de la cuenta manda sobre el de la sesión
        setattr(perfil, lista, list(dict.fromkeys([*getattr(perfil, lista), *de_sesion])))
    perfil.save()
