// Funciones compartidas. Este archivo solo exporta: lo que se ejecuta al cargar va en base.js,
// porque publicado este módulo puede llegar con otro nombre y correría dos veces.

export const $ = (selector, raiz = document) => raiz.querySelector(selector);
export const $$ = (selector, raiz = document) => [...raiz.querySelectorAll(selector)];

const cuerpo = document.body.dataset;
export const rutaArte = (numero, tam = 128) => cuerpo.arte.replace("/0/128/", `/${numero}/${tam}/`);
export const rutaFicha = (slug) => cuerpo.ficha.replace("SLUG", slug);

export function avisar(texto, clase = "") {
  const p = document.createElement("p");
  p.className = `aviso ${clase}`;
  p.textContent = texto;
  $(".avisos").append(p);
  setTimeout(() => p.remove(), 4500);
}

/** Envía una jugada. Si algo falla muestra el motivo y devuelve null. */
export async function enviar(url, datos) {
  try {
    const r = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json", Accept: "application/json", "X-CSRFToken": $('meta[name="csrf"]').content },
      body: JSON.stringify(datos),
    });
    const salida = await r.json();
    if (r.ok) return salida;
    avisar(salida.error ?? "No se pudo completar. Vuelve a intentarlo.", "error");
  } catch {
    avisar("No hay conexión con el servidor. Vuelve a intentarlo.", "error");
  }
  return null;
}

export function sumarCaptura(nuevo) {
  if (!nuevo) return;
  const contador = $("[data-capturados]");
  contador.textContent = Number(contador.textContent) + 1;
}

export async function copiar(texto) {
  try {
    await navigator.clipboard.writeText(texto);
    avisar("Copiado");
  } catch {
    prompt("Copia el texto:", texto);
  }
}

export function sonar(url) {
  const audio = new Audio(url);
  audio.volume = 0.35;
  audio.play().catch(() => avisar("No se pudo reproducir el sonido.", "error"));
  return audio;
}

// --- Buscador con sugerencias ----------------------------------------------

let indice;
const pedirIndice = () =>
  (indice ??= fetch(cuerpo.indice)
    .then((r) => r.json())
    .then((d) => d.pokemon.map(([numero, nombre, slug, busqueda]) => ({ numero, nombre, slug, busqueda })))
    .catch(() => {
      indice = undefined;
      return [];
    }));

const normalizar = (t) =>
  t.replace(/['’]/g, "").replace("♀", " hembra").replace("♂", " macho").normalize("NFKD").replace(/[\u0300-\u036f]/g, "").toLowerCase()
    .replace(/[^a-z0-9]+/g, " ").trim();

function buscar(lista, texto) {
  const q = normalizar(texto);
  if (!q) return [];
  if (/^\d+$/.test(q)) {
    const n = String(Number(q));
    return lista.filter((p) => String(p.numero).startsWith(n)).slice(0, 7);
  }
  const puntaje = (p) => (normalizar(p.nombre) === q ? 0 : p.busqueda.startsWith(q) ? 1 : p.busqueda.includes(` ${q}`) ? 2 : 3);
  return lista.filter((p) => p.busqueda.includes(q)).sort((a, b) => puntaje(a) - puntaje(b) || a.numero - b.numero).slice(0, 7);
}

/** Convierte un campo de texto en un combobox. `alElegir` recibe {numero, nombre, slug}. */
export function sugeridor(raiz, alElegir) {
  const campo = $("input", raiz);
  const lista = document.createElement("ul");
  const id = `s${Math.random().toString(36).slice(2, 8)}`;
  let opciones = [], marcada = -1;
  Object.assign(lista, { className: "sugerencias", id, hidden: true });
  lista.setAttribute("role", "listbox");
  raiz.append(lista);
  for (const [k, v] of Object.entries({ role: "combobox", "aria-expanded": "false", "aria-controls": id, "aria-autocomplete": "list" })) campo.setAttribute(k, v);

  const cerrar = () => {
    lista.hidden = true;
    marcada = -1;
    campo.setAttribute("aria-expanded", "false");
    campo.removeAttribute("aria-activedescendant");
  };
  const marcar = (i) => {
    marcada = i;
    [...lista.children].forEach((li, n) => li.setAttribute("aria-selected", n === i));
    if (i >= 0) {
      campo.setAttribute("aria-activedescendant", `${id}-${i}`);
      lista.children[i].scrollIntoView({ block: "nearest" });
    }
  };
  const elegir = (p) => {
    campo.value = p.nombre;
    cerrar();
    alElegir?.(p);
  };
  const abrir = async () => {
    const texto = campo.value;
    const todos = await pedirIndice();
    if (texto !== campo.value || document.activeElement !== campo) return;
    opciones = buscar(todos, texto);
    if (!texto.trim()) return cerrar();
    lista.replaceChildren(
      ...opciones.map((p, i) => {
        const li = document.createElement("li");
        li.id = `${id}-${i}`;
        li.setAttribute("role", "option");
        const img = Object.assign(new Image(44, 44), { src: rutaArte(p.numero), alt: "" });
        const num = document.createElement("small");
        num.textContent = String(p.numero).padStart(4, "0");
        li.append(img, p.nombre, num);
        li.addEventListener("pointerdown", (e) => {
          e.preventDefault();
          elegir(p);
        });
        return li;
      }),
    );
    if (!opciones.length) {
      const li = document.createElement("li");
      li.className = "vacio";
      li.textContent = "No hay ningún Pokémon con ese nombre.";
      lista.append(li);
    }
    lista.hidden = false;
    campo.setAttribute("aria-expanded", "true");
    if (opciones.length) marcar(0);
  };

  campo.addEventListener("focus", pedirIndice, { once: true });
  campo.addEventListener("input", () => {
    raiz.dispatchEvent(new Event("cambio"));
    abrir();
  });
  campo.addEventListener("blur", cerrar);
  campo.addEventListener("keydown", (e) => {
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      if (lista.hidden) return abrir();
      if (opciones.length) marcar((marcada + (e.key === "ArrowDown" ? 1 : -1) + opciones.length) % opciones.length);
    } else if (e.key === "Enter" && !lista.hidden && opciones[marcada]) {
      e.preventDefault();
      elegir(opciones[marcada]);
    } else if (e.key === "Escape" && !lista.hidden) {
      e.preventDefault();
      cerrar();
    }
  });
  return { limpiar: () => { campo.value = ""; cerrar(); }, enfocar: () => campo.focus() };
}

/** Sugeridor dentro de un formulario: guarda el elegido y lo entrega al enviar. */
export function selector(formulario, alEnviar) {
  const raiz = $(".sugeridor", formulario);
  let elegido = null;
  const control = sugeridor(raiz, (p) => {
    elegido = p;
    $("button:not([type=button])", formulario)?.focus();
  });
  raiz.addEventListener("cambio", () => (elegido = null));
  formulario.addEventListener("submit", async (e) => {
    e.preventDefault();
    const pegado = (t) => normalizar(t).replaceAll(" ", "");
    const escrito = pegado($("input", raiz).value);
    elegido ??= (await pedirIndice()).find((p) => pegado(p.nombre) === escrito) ?? null;
    if (!elegido) return avisar("Elige un Pokémon de la lista.", "error");
    const p = elegido;
    elegido = null;
    alEnviar(p, control);
  });
  return control;
}
