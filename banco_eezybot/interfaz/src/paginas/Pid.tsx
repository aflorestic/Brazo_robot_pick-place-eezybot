import { Download, FlaskConical, Ruler, Save, ScanLine, Trash2, X } from "lucide-react";
import * as React from "react";

import { ARTS_SENSOR, COLOR_VAR, MODOS_PID, NOMBRES, useBanco, type ArtSensor, type MetricasPid, type ModoPid, type PuntoBarrido, type RectaBarrido } from "@/banco";
import { Ayuda, BotonAccion, Interruptor, Segmento, Tarjeta } from "@/componentes/comunes";
import { cn } from "@/lib/utils";
import { LIMITES_GANANCIA, descargarCsv, usePid, type Ganancias, type PaginaPid } from "./logica/pid";

/** La página PID: lo que hace está en logica/pid.ts; aquí solo se dibuja. */
export function Pid() {
  const p = usePid();
  if (!p.resumen) return null;
  if (!p.resumen.con_pid) {
    return (
      <Tarjeta titulo="PID externo">
        <p className="px-6 pb-6 text-[15px] text-muted-foreground">
          Esta placa no tiene el PID externo. Hace falta el ADS1115 con los potenciómetros y el firmware 0.3: súbelo otra vez
          (<span className="font-mono">eezybot firmware subir --placa nodemcu</span>).
        </p>
      </Tarjeta>
    );
  }
  return <VistaPid p={p} />;
}

const NOMBRE_MODO: Record<ModoPid, string> = { SIN_PID_EXTERNO: "Sin PID", CON_PID_EXTERNO: "Con PID" };
const f1 = (v: number | null | undefined, u = "°") => (v == null || !Number.isFinite(v) ? "—" : `${v.toFixed(1).replace(".", ",")}${u}`);

function VistaPid({ p }: { p: PaginaPid }) {
  return (
    <div className="grid gap-(--hueco)">
      <div className="flex flex-wrap items-center justify-between gap-3 px-2 pt-1">
        <p className="text-[15px] text-muted-foreground">
          El potenciómetro de cada servo mide <span className="text-foreground">dónde quedó de verdad</span>; el PID corrige la orden.
        </p>
        <Segmento<ArtSensor> etiqueta="Articulación" valor={p.art} onCambio={p.setArt} disabled={p.ocupado} className="w-full sm:w-auto"
          opciones={ARTS_SENSOR.map((a) => ({
            valor: a,
            nombre: <span className="flex items-center gap-2"><span className="size-2 rounded-full" style={{ background: COLOR_VAR[a] }} />{NOMBRES[a]}</span>,
          }))} />
      </div>
      <div className="grid gap-(--hueco) lg:grid-cols-[minmax(0,360px)_minmax(0,1fr)]">
        <div className="grid content-start gap-(--hueco)">
          <Ahora p={p} />
          <Sensor p={p} />
          <Barrido p={p} />
          <FormGanancias p={p} />
        </div>
        <div className="grid content-start gap-(--hueco)">
          <EnVivo art={p.art} tolerancia={p.ajuste?.tolerancia ?? 2} />
          <Ensayo p={p} />
        </div>
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ ahora */
function Ahora({ p }: { p: PaginaPid }) {
  const e = p.estadoPid;
  const ref = e?.referencia[p.art], med = e?.medido[p.art], ord = e?.orden[p.art];
  const error = ref != null && med != null ? ref - med : null;
  const fuera = error != null && Math.abs(error) > (p.ajuste?.tolerancia ?? 2);
  const puede = !!p.ajuste?.cal && !p.ocupado && !p.detenido;
  return (
    <Tarjeta titulo={<span className="flex items-center gap-2.5"><span className="size-2.5 rounded-full" style={{ background: COLOR_VAR[p.art] }} />{NOMBRES[p.art]}</span>}
      accion={
        <Ayuda texto={!p.ajuste?.cal ? "Primero calibra el sensor" : p.detenido ? "El brazo está detenido: Reactivar" : "Corrige la orden al servo con lo que mide el potenciómetro"}>
          <span><Interruptor etiqueta="PID externo" marcado={p.encendido} disabled={!puede} onCambio={(v) => void p.encender(v)} /></span>
        </Ayuda>
      }>
      <dl className="grid grid-cols-2 gap-x-4 gap-y-3 px-6 pt-3 pb-6">
        <Dato nombre="Referencia" valor={f1(ref)} />
        <Dato nombre="Medido" valor={f1(med)} ayuda={!p.ajuste?.cal ? "Sin calibrar" : undefined} />
        <Dato nombre="Error" valor={f1(error)} clase={fuera ? "text-falla" : error != null ? "text-ok" : undefined}
          ayuda={`Referencia − medido. Tolerancia ±${p.ajuste?.tolerancia ?? "—"}°`} />
        <Dato nombre="Orden al servo" valor={f1(ord)} ayuda="Lo que recibe el servo: la referencia más la corrección del PID" />
        <Dato nombre="Sensor" valor={p.mv == null ? "—" : `${p.mv} mV`} />
        <Dato nombre="Corrección" valor={ord != null && ref != null ? f1(ord - ref) : "—"} />
      </dl>
    </Tarjeta>
  );
}

function Dato({ nombre, valor, clase, ayuda }: { nombre: string; valor: string; clase?: string; ayuda?: string }) {
  const dt = <dt className="text-[13px] text-muted-foreground">{nombre}</dt>;
  return (
    <div className="grid gap-0.5">
      {ayuda ? <Ayuda texto={ayuda}><span className="w-fit">{dt}</span></Ayuda> : dt}
      <dd className={cn("font-mono text-[22px] leading-tight font-medium tabular-nums", clase)}>{valor}</dd>
    </div>
  );
}

/* ------------------------------------------------------------------ sensor */
const ESCALA: Record<ArtSensor, string> = {
  BASE: "90 mirando al frente",
  BRAZO: "90 vertical",
  ANTEBRAZO: "175 horizontal (estimado)",
};

function Sensor({ p }: { p: PaginaPid }) {
  const cal = p.ajuste?.cal;
  const puede = !p.ocupado && p.mv != null;
  return (
    <Tarjeta titulo="Calibrar el sensor" accion={
      cal ? <span className="font-mono text-[13px] text-muted-foreground">{((cal[2] - cal[0]) / (cal[3] - cal[1])).toFixed(1).replace(".", ",")} mV/°</span> : null
    }>
      <div className="grid gap-3 px-6 pt-2 pb-6">
        <p className="text-[13px] text-muted-foreground">
          Lleva {NOMBRES[p.art].toLowerCase()} a una pose, mide el ángulo con transportador y guárdalo; luego otra pose lejos de la primera.
        </p>
        <div className="flex items-end gap-2">
          <div className="grid flex-1 gap-1.5">
            <Ayuda texto={`En la escala de los diales: ${ESCALA[p.art]}`}>
              <label htmlFor="pid-angulo" className="w-fit pl-1 text-[13px] text-muted-foreground">Ángulo real</label>
            </Ayuda>
            <input id="pid-angulo" type="number" min={0} max={180} value={p.angulo} onChange={(e) => p.setAngulo(e.target.value)}
              className="hoja campo h-11 w-full min-w-0 rounded-campo px-3 font-mono text-[16px] outline-none" />
          </div>
          {([1, 2] as const).map((n) => {
            const hecho = p.puntos[String(n)] ?? (cal ? [cal[(n - 1) * 2], cal[(n - 1) * 2 + 1]] as [number, number] : null);
            return (
              <Ayuda key={n} texto={hecho ? `${hecho[0]} mV en ${hecho[1]}°` : `Guardar ${p.mv ?? "—"} mV con este ángulo`}>
                <span className="grid">
                  <BotonAccion disabled={!puede || p.angulo === ""} accion={() => p.punto(n)}
                    className={cn("h-11 px-3", p.puntos[String(n)] && "text-ok")}>Punto {n}</BotonAccion>
                </span>
              </Ayuda>
            );
          })}
        </div>
        {Object.keys(p.puntos).length > 0 && (
          <div className="flex items-center justify-between text-[13px] text-muted-foreground">
            <span>Falta el otro punto</span>
            <BotonAccion className="h-8 px-3 text-[13px]" accion={p.borrarPuntos}><Trash2 className="size-3.5" /> Borrar</BotonAccion>
          </div>
        )}
      </div>
    </Tarjeta>
  );
}

/* ------------------------------------------------------------------ barrido automático */
function Barrido({ p }: { p: PaginaPid }) {
  const b = p.barrido?.articulacion === p.art ? p.barrido : null;
  const fin = p.ultimoBarrido;
  const puntos = b?.puntos ?? fin?.puntos ?? [];
  const recta = b ? null : fin?.recta ?? null;
  const puede = !p.ocupado && !p.detenido && p.mv != null;
  return (
    <Tarjeta titulo="Calibración automática" accion={
      <Ayuda texto="El ángulo es el que se le ordena al servo: si el servo se queda corto unos grados, la calibración no lo nota. Para el ángulo exacto, usa los dos puntos con transportador.">
        <span className="text-[13px] text-muted-foreground">¿Cómo mide?</span>
      </Ayuda>
    }>
      <div className="grid gap-3 px-6 pt-2 pb-6">
        <p className="text-[13px] text-muted-foreground">
          Recorre {NOMBRES[p.art].toLowerCase()} de punta a punta, anota el voltaje en cada ángulo y calcula la calibración sola.
        </p>
        <div className="flex flex-wrap items-center gap-2">
          <Segmento<"5" | "10" | "15"> etiqueta="Paso del barrido" valor={p.paso} onCambio={p.setPaso} disabled={p.ocupado} opciones={[
            { valor: "5", nombre: "5°" }, { valor: "10", nombre: "10°" }, { valor: "15", nombre: "15°" },
          ]} />
          {b ? (
            <BotonAccion className="h-11" accion={p.cancelarBarrido}><X className="size-4" /> Cancelar</BotonAccion>
          ) : (
            <Ayuda texto={p.detenido ? "El brazo está detenido: Reactivar" : p.mv == null ? "El sensor no da lectura" : "Guarda la calibración y el CSV en reportes/pid/"}>
              <span className="grid">
                <BotonAccion variante="primario" className="h-11" disabled={!puede} accion={p.barrer}><ScanLine className="size-4" /> Barrer</BotonAccion>
              </span>
            </Ayuda>
          )}
          {b && <span className="font-mono text-[13px] text-muted-foreground tabular-nums">{b.puntos.length} de {b.total}</span>}
        </div>
        {puntos.length > 0 && <GraficaBarrido puntos={puntos} recta={recta} color={COLOR_VAR[p.art]} />}
        {recta && (
          <p className="font-mono text-[13px] text-muted-foreground tabular-nums">
            {recta.mv_por_grado.toFixed(2).replace(".", ",")} mV/° · R² {recta.r2.toFixed(4).replace(".", ",")} · peor punto {recta.residuo_max_grados.toFixed(1).replace(".", ",")}°
          </p>
        )}
        {fin?.error && !b && <p role="alert" className="text-[13px] text-falla">{fin.error}</p>}
        {p.ajuste?.cal && !b && <Transportador p={p} />}
        {fin?.simulado && !b && puntos.length > 0 && (
          <p className="text-[13px] text-muted-foreground">Simulador: el sensor es inventado.</p>
        )}
      </div>
    </Tarjeta>
  );
}

/** Después del barrido: un ángulo medido con transportador corre la recta y devuelve el error fijo del servo. */
function Transportador({ p }: { p: PaginaPid }) {
  const c = p.correccion;
  const f = (v: number) => v.toFixed(1).replace(".", ",");
  return (
    <div className="grid gap-2 border-t border-(--linea) pt-3">
      <p className="text-[13px] text-muted-foreground">
        Deja {NOMBRES[p.art].toLowerCase()} quieta con los diales, mide el ángulo con transportador y escríbelo.
      </p>
      <div className="flex items-end gap-2">
        <div className="grid flex-1 gap-1.5">
          <Ayuda texto={`En la escala de los diales: ${ESCALA[p.art]}`}>
            <label htmlFor="pid-transportador" className="w-fit pl-1 text-[13px] text-muted-foreground">Ángulo medido</label>
          </Ayuda>
          <input id="pid-transportador" type="number" min={0} max={180} step={0.5} value={p.anguloReal} onChange={(e) => p.setAnguloReal(e.target.value)}
            className="hoja campo h-11 w-full min-w-0 rounded-campo px-3 font-mono text-[16px] outline-none" />
        </div>
        <Ayuda texto={p.detenido ? "El brazo está detenido: Reactivar" : "Corre la calibración para que el sensor marque este ángulo aquí"}>
          <span className="grid">
            <BotonAccion className="h-11 px-3" disabled={p.ocupado || p.detenido || p.mv == null || p.anguloReal === ""} accion={p.corregir}>
              <Ruler className="size-4" /> Corregir
            </BotonAccion>
          </span>
        </Ayuda>
      </div>
      <p className={cn("text-[13px]", c ? "text-ok" : "text-muted-foreground")}>
        {c ? `Corregida: el sensor creía ${f(c.antes)}° y era ${f(c.grados)}° (${c.diferencia > 0 ? "+" : ""}${f(c.diferencia)}°)`
          : "Sin medir: el error fijo del servo no se ve"}
      </p>
    </div>
  );
}

/** Voltaje medido en cada ángulo (puntos) y la recta ajustada. */
function GraficaBarrido({ puntos, recta, color }: { puntos: PuntoBarrido[]; recta: RectaBarrido | null; color: string }) {
  const validos = puntos.filter((q) => q.mv != null) as { grados: number; mv: number }[];
  if (!validos.length) return null;
  const gs = validos.map((q) => q.grados), vs = validos.map((q) => q.mv);
  const gMin = Math.min(...gs), gMax = Math.max(...gs, gMin + 1);
  let vMin = Math.min(...vs), vMax = Math.max(...vs);
  const margen = Math.max(20, (vMax - vMin) * 0.12);
  vMin -= margen; vMax += margen;
  const W = 1000, H = 300;
  const x = (g: number) => ((g - gMin) / (gMax - gMin)) * W, y = (v: number) => H - ((v - vMin) / (vMax - vMin)) * H;
  const linea = (g: number) => recta!.mv_en_0 + recta!.mv_por_grado * g;
  return (
    <figure aria-label="Voltaje del sensor en cada ángulo" className="grid gap-1.5">
      <div className="relative" style={{ height: 150 }}>
        <svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" className="absolute inset-0 size-full overflow-visible rounded-campo bg-(--tiras)">
          {[0.25, 0.5, 0.75].map((f) => <line key={f} x1={0} x2={W} y1={H * f} y2={H * f} stroke="var(--linea)" vectorEffect="non-scaling-stroke" />)}
          {recta && <line x1={x(gMin)} x2={x(gMax)} y1={y(linea(gMin))} y2={y(linea(gMax))} stroke="var(--muted-foreground)" strokeWidth={1.5}
            strokeDasharray="6 5" vectorEffect="non-scaling-stroke" />}
          {validos.length > 1 && <polyline fill="none" stroke={color} strokeWidth={1.5} opacity={0.5} vectorEffect="non-scaling-stroke"
            points={validos.map((q) => `${x(q.grados).toFixed(1)},${y(q.mv).toFixed(1)}`).join(" ")} />}
        </svg>
        {/* Los puntos van en HTML para que no se estiren con el SVG. */}
        {validos.map((q) => (
          <span key={q.grados} title={`${q.grados}°: ${q.mv.toFixed(0)} mV`} className="absolute size-2 -translate-x-1/2 -translate-y-1/2 rounded-full"
            style={{ left: `${(x(q.grados) / W) * 100}%`, top: `${(y(q.mv) / H) * 100}%`, background: color }} />
        ))}
        <span className="absolute top-1 left-2 font-mono text-[11px] text-muted-foreground">{vMax.toFixed(0)} mV</span>
        <span className="absolute bottom-1 left-2 font-mono text-[11px] text-muted-foreground">{vMin.toFixed(0)}</span>
        <span className="absolute right-2 bottom-1 font-mono text-[11px] text-muted-foreground">{gMin}° a {gMax}°</span>
      </div>
      {recta && (
        <figcaption className="flex flex-wrap gap-x-4 gap-y-1 text-[12px] text-muted-foreground">
          <span className="flex items-center gap-1.5"><span className="size-2 rounded-full" style={{ background: color }} />Medido</span>
          <span className="flex items-center gap-1.5">
            <svg width="18" height="6" aria-hidden="true"><line x1="0" x2="18" y1="3" y2="3" stroke="var(--muted-foreground)" strokeWidth="2" strokeDasharray="4 3" /></svg>
            Recta ajustada
          </span>
        </figcaption>
      )}
    </figure>
  );
}

/* ------------------------------------------------------------------ ganancias */
const NOMBRE_GANANCIA: Record<keyof Ganancias, string> = { kp: "Kp", ki: "Ki", kd: "Kd", tolerancia: "Tolerancia °" };

function FormGanancias({ p }: { p: PaginaPid }) {
  if (!p.ganancias) return null;
  return (
    <Tarjeta titulo="Ganancias">
      <div className="grid gap-3 px-6 pt-2 pb-6">
        <div className="grid grid-cols-4 gap-2">
          {(Object.keys(NOMBRE_GANANCIA) as (keyof Ganancias)[]).map((c) => (
            <div key={c} className="grid gap-1.5">
              <label htmlFor={`pid-${c}`} className="pl-1 text-[13px] whitespace-nowrap text-muted-foreground">{NOMBRE_GANANCIA[c]}</label>
              <input id={`pid-${c}`} type="number" inputMode="decimal" step={LIMITES_GANANCIA[c].paso} min={LIMITES_GANANCIA[c].min} max={LIMITES_GANANCIA[c].max}
                value={p.ganancias![c]} onChange={(e) => p.setGanancias({ ...p.ganancias!, [c]: e.target.value })}
                className="hoja campo h-11 w-full min-w-0 rounded-campo px-2 font-mono text-[15px] outline-none" />
            </div>
          ))}
        </div>
        <div className="flex flex-wrap items-center gap-3">
          <BotonAccion variante="primario" disabled={!!p.errorGanancias || !p.gananciasEditadas || p.ocupado} accion={p.guardarGanancias}>
            <Save className="size-4" /> Guardar
          </BotonAccion>
          <p role="alert" className={cn("text-[13px]", p.errorGanancias ? "text-falla" : "text-muted-foreground")}>
            {p.errorGanancias ?? "De partida, sin ajustar en el robot"}
          </p>
        </div>
      </div>
    </Tarjeta>
  );
}

/* ------------------------------------------------------------------ gráfica */
interface Serie { puntos: [number, number][]; color: string; ancho?: number; guion?: boolean; nombre: string }

/** Líneas sobre un fondo cuadriculado. x en segundos. */
function Grafica({ series, xMax, banda, alto = 170, etiqueta }: {
  series: Serie[]; xMax: number; banda?: [number, number]; alto?: number; etiqueta: string;
}) {
  const ys = series.flatMap((s) => s.puntos.map((q) => q[1])).concat(banda ?? []);
  let yMin = ys.length ? Math.min(...ys) : 0, yMax = ys.length ? Math.max(...ys) : 1;
  const margen = Math.max(1, (yMax - yMin) * 0.12);
  yMin -= margen; yMax += margen;
  const W = 1000, H = 300;
  const x = (v: number) => (v / xMax) * W, y = (v: number) => H - ((v - yMin) / (yMax - yMin)) * H;
  return (
    <figure aria-label={etiqueta} className="grid gap-1.5">
      <div className="relative" style={{ height: alto }}>
        <svg viewBox={`0 0 ${W} ${H}`} preserveAspectRatio="none" className="absolute inset-0 size-full overflow-visible rounded-campo bg-(--tiras)">
          {[0.25, 0.5, 0.75].map((f) => <line key={f} x1={0} x2={W} y1={H * f} y2={H * f} stroke="var(--linea)" vectorEffect="non-scaling-stroke" />)}
          {banda && <rect x={0} width={W} y={y(banda[1])} height={Math.max(0, y(banda[0]) - y(banda[1]))} fill="var(--cuadro-fuerte)" />}
          {series.map((s) => s.puntos.length > 1 && (
            <polyline key={s.nombre} fill="none" stroke={s.color} strokeWidth={s.ancho ?? 2} strokeDasharray={s.guion ? "6 5" : undefined}
              vectorEffect="non-scaling-stroke" points={s.puntos.map((q) => `${x(q[0]).toFixed(1)},${y(q[1]).toFixed(1)}`).join(" ")} />
          ))}
        </svg>
        <span className="absolute top-1 left-2 font-mono text-[11px] text-muted-foreground">{yMax.toFixed(0)}</span>
        <span className="absolute bottom-1 left-2 font-mono text-[11px] text-muted-foreground">{yMin.toFixed(0)}</span>
        <span className="absolute right-2 bottom-1 font-mono text-[11px] text-muted-foreground">{xMax.toFixed(1)} s</span>
      </div>
      <figcaption className="flex flex-wrap gap-x-4 gap-y-1 text-[12px] text-muted-foreground">
        {series.map((s) => (
          <span key={s.nombre} className="flex items-center gap-1.5">
            <svg width="18" height="6" aria-hidden="true"><line x1="0" x2="18" y1="3" y2="3" stroke={s.color} strokeWidth="2" strokeDasharray={s.guion ? "4 3" : undefined} /></svg>
            {s.nombre}
          </span>
        ))}
      </figcaption>
    </figure>
  );
}

/* ------------------------------------------------------------------ en vivo */
const VENTANA_S = 15;

function EnVivo({ art, tolerancia }: { art: ArtSensor; tolerancia: number }) {
  const historial = useBanco((e) => e.historialPid);
  const [, repintar] = React.useReducer((n: number) => n + 1, 0);
  React.useEffect(() => { const id = window.setInterval(repintar, 250); return () => window.clearInterval(id); }, []);
  const ahora = performance.now();
  const desde = ahora - VENTANA_S * 1000;
  // En escalones: el servidor solo avisa cuando algo cambia, así que cada valor vale hasta el siguiente (y hasta ahora).
  const pts = historial.filter((h) => h.t >= desde - 2000);
  const tramo = (v: (h: (typeof pts)[number]) => number | null): [number, number][] => {
    const salida: [number, number][] = [];
    for (const h of pts) {
      const val = v(h);
      if (val == null) continue;
      const t = Math.max(0, (h.t - desde) / 1000);
      if (salida.length) salida.push([t, salida[salida.length - 1][1]]);
      salida.push([t, val]);
    }
    if (salida.length) salida.push([VENTANA_S, salida[salida.length - 1][1]]);
    return salida;
  };
  const ref = tramo((h) => h.e.referencia[art]);
  const med = tramo((h) => h.e.medido[art]);
  const ord = tramo((h) => h.e.orden[art]);
  const err = tramo((h) => (h.e.medido[art] == null ? null : h.e.referencia[art] - h.e.medido[art]!));
  return (
    <Tarjeta titulo="En vivo" accion={<span className="text-[13px] text-muted-foreground">últimos {VENTANA_S} s</span>}>
      <div className="grid gap-4 px-6 pt-2 pb-6">
        <Grafica etiqueta="Ángulo de referencia, medido y orden al servo" xMax={VENTANA_S} series={[
          { nombre: "Referencia", puntos: ref, color: "var(--foreground)", guion: true, ancho: 1.5 },
          { nombre: "Orden al servo", puntos: ord, color: "var(--muted-foreground)", ancho: 1.2 },
          { nombre: "Medido", puntos: med, color: COLOR_VAR[art], ancho: 2.5 },
        ]} />
        <Grafica etiqueta="Error angular" alto={90} xMax={VENTANA_S} banda={[-tolerancia, tolerancia]} series={[
          { nombre: `Error (banda ±${tolerancia}°)`, puntos: err, color: COLOR_VAR[art] },
        ]} />
      </div>
    </Tarjeta>
  );
}

/* ------------------------------------------------------------------ ensayo */
type Vista = "angulo" | "error" | "orden";
const COLOR_MODO: Record<ModoPid, (a: ArtSensor) => string> = {
  SIN_PID_EXTERNO: () => "var(--muted-foreground)",
  CON_PID_EXTERNO: (a) => COLOR_VAR[a],
};

function Ensayo({ p }: { p: PaginaPid }) {
  const muestras = useBanco((e) => e.muestrasEnsayo);
  const fin = useBanco((e) => e.finEnsayo);
  const [vista, setVista] = React.useState<Vista>("angulo");
  const art = p.ensayo?.articulacion ?? fin?.articulacion ?? p.art;
  const hayMuestras = MODOS_PID.some((m) => muestras[m].length);
  const xMax = Math.max(3, ...MODOS_PID.flatMap((m) => muestras[m].map((q) => q.t)));
  const series: Serie[] = [];
  for (const m of MODOS_PID) {
    const q = muestras[m];
    if (vista === "angulo") series.push({ nombre: NOMBRE_MODO[m], puntos: q.filter((s) => s.med != null).map((s) => [s.t, s.med!]), color: COLOR_MODO[m](art), ancho: 2.2 });
    if (vista === "error") series.push({ nombre: NOMBRE_MODO[m], puntos: q.filter((s) => s.med != null).map((s) => [s.t, s.ref - s.med!]), color: COLOR_MODO[m](art), ancho: 2.2 });
    if (vista === "orden") series.push({ nombre: NOMBRE_MODO[m], puntos: q.map((s) => [s.t, s.orden]), color: COLOR_MODO[m](art), ancho: 2.2 });
  }
  const primera = muestras.CON_PID_EXTERNO[0] ?? muestras.SIN_PID_EXTERNO[0];
  if (vista !== "error" && primera) series.unshift({ nombre: "Referencia", puntos: [[0, primera.ref], [xMax, primera.ref]], color: "var(--foreground)", guion: true, ancho: 1.5 });
  const tol = fin?.ganancias.tolerancia ?? p.ajuste?.tolerancia ?? 2;
  const puede = !!p.ajuste?.cal && !p.ocupado && !p.detenido && !p.errorEscalon;

  return (
    <Tarjeta titulo="Ensayo: sin PID y con PID" accion={
      fin?.csv ? (
        <BotonAccion className="h-9 px-3 text-[13px]" accion={async () => descargarCsv(fin.csv!, (fin.archivo ?? "ensayo.csv").split("/").pop()!)}>
          <Download className="size-3.5" /> CSV
        </BotonAccion>
      ) : null
    }>
      <div className="grid gap-4 px-6 pt-2 pb-6">
        <div className="flex flex-wrap items-end gap-2">
          {(["desde", "hasta"] as const).map((c) => (
            <div key={c} className="grid w-24 gap-1.5">
              <label htmlFor={`pid-${c}`} className="pl-1 text-[13px] text-muted-foreground">{c === "desde" ? "Desde °" : "Hasta °"}</label>
              <input id={`pid-${c}`} type="number" value={p.escalon[c]} onChange={(e) => p.setEscalon({ ...p.escalon, [c]: e.target.value })}
                className="hoja campo h-11 w-full min-w-0 rounded-campo px-3 font-mono text-[16px] outline-none" />
            </div>
          ))}
          <Ayuda texto={!p.ajuste?.cal ? "Primero calibra el sensor" : "El mismo escalón dos veces, sin PID y con PID, 3 s cada uno. Guarda el CSV en reportes/pid/"}>
            <span className="grid">
              <BotonAccion variante="primario" className="h-11" disabled={!puede} accion={p.ensayar}>
                <FlaskConical className="size-4" /> {p.ensayo ? (p.ensayo.modo ? `${NOMBRE_MODO[p.ensayo.modo]}…` : "Preparando…") : "Ensayar"}
              </BotonAccion>
            </span>
          </Ayuda>
          <p role="alert" className={cn("pb-3 text-[13px] text-falla", !p.errorEscalon && "invisible")}>{p.errorEscalon ?? "·"}</p>
        </div>
        {hayMuestras && (
          <>
            <Segmento<Vista> etiqueta="Qué graficar" valor={vista} onCambio={setVista} className="max-w-md" opciones={[
              { valor: "angulo", nombre: "Ángulo medido" }, { valor: "error", nombre: "Error" }, { valor: "orden", nombre: "Orden al servo" },
            ]} />
            <Grafica etiqueta="Respuesta al escalón" xMax={xMax} series={series} banda={vista === "error" ? [-tol, tol] : undefined} />
          </>
        )}
        {fin?.metricas && <TablaMetricas m={fin.metricas} tolerancia={tol} />}
        {fin?.simulado && hayMuestras && (
          <p className="text-[13px] text-muted-foreground">Simulador: el servo es inventado (se queda corto unos grados). No son mediciones del robot.</p>
        )}
      </div>
    </Tarjeta>
  );
}

const FILAS: { id: keyof MetricasPid; nombre: string; ayuda: string; u: string; menorEsMejor: boolean }[] = [
  { id: "mae", nombre: "MAE", ayuda: "Error absoluto medio en los 3 s", u: "°", menorEsMejor: true },
  { id: "rmse", nombre: "RMSE", ayuda: "Raíz del error cuadrático medio", u: "°", menorEsMejor: true },
  { id: "error_max", nombre: "Error máximo", ayuda: "Casi siempre es el salto mismo, al empezar", u: "°", menorEsMejor: true },
  { id: "error_final", nombre: "Error final", ayuda: "Promedio del último medio segundo (estado estacionario)", u: "°", menorEsMejor: true },
  { id: "tiempo_subida_s", nombre: "Tiempo de subida", ayuda: "Del 10 % al 90 % del salto", u: " s", menorEsMejor: true },
  { id: "tiempo_establecimiento_s", nombre: "Establecimiento", ayuda: "Desde cuándo el error queda dentro de la tolerancia (un pico suelto del sensor no cuenta). «Dentro» es Sí si quedó así al menos el último medio segundo", u: " s", menorEsMejor: true },
  { id: "sobreimpulso_pct", nombre: "Sobreimpulso", ayuda: "Lo que se pasa del destino, en % del salto", u: " %", menorEsMejor: true },
];

function TablaMetricas({ m, tolerancia }: { m: Record<ModoPid, MetricasPid>; tolerancia: number }) {
  const valor = (modo: ModoPid, id: keyof MetricasPid) => {
    const v = m[modo][id] as number | null;
    if (v == null) return { texto: id === "tiempo_establecimiento_s" ? "nunca" : "—", num: Infinity };
    const n = id === "error_final" ? Math.abs(v) : v;
    const dec = id.startsWith("tiempo") ? 2 : 1;
    return { texto: `${v.toFixed(dec).replace(".", ",")}${FILAS.find((f) => f.id === id)!.u}`, num: n };
  };
  return (
    <table className="w-full text-[14px]">
      <thead>
        <tr className="text-left text-[13px] text-muted-foreground">
          <th className="py-1.5 font-medium">Indicador</th>
          {MODOS_PID.map((modo) => <th key={modo} className="py-1.5 text-right font-medium">{NOMBRE_MODO[modo]}</th>)}
        </tr>
      </thead>
      <tbody className="font-mono tabular-nums">
        {FILAS.map((f) => {
          const a = valor("SIN_PID_EXTERNO", f.id), b = valor("CON_PID_EXTERNO", f.id);
          const mejor = a.num === b.num ? null : (b.num < a.num) === f.menorEsMejor ? "CON_PID_EXTERNO" : "SIN_PID_EXTERNO";
          return (
            <tr key={f.id} className="border-t border-(--linea)">
              <th className="py-1.5 text-left font-sans font-normal"><Ayuda texto={f.ayuda}><span>{f.nombre}</span></Ayuda></th>
              {MODOS_PID.map((modo) => (
                <td key={modo} className={cn("py-1.5 text-right", mejor === modo && "font-semibold")}>{(modo === "SIN_PID_EXTERNO" ? a : b).texto}</td>
              ))}
            </tr>
          );
        })}
        <tr className="border-t border-(--linea)">
          <th className="py-1.5 text-left font-sans font-normal">Dentro de ±{tolerancia}°</th>
          {MODOS_PID.map((modo) => (
            <td key={modo} className={cn("py-1.5 text-right font-sans", m[modo].dentro_tolerancia ? "text-ok" : "text-falla")}>
              {m[modo].dentro_tolerancia ? "Sí" : "No"}
            </td>
          ))}
        </tr>
      </tbody>
    </table>
  );
}
