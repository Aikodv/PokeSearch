# PokeSearch

Pokédex en español con los 1025 Pokémon y tres juegos, hecha con Django y los datos de [PokeAPI](https://pokeapi.co).

Nació en 2022 como nuestro primer proyecto universitario en Django (equipo Fromware). Esta es la segunda versión, reconstruida desde cero. El código original sigue en el historial de git.

| | |
| --- | --- |
| ![Portada: hay que reconocer un Pokémon por su silueta](docs/capturas/portada.webp) | ![Pokédex con búsqueda y filtros por tipo](docs/capturas/pokedex.webp) |
| ![Ficha de Charizard con sus tipos y formas](docs/capturas/ficha.webp) | ![Adivinador a mitad de una partida, en tema oscuro](docs/capturas/adivinador.webp) |

## Cómo iniciarlo

En Windows, doble clic en `iniciar.bat`. La primera vez instala lo necesario y después abre la página sola.

O a mano, con Python 3.12 o superior:

```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python manage.py preparar
python manage.py runserver
```

Y abre http://localhost:8000. `preparar` crea la base de datos y carga los Pokémon desde un archivo incluido en el repo. Las ilustraciones y los gritos se bajan de internet la primera vez que se ven y quedan guardados en `.cache/`.

## Qué tiene

- **Adivinador**: piensas en un Pokémon y lo adivina. Elige la pregunta que más información le da en cada momento, tolera respuestas equivocadas y aprende cuáles son los más elegidos.
- **¿Quién es ese Pokémon?**: por silueta o por grito, con vidas, rachas, pistas y ranking.
- **Diario**: un Pokémon secreto por día, igual para todos, con ocho intentos.
- **Pokédex**: búsqueda y filtros, fichas con estadísticas, evoluciones, megas y formas regionales, debilidades, movimientos, versión shiny y gritos.
- **Equipo, comparador y tabla de tipos**: revisa las debilidades de tu equipo y compártelo con un enlace.
- **Colección**: cada Pokémon que reconoces queda capturado. Funciona sin cuenta, y al crear una se guarda en ella.

## Cómo está organizado

| Carpeta | Qué hay |
| --- | --- |
| `pokedex/` | Modelos, filtros, fichas, tipos, imágenes y API |
| `juegos/` | Adivinador (`motor.py`), siluetas (`quien.py`) y diario (`diario.py`) |
| `cuentas/` | Registro, colección y equipos |
| `templates/`, `static/` | La interfaz. No necesita Node ni compilar nada |

## Comandos útiles

```
python manage.py test --parallel 4     # tests
python manage.py createsuperuser       # para entrar a /admin/
python manage.py actualizar_datos      # baja datos nuevos de PokeAPI; después corre preparar
```

## Publicarlo

Define `DEBUG=0`, `SECRET_KEY` y `ALLOWED_HOSTS` como variables de entorno, corre `python manage.py collectstatic` y sírvelo con HTTPS desde un servidor WSGI (`config.wsgi`).

Proyecto de fans sin fines de lucro. Pokémon es marca de Nintendo, Game Freak y Creatures.
