"""Deja PokeSearch listo para usar: crea la base de datos y carga los Pokémon."""

from django.core.management import call_command
from django.core.management.base import BaseCommand

from pokedex.carga import cargar


class Command(BaseCommand):
    help = "Crea la base de datos y carga (o actualiza) todos los Pokémon"

    def handle(self, **opciones):
        call_command("migrate", interactive=False, verbosity=0)
        total = cargar()
        self.stdout.write(self.style.SUCCESS(f"Pokédex lista: {total} Pokémon."))
