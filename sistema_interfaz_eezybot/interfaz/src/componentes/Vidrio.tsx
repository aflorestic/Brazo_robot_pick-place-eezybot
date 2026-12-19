// Lo que el vidrio de la página (estilo «Noche», vidrio.css) no puede hacer solo con CSS:
//   1. El vidrio de cada placa: un filtro SVG hecho a su medida. La cara acota el rango de lo que pasa por detrás (ni el
//      robot blanco encandila ni la mesa negra se pierde) y el canto dobla la imagen, como una plancha con el borde pulido.
//   2. La mesa vista desde arriba, con su transportador, detrás de las secciones que no muestran el robot.
//   3. Qué articulaciones se están moviendo, para encender el canto de su reloj (html[data-mueve]).
import * as React from "react";
import { createPortal } from "react-dom";

import { ARTS, useBanco, type Pose } from "@/banco";
import { useTema } from "@/componentes/comunes";

/* ------------------------------------------------------------------ 1. El vidrio */
const ANCHO = 14;    // píxeles del borde que doblan la imagen
const FUERZA = 24;   // cuánto la corren en el puro filo
const PLACAS = ["riel", "cabecera", "vista", "indicadores", "sensores", "telemetria", "mandos", "punto", "tarjeta", "pregunta"]
  .map((z) => `[data-zona="${z}"]`).join() + ', [data-zona="conectar"] > div > .hoja';

/** Cuánta luz sale por cada cantidad de luz que entra (0, 25, 50, 75 y 100 %). La cara frena los extremos; el canto, más delgado, menos. */
const HUMO = {
  noche: { cara: "0.035 0.235 0.33 0.38 0.41", canto: "0.07 0.40 0.58 0.68 0.75" },
  dia: { cara: "0.55 0.66 0.78 0.90 0.97", canto: "0.10 0.30 0.54 0.78 0.98" },
};

/** Mapa de la placa: el rojo y el verde dicen hacia dónde correr cada píxel (128 = quieto) y el azul, dónde empieza el canto. */
function dibujarMapa(w: number, h: number, radio: number) {
  const c = document.createElement("canvas");
  c.width = w; c.height = h;
  const g = c.getContext("2d")!;
  g.fillStyle = "rgb(128,128,0)";
  g.fillRect(0, 0, w, h);
  const img = g.getImageData(0, 0, w, h), d = img.data;
  const r = Math.min(radio, w / 2, h / 2);
  for (let y = 0; y < h; y++) {
    const alBorde = y < ANCHO || y >= h - ANCHO || y < r || y >= h - r;
    for (let x = 0; x < w; x++) {
      if (!alBorde && x === ANCHO) x = Math.max(x, w - ANCHO);   // el centro no se toca
      // Distancia al borde de un rectángulo de esquinas redondas, y hacia dónde queda el centro
      const px = x + 0.5 - w / 2, py = y + 0.5 - h / 2;
      const qx = Math.abs(px) - (w / 2 - r), qy = Math.abs(py) - (h / 2 - r);
      const esquina = qx > 0 && qy > 0, largo = esquina ? Math.hypot(qx, qy) : Math.max(qx, qy);
      const hondo = Math.max(0, r - largo) / ANCHO;
      if (hondo >= 1) continue;
      const nx = esquina ? qx / largo : qx > qy ? 1 : 0, ny = esquina ? qy / largo : qx > qy ? 0 : 1;
      const k = (1 - hondo) ** 2, i = (y * w + x) * 4;
      d[i] = 128 - Math.sign(px) * nx * k * 127;
      d[i + 1] = 128 - Math.sign(py) * ny * k * 127;
      d[i + 2] = 255 * Math.min(1, (1 - hondo) * 2);
    }
  }
  g.putImageData(img, 0, 0);
  return c.toDataURL();
}

const curva = (t: string) => `<feComponentTransfer>${["R", "G", "B"].map((c) => `<feFunc${c} type="table" tableValues="${t}"/>`).join("")}</feComponentTransfer>`;

/** Solo los navegadores de la familia de Chromium dibujan un filtro SVG como fondo. En los demás queda el vidrio de respaldo de vidrio.css. */
const doblaLuz = () => "chrome" in window && CSS.supports("backdrop-filter", "url(#a)");

/** La lente es para la computadora (en el celular las placas pasan sobre texto, que se vería doblado, y cuesta batería) y para quien no pidió menos transparencia. */
const CON_LENTE = "(min-width: 1024px) and (prefers-reduced-transparency: no-preference) and (prefers-contrast: no-preference)";
function useConLente() {
  return React.useSyncExternalStore((avisar) => {
    const m = matchMedia(CON_LENTE);
    m.addEventListener("change", avisar);
    return () => m.removeEventListener("change", avisar);
  }, () => matchMedia(CON_LENTE).matches);
}

const mapas = new WeakMap<HTMLElement, { medida: string; url: string }>();   // al cambiar de tema sirve el mismo
function mapaDe(el: HTMLElement, w: number, h: number) {
  const radio = parseFloat(getComputedStyle(el).borderTopLeftRadius) || 0, medida = [w, h, radio].join();
  let m = mapas.get(el);
  if (m?.medida !== medida) mapas.set(el, m = { medida, url: dibujarMapa(w, h, radio) });
  return m.url;
}

function useVidrio(oscuro: boolean) {
  const conLente = useConLente();
  React.useLayoutEffect(() => {   // antes de pintar: si no, se ve un instante el vidrio de respaldo
    if (!conLente || !doblaLuz()) return;
    const raiz = document.documentElement, humo = oscuro ? HUMO.noche : HUMO.dia;
    const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    svg.setAttribute("aria-hidden", "true");
    svg.style.cssText = "position:fixed;width:0;height:0";
    document.body.append(svg);
    raiz.dataset.lente = "";
    const puestos = new Map<HTMLElement, SVGFilterElement>();
    let n = 0;

    const medir = (el: HTMLElement) => {
      const w = el.offsetWidth, h = el.offsetHeight;
      if (!w || !h) return;
      const f = document.createElementNS("http://www.w3.org/2000/svg", "filter");
      // Cada medida estrena nombre: si cambiara solo el contenido del filtro, el navegador seguiría usando el anterior.
      f.id = `vidrio-${oscuro ? "n" : "d"}${++n}`;
      for (const [k, v] of Object.entries({ x: "0", y: "0", width: "1", height: "1", "color-interpolation-filters": "sRGB" })) f.setAttribute(k, v);
      f.innerHTML = `
        <feImage href="${mapaDe(el, w, h)}" x="0" y="0" width="${w}" height="${h}" preserveAspectRatio="none" result="mapa"/>
        <feGaussianBlur in="SourceGraphic" stdDeviation="1.6"/>${curva(humo.cara).replace("<feComponentTransfer>", '<feComponentTransfer result="cara">')}
        <feDisplacementMap in="SourceGraphic" in2="mapa" scale="${FUERZA * 2}" xChannelSelector="R" yChannelSelector="G"/>${curva(humo.canto).replace("<feComponentTransfer>", '<feComponentTransfer result="doblada">')}
        <feColorMatrix in="mapa" values="0 0 0 0 0  0 0 0 0 0  0 0 0 0 0  0 0 1 0 0" result="borde"/>
        <feComposite in="doblada" in2="borde" operator="in" result="canto"/>
        <feMerge><feMergeNode in="cara"/><feMergeNode in="canto"/></feMerge>`;
      svg.append(f);
      el.style.setProperty("--lente", `url(#${f.id})`);
      puestos.get(el)?.remove();
      puestos.set(el, f);
    };

    const medidas = new ResizeObserver((entradas) => entradas.forEach((e) => medir(e.target as HTMLElement)));
    const buscar = () => {
      for (const [el, f] of puestos) if (!el.isConnected) { medidas.unobserve(el); f.remove(); puestos.delete(el); }
      document.querySelectorAll<HTMLElement>(PLACAS).forEach((el) => { if (!puestos.has(el)) medidas.observe(el); });
    };
    buscar();
    // Cada sección trae sus placas, y algunas llegan después (los reportes, la pregunta del banco)
    const trae = (l: NodeList) => [...l].some((x) => x instanceof HTMLElement && (x.matches(PLACAS) || x.querySelector(PLACAS)));
    const paginas = new MutationObserver((cambios) => { if (cambios.some((c) => trae(c.addedNodes) || trae(c.removedNodes))) buscar(); });
    const main = document.querySelector("main");
    if (main) paginas.observe(main, { childList: true, subtree: true });

    return () => {
      medidas.disconnect(); paginas.disconnect(); svg.remove();
      puestos.forEach((_, el) => el.style.removeProperty("--lente"));
      delete raiz.dataset.lente;
    };
  }, [oscuro, conLente]);
}

/* ------------------------------------------------------------------ 2. La mesa, vista desde arriba */
const CX = 720, CY = 1010;
const punto = (g: number, r: number) => `${(CX + r * Math.cos((g * Math.PI) / 180)).toFixed(1)} ${(CY - r * Math.sin((g * Math.PI) / 180)).toFixed(1)}`;

function Mesa() {
  return (
    <svg className="mesa-fondo" aria-hidden="true" viewBox="0 0 1440 900" preserveAspectRatio="xMidYMax slice" fill="none" stroke="currentColor">
      {[300, 560, 820].map((r) => <circle key={r} cx={CX} cy={CY} r={r} strokeWidth={1.6} />)}
      {Array.from({ length: 37 }, (_, i) => i * 5).map((g) => (
        <path key={g} d={`M${punto(g, g % 15 ? 806 : 300)}L${punto(g, g % 45 ? 820 : 850)}`} strokeWidth={g % 45 ? 1 : 1.8} strokeDasharray={g % 45 && !(g % 15) ? "7 10" : undefined} />
      ))}
    </svg>
  );
}

/* ------------------------------------------------------------------ 3. Lo que se mueve */
const SE_APAGA = 350;   // ms sin cambios para darla por quieta (el estado llega 10 veces por segundo)

function useMueve() {
  const pos = useBanco((e) => e.estado?.posiciones);
  const antes = React.useRef<Pose | undefined>(undefined);
  const vence = React.useRef<Partial<Record<keyof Pose, number>>>({});
  React.useEffect(() => {
    const ahora = performance.now();
    for (const a of ARTS) if (pos && antes.current && pos[a] !== antes.current[a]) vence.current[a] = ahora + SE_APAGA;
    antes.current = pos;
    const marcar = () => {
      const mueve = ARTS.filter((a) => (vence.current[a] ?? 0) > performance.now()).join(" ").toLowerCase();
      if (document.documentElement.dataset.mueve !== mueve) document.documentElement.dataset.mueve = mueve;
    };
    marcar();
    const id = window.setTimeout(marcar, SE_APAGA + 20);   // al quedarse quieto puede no llegar otro estado
    return () => window.clearTimeout(id);
  }, [pos]);
  React.useEffect(() => () => { delete document.documentElement.dataset.mueve; }, []);
}

/** Se monta una sola vez, dentro de la aplicación. */
export function Vidrio() {
  const [oscuro] = useTema();
  useVidrio(oscuro);
  useMueve();
  return createPortal(<Mesa />, document.body);
}
