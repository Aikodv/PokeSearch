import { $, $$, enviar, selector, sumarCaptura } from "./comun.js";
import { campoDePuntos } from "./puntos.js";

const raiz = $("[data-adivinador]");
const d = (n) => $(`[data-${n}]`, raiz);
const colores = JSON.parse($("#colores").textContent);
const apagar = campoDePuntos(d("puntos"), colores);
let ocupado = false;

const PARTES = ["inicio", "respuestas", "propuesta", "revelar", "errores"];
const mostrar = (...visibles) => PARTES.forEach((p) => (d(p).hidden = !visibles.includes(p)));

async function jugar(datos) {
  if (ocupado) return;
  ocupado = true;
  const r = await enviar(raiz.dataset.url, datos);
  ocupado = false;
  if (r) pintar(r);
}

function pintar(r) {
  if (r.mapa) {
    apagar(r.mapa);
    d("quedan").textContent = r.quedan === 1 ? "Creo que ya sé cuál es" : `Dudo entre unos ${r.quedan}`;
  }
  d("deshacer").hidden = !r.puede_deshacer;
  d("numero").textContent = r.pregunta ? `Pregunta ${r.numero}` : "";

  if (r.pregunta) {
    mostrar("respuestas");
    d("dialogo").textContent = r.pregunta;
  } else if (r.propuesta) {
    mostrar("propuesta");
    d("dialogo").textContent = `¿Estás pensando en ${r.propuesta.nombre}?`;
    retrato(r.propuesta);
    d("propuesta-botones").hidden = false;
    d("fin").hidden = true;
  } else if (r.rendido) {
    mostrar("revelar");
    d("dialogo").textContent = "Me rindo, me ganaste. ¿En cuál estabas pensando?";
    d("quedan").textContent = "Esta vez no pude";
  } else if (r.fin) {
    const errores = r.contradicciones ?? [];
    mostrar("propuesta", ...(errores.length ? ["errores"] : []));
    retrato(r.pokemon);
    d("propuesta-botones").hidden = true;
    d("fin").hidden = false;
    d("ver").href = r.pokemon.url;
    const captura = r.nuevo ? ` ${r.pokemon.nombre} se suma a tu colección.` : "";
    d("dialogo").textContent = r.acertado
      ? `¡Lo sabía! Me tomó ${r.preguntas} preguntas.${captura}`
      : `¡${r.pokemon.nombre}! Lo voy a recordar para la próxima.${captura}`;
    $(".errores", raiz).replaceChildren(
      ...errores.map((e) => {
        const li = document.createElement("li");
        li.textContent = `${e.pregunta} Dijiste que ${e.dijiste}, y en mis datos es que ${e.era}.`;
        return li;
      }),
    );
    if (r.acertado) d("quedan").textContent = `Era ${r.pokemon.nombre}`;
    sumarCaptura(r.nuevo);
  }
}

function retrato(p) {
  const img = d("propuesta-img");
  img.style.visibility = "";
  img.src = p.imagen;
  img.alt = p.nombre;
}

for (const b of $$("[data-empezar]", raiz)) b.addEventListener("click", () => { apagar(); jugar({ accion: "empezar" }); });
for (const b of $$("[data-respuestas] button", raiz)) b.addEventListener("click", () => jugar({ accion: "responder", valor: b.value }));
for (const b of $$("[data-propuesta-botones] button", raiz)) b.addEventListener("click", () => jugar({ accion: "propuesta", valor: b.value }));
d("deshacer").addEventListener("click", () => jugar({ accion: "deshacer" }));
selector(d("revelar"), (p, control) => { control.limpiar(); jugar({ accion: "revelar", numero: p.numero }); });
