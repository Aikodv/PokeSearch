// Se carga una vez en todas las páginas: buscador global, tema, menú y avisos.

import { $, $$, copiar, rutaFicha, sugeridor } from "./comun.js";

for (const raiz of $$('[data-sugeridor="escribir"]')) sugeridor(raiz);

const buscador = $("dialog.buscador");
sugeridor($("[data-sugeridor=ir]"), (p) => (location.href = rutaFicha(p.slug)));
const abrirBuscador = () => {
  buscador.showModal();
  $("input", buscador).select();
};
for (const b of $$("[data-abrir-busqueda]")) b.addEventListener("click", abrirBuscador);
buscador.addEventListener("click", (e) => e.target === buscador && buscador.close());
document.addEventListener("keydown", (e) => {
  const escribiendo = e.target.closest?.("input, textarea, select");
  if ((e.key === "/" && !escribiendo) || (e.key.toLowerCase() === "k" && (e.ctrlKey || e.metaKey))) {
    e.preventDefault();
    if (!buscador.open) abrirBuscador();
  }
});

// --- Tema, menú y avisos ----------------------------------------------------

$("[data-tema-boton]").addEventListener("click", () => {
  const actual = document.documentElement.dataset.tema ?? (matchMedia("(prefers-color-scheme: dark)").matches ? "oscuro" : "claro");
  const tema = actual === "oscuro" ? "claro" : "oscuro";
  document.documentElement.dataset.tema = tema;
  try { localStorage.tema = tema; } catch {}
});

const menu = $(".menu-movil");
document.addEventListener("click", (e) => { if (!menu.contains(e.target)) menu.open = false; });
menu.addEventListener("keydown", (e) => { if (e.key === "Escape") { menu.open = false; $("summary", menu).focus(); } });

for (const p of $$(".avisos .aviso")) setTimeout(() => p.remove(), 5000);
for (const b of $$("[data-copiar]")) b.addEventListener("click", () => copiar(b.dataset.copiar));
for (const f of $$("[data-confirmar]")) f.addEventListener("submit", (e) => { if (!confirm(f.dataset.confirmar)) e.preventDefault(); });

// Si una ilustración no carga, queda el espacio limpio en vez del ícono roto.
document.addEventListener("error", (e) => { if (e.target.tagName === "IMG" && e.target.src.includes("/arte/")) e.target.style.visibility = "hidden"; }, true);
