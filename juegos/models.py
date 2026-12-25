from django.conf import settings
from django.db import models
from django.utils import timezone

from pokedex.models import Pokemon


class Puntaje(models.Model):
    class Reto(models.TextChoices):
        SILUETA = "silueta", "Por silueta"
        GRITO = "grito", "Por grito"

    reto = models.CharField(max_length=10, choices=Reto)
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, models.SET_NULL, null=True, blank=True)
    nombre = models.CharField(max_length=20)
    puntos = models.PositiveIntegerField()
    aciertos = models.PositiveIntegerField()
    mejor_racha = models.PositiveIntegerField()
    creado = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-puntos", "creado"]
        indexes = [models.Index(fields=["reto", "-puntos"])]

    def __str__(self):
        return f"{self.nombre}: {self.puntos}"


class PartidaAdivinador(models.Model):
    """En qué pensaba la gente. El adivinador usa esto para aprender cuáles son populares."""

    pokemon = models.ForeignKey(Pokemon, models.CASCADE)
    acertado = models.BooleanField()
    preguntas = models.PositiveSmallIntegerField()
    creado = models.DateTimeField(default=timezone.now)

    class Meta:
        verbose_name = "partida del adivinador"
        verbose_name_plural = "partidas del adivinador"

    def __str__(self):
        return f"{self.pokemon} ({'acertó' if self.acertado else 'falló'})"


class ResultadoDiario(models.Model):
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, models.CASCADE, related_name="diarios")
    fecha = models.DateField()
    intentos = models.PositiveSmallIntegerField()
    ganado = models.BooleanField()

    class Meta:
        ordering = ["-fecha"]
        verbose_name_plural = "resultados diarios"
        constraints = [models.UniqueConstraint(fields=["usuario", "fecha"], name="un_diario_por_dia")]

    def __str__(self):
        return f"{self.usuario} {self.fecha}"
