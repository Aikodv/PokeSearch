// El campo de puntos: un punto por Pokémon, más grande mientras más probable.

export function campoDePuntos(lienzo, colores) {
  const ctx = lienzo.getContext("2d");
  const total = colores.length;
  const quieto = matchMedia("(prefers-reduced-motion: reduce)").matches;
  let actual = new Float32Array(total).fill(1), meta = actual.slice(), cuadro = 0, columnas, paso;

  function medir() {
    const ancho = lienzo.clientWidth || 500;
    columnas = ancho < 420 ? 32 : 41;
    paso = ancho / columnas;
    const alto = Math.ceil(total / columnas) * paso;
    const dpr = devicePixelRatio || 1;
    lienzo.width = ancho * dpr;
    lienzo.height = alto * dpr;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    pintar();
  }
  function pintar() {
    ctx.clearRect(0, 0, lienzo.width, lienzo.height);
    ctx.strokeStyle = "rgb(90 110 160 / .55)"; // para que los blancos y negros no se pierdan en el fondo
    ctx.lineWidth = 0.8;
    for (let i = 0; i < total; i++) {
      const v = actual[i];
      ctx.globalAlpha = 0.16 + 0.84 * v;
      ctx.fillStyle = colores[i];
      ctx.beginPath();
      ctx.arc((i % columnas + 0.5) * paso, (Math.floor(i / columnas) + 0.5) * paso, paso * (0.13 + 0.31 * v), 0, 7);
      ctx.fill();
      ctx.stroke();
    }
  }
  function animar() {
    let falta = 0;
    for (let i = 0; i < total; i++) {
      actual[i] += (meta[i] - actual[i]) * (quieto ? 1 : 0.14);
      falta = Math.max(falta, Math.abs(meta[i] - actual[i]));
    }
    pintar();
    cuadro = falta > 0.004 ? requestAnimationFrame(animar) : 0;
  }
  new ResizeObserver(medir).observe(lienzo);
  medir();
  return (mapa) => {
    meta = Float32Array.from(mapa ?? "9".repeat(total), (c) => c / 9);
    if (!cuadro) cuadro = requestAnimationFrame(animar);
  };
}

const suelto = document.querySelector("canvas[data-puntos]");
if (suelto && !document.querySelector("[data-adivinador]")) {
  campoDePuntos(suelto, JSON.parse(document.getElementById("colores").textContent));
}
