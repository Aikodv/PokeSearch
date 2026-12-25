import { $, $$, avisar } from "./comun.js";

const formulario = $("[data-filtros]"), tarjetas = $("[data-tarjetas]"), limpiar = $("[data-limpiar]");
let pedido = null, espera = 0;

const traer = (url, señal) =>
  fetch(url, { headers: { "X-Parcial": "1" }, signal: señal }).then((r) => {
    if (!r.ok) throw new Error(r.status);
    return r.text();
  });

function direccion() {
  const p = new URLSearchParams();
  for (const [k, v] of new FormData(formulario)) if (v && !(k === "orden" && v === "numero")) p.append(k, v);
  const texto = p.toString();
  return location.pathname + (texto ? `?${texto}` : "");
}

async function filtrar(url = direccion(), anotar = true) {
  pedido?.abort();
  pedido = new AbortController();
  tarjetas.classList.add("cargando");
  try {
    const html = await traer(url, pedido.signal);
    tarjetas.innerHTML = html;
    if (anotar) history.pushState(null, "", url);
    limpiar.hidden = !location.search;
    $("[data-total]").textContent = $("[data-cuantos]", tarjetas).dataset.cuantos;
    vigilar();
  } catch (e) {
    if (e.name === "AbortError") return;
    avisar("No se pudo filtrar. Vuelve a intentarlo.", "error");
  }
  tarjetas.classList.remove("cargando");
}

formulario.addEventListener("submit", (e) => { e.preventDefault(); filtrar(); });
formulario.addEventListener("input", (e) => {
  if (e.target.name === "tipo" && e.target.checked) {
    const marcados = $$("[name=tipo]:checked", formulario);
    if (marcados.length > 2) marcados.find((c) => c !== e.target).checked = false;
  }
  clearTimeout(espera);
  espera = setTimeout(filtrar, e.target.name === "q" ? 220 : 0);
});
limpiar.addEventListener("click", (e) => {
  e.preventDefault();
  for (const c of $$("input", formulario)) {
    if (c.type === "checkbox") c.checked = false;
    else if (c.type === "radio") c.checked = c.value === "";
    else c.value = "";
  }
  for (const s of $$("select", formulario)) s.selectedIndex = 0;
  filtrar();
});
addEventListener("popstate", () => location.reload());

// Al acercarse al final se carga la página siguiente sola.
const ojo = new IntersectionObserver((entradas) => { if (entradas.some((e) => e.isIntersecting)) mas(); }, { rootMargin: "600px" });
let cargando = false;
async function mas() {
  const boton = $("[data-mas]", tarjetas);
  if (!boton || cargando) return;
  cargando = true;
  try {
    const html = await traer(boton.href);
    if (boton.isConnected) boton.parentElement.outerHTML = html;
  } catch {
    avisar("No se pudieron cargar más. Vuelve a intentarlo.", "error");
    cargando = false;
    return;
  }
  cargando = false;
  vigilar();
}
function vigilar() {
  ojo.disconnect();
  const boton = $("[data-mas]", tarjetas);
  if (boton) ojo.observe(boton);
}
tarjetas.addEventListener("click", (e) => { if (e.target.closest("[data-mas]")) { e.preventDefault(); mas(); } });
vigilar();
