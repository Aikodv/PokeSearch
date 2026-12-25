from django.apps import AppConfig


class CuentasConfig(AppConfig):
    name = "cuentas"

    def ready(self):
        from . import coleccion  # noqa: F401  (conecta la señal de inicio de sesión)
