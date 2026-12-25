import unicodedata

from django.db import models
from django.urls import reverse


def normalizar(texto):
    """Minúsculas, sin tildes ni signos: 'Flabébé' y 'flabebe' son lo mismo."""
    texto = texto.replace("♀", " hembra").replace("♂", " macho").replace("'", "").replace("’", "")
    plano = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return " ".join("".join(c if c.isalnum() else " " for c in plano.lower()).split())


REGIONES = {
    1: "Kanto",
    2: "Johto",
    3: "Hoenn",
    4: "Sinnoh",
    5: "Unova",
    6: "Kalos",
    7: "Alola",
    8: "Galar",
    9: "Paldea",
}

COLORES = {
    "black": ("Negro", "#3b3f4a"),
    "blue": ("Azul", "#3d7fe0"),
    "brown": ("Marrón", "#a56a3a"),
    "gray": ("Gris", "#98a1ae"),
    "green": ("Verde", "#4caf5a"),
    "pink": ("Rosa", "#f58fb6"),
    "purple": ("Morado", "#8f5cc4"),
    "red": ("Rojo", "#e2413a"),
    "white": ("Blanco", "#ffffff"),
    "yellow": ("Amarillo", "#ffcb05"),
}

ESTADISTICAS = [
    ("ps", "PS"),
    ("ataque", "Ataque"),
    ("defensa", "Defensa"),
    ("ataque_esp", "At. especial"),
    ("defensa_esp", "Def. especial"),
    ("velocidad", "Velocidad"),
]


class Tipo(models.Model):
    id = models.PositiveSmallIntegerField(primary_key=True)
    slug = models.SlugField(unique=True)
    nombre = models.CharField(max_length=20)
    color = models.CharField(max_length=7)
    tinta = models.CharField("color del texto", max_length=7)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return self.nombre


class Efectividad(models.Model):
    atacante = models.ForeignKey(Tipo, models.CASCADE, related_name="ataques")
    defensor = models.ForeignKey(Tipo, models.CASCADE, related_name="defensas")
    factor = models.PositiveSmallIntegerField(help_text="0, 50, 100 o 200 por ciento")

    class Meta:
        verbose_name_plural = "efectividades"
        constraints = [models.UniqueConstraint(fields=["atacante", "defensor"], name="efectividad_unica")]

    def __str__(self):
        return f"{self.atacante} contra {self.defensor}: {self.factor}%"


class Habilidad(models.Model):
    id = models.PositiveSmallIntegerField(primary_key=True)
    slug = models.SlugField(unique=True)
    nombre = models.CharField(max_length=60)
    descripcion = models.TextField("descripción", blank=True)

    class Meta:
        ordering = ["nombre"]
        verbose_name_plural = "habilidades"

    def __str__(self):
        return self.nombre


class Movimiento(models.Model):
    class Clase(models.TextChoices):
        FISICO = "fisico", "Físico"
        ESPECIAL = "especial", "Especial"
        ESTADO = "estado", "Estado"

    id = models.PositiveSmallIntegerField(primary_key=True)
    slug = models.SlugField(unique=True)
    nombre = models.CharField(max_length=60)
    tipo = models.ForeignKey(Tipo, models.PROTECT)
    clase = models.CharField(max_length=10, choices=Clase)
    potencia = models.PositiveSmallIntegerField(null=True)
    precision = models.PositiveSmallIntegerField("precisión", null=True)
    pp = models.PositiveSmallIntegerField(null=True)

    class Meta:
        ordering = ["nombre"]

    def __str__(self):
        return self.nombre


class Combatiente(models.Model):
    """Lo que comparten un Pokémon y sus formas: tipos, tamaño y estadísticas."""

    nombre = models.CharField(max_length=80)
    tipo1 = models.ForeignKey(Tipo, models.PROTECT, related_name="+")
    tipo2 = models.ForeignKey(Tipo, models.PROTECT, related_name="+", null=True, blank=True)
    altura = models.PositiveIntegerField(help_text="en decímetros")
    peso = models.PositiveIntegerField(help_text="en hectogramos")
    ps = models.PositiveSmallIntegerField("PS")
    ataque = models.PositiveSmallIntegerField()
    defensa = models.PositiveSmallIntegerField()
    ataque_esp = models.PositiveSmallIntegerField("ataque especial")
    defensa_esp = models.PositiveSmallIntegerField("defensa especial")
    velocidad = models.PositiveSmallIntegerField()
    total = models.PositiveSmallIntegerField()

    class Meta:
        abstract = True

    def __str__(self):
        return self.nombre

    @property
    def tipos(self):
        return [t for t in (self.tipo1, self.tipo2) if t]

    @property
    def altura_m(self):
        return self.altura / 10

    @property
    def peso_kg(self):
        return self.peso / 10

    @property
    def estadisticas(self):
        """Nombre, valor y porcentaje de barra (el máximo del juego es 255)."""
        return [
            {"clave": c, "nombre": n, "valor": getattr(self, c), "ancho": round(getattr(self, c) / 255 * 100, 1)}
            for c, n in ESTADISTICAS
        ]


class PokemonQuerySet(models.QuerySet):
    def con_tipos(self):
        return self.select_related("tipo1", "tipo2")


class Pokemon(Combatiente):
    id = models.PositiveSmallIntegerField("número", primary_key=True)
    slug = models.SlugField(unique=True)
    nombre_en = models.CharField("nombre en inglés", max_length=40)
    nombre_ja = models.CharField("nombre en japonés", max_length=20)
    busqueda = models.CharField(max_length=120, editable=False)
    categoria = models.CharField("categoría", max_length=60)
    descripcion = models.TextField("descripción")

    generacion = models.PositiveSmallIntegerField("generación", db_index=True)
    color = models.CharField(max_length=10, choices=[(k, v[0]) for k, v in COLORES.items()])
    cuerpo = models.CharField(max_length=12)
    habitat = models.CharField("hábitat", max_length=20, blank=True)

    es_legendario = models.BooleanField(default=False)
    es_mitico = models.BooleanField("es mítico", default=False)
    es_bebe = models.BooleanField("es bebé", default=False)
    es_inicial = models.BooleanField(default=False)
    es_fosil = models.BooleanField("es fósil", default=False)
    es_ultraente = models.BooleanField(default=False)
    es_paradoja = models.BooleanField(default=False)
    tiene_mega = models.BooleanField(default=False)
    tiene_gigamax = models.BooleanField(default=False)
    tiene_regional = models.BooleanField("tiene forma regional", default=False)

    cadena = models.PositiveSmallIntegerField("familia evolutiva", db_index=True)
    evoluciona_de = models.ForeignKey(
        "self", models.SET_NULL, null=True, blank=True, related_name="evoluciones"
    )
    etapa = models.PositiveSmallIntegerField(default=1)
    es_final = models.BooleanField("no evoluciona más", default=True)
    condicion = models.CharField("cómo evoluciona", max_length=250, blank=True)

    ratio_captura = models.PositiveSmallIntegerField()
    ratio_hembra = models.SmallIntegerField(help_text="octavos; -1 si no tiene género")
    grupos_huevo = models.JSONField(default=list)
    movimientos = models.JSONField(default=list, help_text="[[nivel, movimiento], ...]")
    habilidades = models.ManyToManyField(Habilidad, through="HabilidadPokemon", related_name="pokemon")

    objects = PokemonQuerySet.as_manager()

    class Meta:
        ordering = ["id"]
        verbose_name = "Pokémon"
        verbose_name_plural = "Pokémon"

    def get_absolute_url(self):
        return reverse("pokemon", args=[self.slug])

    @property
    def numero(self):
        return f"{self.id:04d}"

    @property
    def region(self):
        return REGIONES[self.generacion]

    @property
    def distintivo(self):
        if self.es_mitico:
            return "Mítico"
        if self.es_legendario:
            return "Legendario"
        if self.es_ultraente:
            return "Ultraente"
        if self.es_paradoja:
            return "Paradoja"
        return ""

    @property
    def porcentaje_hembra(self):
        return None if self.ratio_hembra < 0 else self.ratio_hembra * 12.5

    @property
    def porcentaje_macho(self):
        return None if self.ratio_hembra < 0 else 100 - self.ratio_hembra * 12.5

    @property
    def grito(self):
        return f"https://raw.githubusercontent.com/PokeAPI/cries/main/cries/pokemon/latest/{self.id}.ogg"

    def acepta(self, respuesta):
        """¿Este texto nombra a este Pokémon? Vale en español, en inglés o el slug."""
        r = normalizar(respuesta)
        nombres = {normalizar(n) for n in (self.nombre, self.nombre_en, self.slug)}
        return bool(r) and r.replace(" ", "") in {n.replace(" ", "") for n in nombres}


class HabilidadPokemon(models.Model):
    pokemon = models.ForeignKey(Pokemon, models.CASCADE)
    habilidad = models.ForeignKey(Habilidad, models.CASCADE)
    oculta = models.BooleanField(default=False)
    orden = models.PositiveSmallIntegerField()

    class Meta:
        ordering = ["orden"]
        constraints = [models.UniqueConstraint(fields=["pokemon", "orden"], name="habilidad_por_orden")]


class Forma(Combatiente):
    class Clase(models.TextChoices):
        MEGA = "mega", "Megaevolución"
        GIGAMAX = "gigamax", "Gigamax"
        REGIONAL = "regional", "Forma regional"
        OTRA = "otra", "Otra forma"

    id = models.PositiveIntegerField(primary_key=True)
    pokemon = models.ForeignKey(Pokemon, models.CASCADE, related_name="formas")
    slug = models.SlugField(unique=True)
    clase = models.CharField(max_length=10, choices=Clase)

    class Meta:
        ordering = ["id"]
