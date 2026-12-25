from django.conf import settings
from django.db import models


class Entrenador(models.Model):
    """La colección de una persona con cuenta. Son listas de números de Pokédex."""

    usuario = models.OneToOneField(settings.AUTH_USER_MODEL, models.CASCADE, related_name="entrenador")
    favoritos = models.JSONField(default=list, blank=True)
    capturados = models.JSONField(default=list, blank=True)
    equipo = models.JSONField(default=list, blank=True)

    class Meta:
        verbose_name_plural = "entrenadores"

    def __str__(self):
        return str(self.usuario)


class EquipoGuardado(models.Model):
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, models.CASCADE, related_name="equipos")
    nombre = models.CharField(max_length=40)
    miembros = models.JSONField(default=list)
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-creado"]
        verbose_name_plural = "equipos guardados"

    def __str__(self):
        return self.nombre
