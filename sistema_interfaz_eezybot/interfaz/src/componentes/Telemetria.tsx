// Telemetría: el ángulo de cada articulación en los últimos 30 s, en una tira por articulación, cada una con su propio
// rango. Se eligió en la parte 5 del rediseño («Tiras»; referencia: 21st.dev, Spark Table de Isaiah).
import * as React from "react";

import { ARTS, COLOR_VAR, NOMBRES, leer, useBanco, type Art, type Pose } from "@/banco";
import { cn } from "@/lib/utils";

const VENTANA_MS = 30000;
interface Muestra { t: number; pos: Pose; obj: Pose }

export function Telemetria() {
  const muestras = React.useRef<Muestra[]>([]);
  React.useEffect(() => {
    const id = window.setInterval(() => {
      const e = leer();
      if (!e.estado) return;
      const t = performance.now();
      muestras.current.push({ t, pos: { ...e.estado.posiciones }, obj: { ...e.estado.posiciones, ...e.objetivo } });
      while (muestras.current.length && muestras.current[0].t < t - VENTANA_MS - 1000) muestras.current.shift();
    }, 100);
    return () => window.clearInterval(id);
  }, []);
  return <section aria-label="Telemetría" data-zona="telemetria" className="hoja flex flex-col lg:min-h-[120px] lg:flex-1"><Tiras muestras={muestras} /></section>;
}

/* ------------------------------------------------------------------ el lienzo: se redibuja solo, unas 30 veces por segundo */
const VACIO = { min: 0, max: 180, home: 90 };
interface Pincel {
  g: CanvasRenderingContext2D; W: number; H: number; ahora: number; pts: Muestra[];
  color: (v: string) => string; arte: (a: Art) => string; puntero: { x: number; y: number } | null;
}
/** El momento que se está señalando con el mouse o el dedo: los números pasan a mostrar ese instante. */
type Senal = { m: Muestra; hace: number } | null;

function Lienzo({ muestras, pintar, alSenalar, className }: {
  muestras: React.RefObject<Muestra[]>; pintar: (p: Pincel) => Muestra | null | void; alSenalar?: (s: Senal) => void; className?: string;
}) {
  const lienzo = React.useRef<HTMLCanvasElement>(null);
  const puntero = React.useRef<Pincel["puntero"]>(null);
  const ultimo = React.useRef(pintar);
  ultimo.current = pintar;
  const avisado = React.useRef<number | null>(null);

  React.useEffect(() => {
    let id = 0, previo = 0;
    const paso = (t: number) => {
      id = requestAnimationFrame(paso);
      const c = lienzo.current;
      if (!c || t - previo < 30) return;
      previo = t;
      const W = c.clientWidth, H = c.clientHeight;
      if (!W || !H) return;
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      if (c.width !== Math.round(W * dpr)) c.width = Math.round(W * dpr);
      if (c.height !== Math.round(H * dpr)) c.height = Math.round(H * dpr);
      const g = c.getContext("2d")!;
      g.setTransform(dpr, 0, 0, dpr, 0, 0);
      g.clearRect(0, 0, W, H);
      g.lineJoin = g.lineCap = "round";
      const estilo = getComputedStyle(c), color = (v: string) => estilo.getPropertyValue(v).trim();
      const ahora = performance.now();
      const pts = muestras.current.filter((p) => p.t >= ahora - VENTANA_MS - 500 && p.t <= ahora);
      if (pts.length) pts.push({ ...pts[pts.length - 1], t: ahora });   // hasta el borde, sin esperar la próxima muestra
      const m = ultimo.current({ g, W, H, ahora, pts, color, arte: (a) => color(`--c-${a.toLowerCase()}`), puntero: puntero.current }) ?? null;
      const hace = m && Math.round((ahora - m.t) / 100) / 10;
      if (hace !== avisado.current) { avisado.current = hace; alSenalar?.(m && { m, hace: hace! }); }
    };
    id = requestAnimationFrame(paso);
    return () => cancelAnimationFrame(id);
  }, [muestras, alSenalar]);

  return (
    <div className={cn("relative", className)}>
      <canvas ref={lienzo} role="img" aria-label="Ángulo de cada articulación en los últimos 30 segundos" className="absolute inset-0 size-full cursor-crosshair"
        onPointerMove={(e) => { puntero.current = { x: e.nativeEvent.offsetX, y: e.nativeEvent.offsetY }; }}
        onPointerLeave={() => { puntero.current = null; }} />
    </div>
  );
}

const cercana = (pts: Muestra[], t: number) => pts.reduce((a, b) => (Math.abs(b.t - t) < Math.abs(a.t - t) ? b : a));
function trazar(g: CanvasRenderingContext2D, pts: Muestra[], xy: (m: Muestra) => [number, number], sirve: (m: Muestra) => boolean = () => true) {
  g.beginPath();
  let sigue = false;
  for (const m of pts) {
    if (!sirve(m)) { sigue = false; continue; }
    const [x, y] = xy(m);
    if (sigue) g.lineTo(x, y); else g.moveTo(x, y);
    sigue = true;
  }
}
const yendo = (a: Art) => (m: Muestra) => Math.abs(m.obj[a] - m.pos[a]) > 0.5;

function Titulo({ s = null }: { s?: Senal }) {
  return (
    <div className="flex items-baseline justify-between gap-3">
      <h2 className="text-[15px] font-semibold">Telemetría</h2>
      <span className={cn("text-[12px]", s ? "font-semibold" : "text-muted-foreground")}>{s ? `hace ${s.hace.toFixed(1)} s` : "últimos 30 s"}</span>
    </div>
  );
}
/** Los ángulos que se leen: los de ahora, o los del momento señalado. */
function useLectura() {
  const pos = useBanco((e) => e.estado?.posiciones);
  const [s, senalar] = React.useState<Senal>(null);
  return { s, senalar, valor: (a: Art) => { const v = (s?.m.pos ?? pos)?.[a]; return v === undefined ? "—" : `${v}°`; } };
}

/* ------------------------------------------------------------------ las tiras */
function Tiras({ muestras }: { muestras: React.RefObject<Muestra[]> }) {
  const lim = useBanco((e) => e.resumen?.articulaciones), { s, senalar, valor } = useLectura();
  const EJE = 20;
  // Con poco alto (otros paneles en la columna, o una ventana baja) el nombre y el número no caben uno sobre otro:
  // pasan a una sola línea («compacto»). Con menos todavía queda solo el punto de color («minimo»): los números
  // se leen igual en los diales, y la gráfica se queda con el ancho.
  const filas = React.useRef<HTMLDivElement>(null);
  const [alto, setAlto] = React.useState(99);
  const compacto = alto < 46, minimo = alto < 24;
  const IZQ = minimo ? 22 : 92;
  React.useEffect(() => {
    const el = filas.current;
    if (!el) return;
    const medir = () => setAlto((el.clientHeight - EJE) / 4);
    const obs = new ResizeObserver(medir);
    obs.observe(el);
    medir();
    return () => obs.disconnect();
  }, []);
  return (
    <div className="flex h-[380px] flex-col px-5 pt-4 pb-3 lg:h-auto lg:min-h-0 lg:flex-1">
      <Titulo s={s} />
      <div ref={filas} className="relative mt-2 grid min-h-0 flex-1 grid-rows-4 pb-5">
        {ARTS.map((a) => (
          <div key={a} className={cn("flex min-h-0 overflow-hidden border-t leading-tight", compacto ? "flex-row items-center gap-2" : "flex-col justify-center")}>
            <span className="flex items-center gap-1.5 text-[12px] text-muted-foreground">
              <i className="size-2 shrink-0" style={{ background: COLOR_VAR[a] }} /><span className={cn(compacto && "sr-only")}>{NOMBRES[a]}</span>
            </span>
            <b className={cn("font-semibold", compacto ? "text-[16px] leading-none" : "text-[22px]", minimo && "sr-only")}>{valor(a)}</b>
          </div>
        ))}
        <Lienzo muestras={muestras} alSenalar={senalar} className="!absolute inset-0" pintar={({ g, W, H, ahora, pts, color, arte, puntero }) => {
          const alto = (H - EJE) / 4, der = W - 5, x = (t: number) => der - ((ahora - t) / VENTANA_MS) * (der - IZQ);
          const p = puntero && puntero.x > IZQ && pts.length ? cercana(pts, ahora - ((der - puntero.x) / (der - IZQ)) * VENTANA_MS) : null;
          g.font = `11px ${color("--fuente")}`;
          g.save(); g.beginPath(); g.rect(IZQ - 2, 0, W - IZQ + 2, H); g.clip();
          ARTS.forEach((a, i) => {
            const l = lim?.[a] ?? VACIO, arr = i * alto + 11, aba = (i + 1) * alto - 10;
            const y = (v: number) => aba - ((v - l.min) / Math.max(1, l.max - l.min)) * (aba - arr);
            g.strokeStyle = color("--border"); g.globalAlpha = 0.55; g.lineWidth = 1;
            for (const v of [arr, aba]) { g.beginPath(); g.moveTo(IZQ, Math.round(v) + 0.5); g.lineTo(der, Math.round(v) + 0.5); g.stroke(); }
            g.globalAlpha = 1;
            if (!pts.length) return;
            trazar(g, pts, (m) => [x(m.t), y(m.pos[a])]);
            g.lineTo(x(pts[pts.length - 1].t), aba); g.lineTo(x(pts[0].t), aba); g.closePath();
            g.fillStyle = arte(a); g.globalAlpha = 0.14; g.fill(); g.globalAlpha = 1;
            g.strokeStyle = arte(a); g.lineWidth = 1.5; g.setLineDash([3, 4]);
            trazar(g, pts, (m) => [x(m.t), y(m.obj[a])], yendo(a)); g.stroke();
            g.setLineDash([]); g.lineWidth = 2;
            trazar(g, pts, (m) => [x(m.t), y(m.pos[a])]); g.stroke();
            const f = p ?? pts[pts.length - 1];
            g.beginPath(); g.arc(x(f.t), y(f.pos[a]), 4, 0, 7); g.fillStyle = arte(a); g.fill(); g.lineWidth = 2; g.strokeStyle = color("--panel"); g.stroke();
          });
          g.restore();
          g.fillStyle = color("--muted-foreground"); g.textBaseline = "bottom";
          for (const s of [30, 20, 10, 0]) { g.textAlign = s === 30 ? "left" : s ? "center" : "right"; g.fillText(s ? `−${s} s` : "ahora", s === 30 ? IZQ : x(ahora - s * 1000), H); }
          if (!p) return null;
          g.strokeStyle = color("--foreground"); g.lineWidth = 1; g.beginPath(); g.moveTo(Math.round(x(p.t)) + 0.5, 0); g.lineTo(Math.round(x(p.t)) + 0.5, H - EJE); g.stroke();
          return p;
        }} />
      </div>
    </div>
  );
}
