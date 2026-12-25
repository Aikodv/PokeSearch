import { $, $$, avisar, enviar, sonar, sugeridor, sumarCaptura } from "./comun.js";

function iniciar(panel) {
  const sala = panel.dataset.quien;
  const d = (n) => $(`[data-${n}]`, panel);
  const sombra = $(".sombra", panel), real = $(".real", panel), signo = d("signo"), campo = $("[data-escribir] input", panel);
  let config = {}, ronda = null, ocupado = false, audio = null;

  const pedir = async (datos) => {
    if (ocupado) return null;
    ocupado = true;
    try {
      return await enviar(panel.dataset.url, { sala, ...datos });
    } finally {
      ocupado = false;
    }
  };
  const ver = (n, si) => (d(n) ? (d(n).hidden = !si) : null);
  const escuchar = () => {
    audio?.pause();
    audio = sonar(ronda.medio);
  };

  function marcador(r) {
    if (sala === "portada") return;
    ver("marcador", true);
    d("puntos").textContent = r.puntos;
    d("racha").textContent = r.racha;
    d("vidas").setAttribute("aria-label", `${r.vidas} vidas`);
    $$(".bola", d("vidas")).forEach((b, i) => b.classList.toggle("perdida", i >= r.vidas));
  }

  function mostrar(r) {
    ronda = r;
    panel.classList.remove("revelado");
    marcador(r);
    d("titulo").textContent = "¿Quién es ese Pokémon?";
    for (const n of ["japones", "mensaje", "siguiente", "ver", "guardar"]) ver(n, false);
    d("siguiente").textContent = "Otro Pokémon";
    d("pistas").replaceChildren();
    ver("pista", true);
    ver("rendirse", r.modo === "escribir");
    real.hidden = true;
    real.removeAttribute("src");

    const porGrito = r.reto === "grito";
    signo.hidden = false;
    sombra.hidden = true;
    ver("grito", porGrito);
    if (porGrito) escuchar();
    else {
      sombra.onload = () => { sombra.hidden = false; signo.hidden = true; };
      sombra.onerror = () => avisar("No se pudo cargar la silueta. Revisa tu conexión a internet y pide otro Pokémon.", "error") ?? ver("siguiente", true);
      sombra.src = r.medio;
    }

    d("opciones").replaceChildren(
      ...r.opciones.map((nombre) => {
        const b = document.createElement("button");
        Object.assign(b, { type: "button", className: "boton claro", textContent: nombre });
        b.addEventListener("click", () => responder(nombre));
        return b;
      }),
    );
    ver("escribir", r.modo === "escribir");
    if (r.modo === "escribir") { campo.value = ""; campo.focus({ preventScroll: true }); }
    const barra = d("rapidez");
    barra.hidden = sala === "portada";
    barra.classList.remove("corre");
    void barra.offsetWidth;
    barra.classList.add("corre");
  }

  async function responder(texto) {
    const r = await pedir({ accion: "responder", texto });
    if (!r) return;
    const p = r.pokemon;
    d("rapidez").classList.remove("corre");
    for (const n of ["escribir", "pista", "rendirse", "grito", "rapidez"]) ver(n, false);
    for (const b of $$("button", d("opciones"))) {
      b.disabled = true;
      if (b.textContent === p.nombre) b.classList.add("bien");
      else if (b.textContent === texto) b.classList.add("mal");
    }
    signo.hidden = true;
    real.hidden = false;
    real.alt = p.nombre;
    real.onload = () => requestAnimationFrame(() => panel.classList.add("revelado"));
    real.src = p.imagen;

    marcador(r);
    d("titulo").textContent = `¡Es ${p.nombre}!`;
    d("japones").textContent = p.ja;
    ver("japones", true);
    const partes = [];
    if (r.acierto) partes.push(sala === "portada" ? "¡Correcto!" : `¡Correcto! Ganas ${r.ganados} puntos.`);
    else partes.push(r.terminada && sala !== "portada" ? "Se acabaron las vidas." : "Esta vez no era.");
    if (r.nuevo) partes.push(`${p.nombre} es nuevo en tu colección.`);
    if (r.terminada && sala !== "portada") partes.push(`Terminaste con ${r.puntos} puntos, ${r.aciertos} aciertos y ${r.mejor} seguidos. Es el puesto ${r.puesto} del ranking.`);
    d("mensaje").textContent = partes.join(" ");
    ver("mensaje", true);
    sumarCaptura(r.nuevo);
    d("ver").href = p.url;
    ver("ver", true);
    ronda.terminada = r.terminada;
    ver("guardar", r.terminada && sala !== "portada" && r.puntos > 0);
    d("siguiente").textContent = r.terminada && sala !== "portada" ? "Jugar otra vez" : "Otro Pokémon";
    ver("siguiente", true);
    d("siguiente").focus({ preventScroll: true });
  }

  const nueva = async () => {
    const r = await pedir({ accion: "nueva", ...config });
    if (r) mostrar(r);
    return r;
  };

  sugeridor($("[data-escribir] .sugeridor", panel));
  d("escribir").addEventListener("submit", (e) => {
    e.preventDefault();
    if (campo.value.trim()) responder(campo.value);
  });
  d("rendirse")?.addEventListener("click", () => responder(""));
  d("grito").addEventListener("click", escuchar);
  d("siguiente").addEventListener("click", async () => {
    if (ronda.terminada) return nueva();
    const r = await pedir({ accion: "siguiente" });
    if (r) mostrar(r);
  });
  d("pista").addEventListener("click", async () => {
    const r = await pedir({ accion: "pista" });
    if (!r) return;
    const li = document.createElement("li");
    li.textContent = r.pista;
    d("pistas").append(li);
    ver("pista", r.pistas_quedan > 0);
  });
  d("guardar").addEventListener("submit", async (e) => {
    e.preventDefault();
    const nombre = $("input", e.target)?.value ?? "";
    if (await pedir({ accion: "guardar", nombre })) {
      ver("guardar", false);
      avisar("Puntaje guardado en el ranking");
    }
  });
  // Con cuatro opciones también se puede jugar con las teclas 1 a 4.
  document.addEventListener("keydown", (e) => {
    if (e.target.closest?.("input, dialog") || e.ctrlKey || e.metaKey || panel.closest("[hidden]")) return;
    const b = $$("button", d("opciones"))[Number(e.key) - 1];
    if (b && !b.disabled) b.click();
  });

  return { empezar: (c) => { config = c; return nueva(); } };
}

const panel = $("[data-quien]");
const juego = iniciar(panel);

if (panel.dataset.quien === "portada") {
  juego.empezar({ modo: "opciones", reto: "silueta" });
} else {
  const formulario = $("[data-preparar]"), preparacion = $("[data-preparacion]"), zona = $("[data-juego]");
  formulario.addEventListener("submit", async (e) => {
    e.preventDefault();
    const datos = new FormData(formulario);
    zona.hidden = false;
    const r = await juego.empezar({ reto: datos.get("reto"), modo: datos.get("modo"), gens: datos.getAll("gens").map(Number) });
    zona.hidden = !r;
    preparacion.hidden = !!r;
    if (r) {
      scrollTo({ top: 0 });
      if (datos.get("cancion") && datos.get("reto") !== "grito") sonar(formulario.dataset.cancion);
    }
  });
  $("[data-cambiar]").addEventListener("click", () => {
    zona.hidden = true;
    preparacion.hidden = false;
  });
}
