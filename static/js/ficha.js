import { $, avisar, enviar, sonar } from "./comun.js";

const favorito = $("[data-favorito]");
favorito.addEventListener("submit", async (e) => {
  e.preventDefault();
  const r = await enviar(favorito.action, {});
  if (!r) return;
  const boton = $("button", favorito);
  boton.setAttribute("aria-pressed", r.favorito);
  $("span", boton).textContent = r.favorito ? "En favoritos" : "Favorito";
});

$("[data-sonar]").addEventListener("click", (e) => sonar(e.currentTarget.dataset.sonar));

const imagen = $(".ilustracion"), shiny = $("[data-shiny]");
shiny.addEventListener("click", () => {
  const poner = shiny.getAttribute("aria-pressed") !== "true";
  const nueva = new Image();
  nueva.onload = () => {
    imagen.src = nueva.src;
    shiny.setAttribute("aria-pressed", poner);
  };
  nueva.onerror = () => avisar("No hay imagen shiny disponible para este.", "error");
  nueva.src = poner ? imagen.dataset.brillante : imagen.dataset.normal;
});
