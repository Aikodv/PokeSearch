import { $, $$ } from "./comun.js";

const formulario = $("[data-dos-tipos]");
formulario.addEventListener("change", (e) => {
  const marcados = $$("input:checked", formulario);
  if (marcados.length > 2) marcados.find((c) => c !== e.target).checked = false;
  formulario.requestSubmit();
});
