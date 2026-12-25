import { $, selector } from "./comun.js";

const formulario = $("[data-agregar]");
if (formulario) {
  selector(formulario, (p) => {
    formulario.elements.numero.value = p.numero;
    formulario.submit();
  });
}
