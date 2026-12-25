import { $, avisar, copiar, enviar, selector, sumarCaptura } from "./comun.js";

const raiz = $("[data-diario]");
const d = (n) => $(`[data-${n}]`, raiz);
const ESTADOS = { si: "igual", cerca: "cerca", no: "distinto" };
const FLECHAS = { sube: "el secreto es mayor", baja: "el secreto es menor" };
let estado = JSON.parse($("#estado").textContent);

function fila({ pokemon, celdas }, nueva) {
  const f = document.createElement("div");
  f.className = `intento${nueva ? " nueva" : ""}`;
  const quien = document.createElement("div");
  quien.className = "quien";
  quien.append(Object.assign(new Image(52, 52), { src: pokemon.mini, alt: "" }), pokemon.nombre);
  f.append(quien);
  celdas.forEach((c, i) => {
    const celda = document.createElement("div");
    celda.className = `celda ${c.estado}`;
    celda.style.setProperty("--i", i);
    celda.append(c.texto);
    if (c.flecha) celda.append($(`template[data-flecha="${c.flecha}"]`, raiz).content.cloneNode(true));
    const lectura = document.createElement("span");
    lectura.className = "oculto-visual";
    lectura.textContent = `, ${ESTADOS[c.estado]}${c.flecha ? `, ${FLECHAS[c.flecha]}` : ""}`;
    celda.append(lectura);
    f.append(celda);
  });
  return f;
}

function pintarFinal() {
  d("quedan").textContent = estado.fin ? "" : `Te ${estado.quedan === 1 ? "queda 1 intento" : `quedan ${estado.quedan} intentos`}.`;
  d("probar").hidden = estado.fin;
  d("final").hidden = !estado.fin;
  if (!estado.fin) return;
  const p = estado.secreto;
  d("final-img").src = p.imagen;
  d("final-titulo").textContent = `Era ${p.nombre}`;
  const n = estado.filas.length;
  d("final-texto").textContent = estado.gano ? `Lo sacaste en ${n} ${n === 1 ? "intento" : "intentos"}.` : "Se acabaron los intentos. Mañana hay revancha.";
  d("final-ver").href = p.url;
}

const lista = d("intentos");
for (const f of estado.filas) lista.append(fila(f));
pintarFinal();

selector(d("probar"), async (p, control) => {
  const r = await enviar(raiz.dataset.url, { numero: p.numero });
  if (!r) return;
  if (r.fecha !== estado.fecha) return location.reload();
  estado = r;
  control.limpiar();
  lista.append(fila(r.filas.at(-1), true));
  sumarCaptura(r.nuevo);
  if (r.nuevo) avisar(`${r.secreto.nombre} es nuevo en tu colección`);
  setTimeout(pintarFinal, r.fin ? 1100 : 0);
  if (!r.fin) control.enfocar();
});

d("compartir").addEventListener("click", () => {
  const cuadro = { si: "🟩", cerca: "🟨", no: "⬛" };
  const filas = estado.filas.map((f) => f.celdas.map((c) => cuadro[c.estado]).join(""));
  copiar(`PokeSearch ${estado.fecha}: ${estado.gano ? filas.length : "X"}/8\n${filas.join("\n")}\n${location.href}`);
});

function reloj() {
  const ahora = new Date(), manana = new Date(ahora);
  manana.setHours(24, 0, 0, 0);
  const min = Math.ceil((manana - ahora) / 60000);
  d("reloj").textContent = min >= 60 ? `${Math.floor(min / 60)} h ${min % 60} min` : `${min} min`;
}
reloj();
setInterval(reloj, 20000);
