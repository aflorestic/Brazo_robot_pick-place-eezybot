// Estado compartido de la interfaz: lo que manda el servidor Python por eventos en vivo
// (EventSource) más lo que pide el usuario. Los componentes lo leen con useBanco().
import { useSyncExternalStore } from "react";
import { toast } from "sonner";

export const ARTS = ["BASE", "BRAZO", "ANTEBRAZO", "GRIPPER"] as const;
export type Art = (typeof ARTS)[number];
export type Pose = Record<Art, number>;
export const NOMBRES: Record<Art, string> = { BASE: "Base", BRAZO: "Brazo", ANTEBRAZO: "Antebrazo", GRIPPER: "Gripper" };
export const COLOR_VAR: Record<Art, string> = {
  BASE: "var(--c-base)", BRAZO: "var(--c-brazo)", ANTEBRAZO: "var(--c-antebrazo)", GRIPPER: "var(--c-gripper)",
};

export interface Limite { min: number; max: number; home: number }
/** Las articulaciones con potenciómetro leído por el ADS1115 (la pinza no tiene). */
export const ARTS_SENSOR = ["BASE", "BRAZO", "ANTEBRAZO"] as const;
export type ArtSensor = (typeof ARTS_SENSOR)[number];
/** mV de cada potenciómetro; null si esa lectura falló. */
export type Sensores = Record<ArtSensor, number | null>;
export interface EstadoRobot { posiciones: Pose; moviendo: boolean; detenido: boolean }
export interface ResultadoPrueba {
  id: string; nombre: string; veredicto: "PASS" | "FAIL" | "ERROR" | "OMITIDA";
  duracion_s: number; detalle: string; mediciones: Record<string, unknown>; confirmado: boolean | null;
}
export interface Corrida { ids: string[]; actual: string | null; hechas: ResultadoPrueba[]; automatico: boolean; cancelando: boolean }
export interface Pregunta { tipo: "confirmar" | "numero" | "pausa"; texto: string }
export interface Metricas { latencia_ms: number | null; conectado_desde: number | null }
export interface Resumen {
  conectado: boolean;
  conexion: string | null;
  simulado: boolean;
  firmware: { firmware: string; version: string; articulaciones: string } | null;
  estado: EstadoRobot | null;
  sensores: Sensores | null;
  con_sensores: boolean;   // la placa tiene el ADS1115 y el firmware sabe leerlo
  con_pid?: boolean;       // además, el firmware 0.3 con el PID externo
  articulaciones: Record<Art, Limite>;
  codo: { min: number; max: number };   // rango permitido de ANTEBRAZO + BRAZO
  corrida: Corrida | null;
  pregunta: Pregunta | null;
  metricas?: Metricas;
}
export interface Linea { id: number; t: number; dir: ">" | "<"; texto: string }

/* PID externo (firmware 0.3): ver eezybot/pid.py */
export type ModoPid = "SIN_PID_EXTERNO" | "CON_PID_EXTERNO";
export const MODOS_PID: ModoPid[] = ["SIN_PID_EXTERNO", "CON_PID_EXTERNO"];
/** [mV1, ángulo1, mV2, ángulo2] del potenciómetro. */
export type CalPid = [number, number, number, number];
export interface AjusteArtPid { cal: CalPid | null; kp: number; ki: number; kd: number; tolerancia: number }
export interface EstadoPid {
  encendido: Record<ArtSensor, boolean>; referencia: Record<ArtSensor, number>;
  medido: Record<ArtSensor, number | null>; orden: Record<ArtSensor, number>;
}
export interface EnsayoPid { articulacion: ArtSensor; desde: number; hasta: number; modo: ModoPid | null; kp: number; ki: number; kd: number; tolerancia: number }
/** Un ángulo del barrido automático: lo ordenado al servo y el voltaje promedio (null si no hubo lectura). */
export interface PuntoBarrido { grados: number; mv: number | null; dispersion: number | null }
export interface BarridoPid { articulacion: ArtSensor; desde: number; hasta: number; paso: number; total: number; puntos: PuntoBarrido[] }
export interface RectaBarrido { mv_por_grado: number; mv_en_0: number; r2: number; residuo_max_grados: number; puntos: number }
export interface FinBarridoPid {
  articulacion: ArtSensor; puntos: PuntoBarrido[]; recta: RectaBarrido | null; cal: CalPid | null;
  error: string | null; archivo: string | null; simulado: boolean;
}
export interface ResumenPid {
  disponible: boolean;
  ajuste: Record<ArtSensor, AjusteArtPid>;
  puntos: Partial<Record<ArtSensor, Record<string, [number, number]>>>;   // puntos de calibración a medio hacer: mV y ángulo
  estado: EstadoPid | null;
  ensayo: EnsayoPid | null;
  barrido: BarridoPid | null;
  ultimo_barrido: FinBarridoPid | null;
  correcciones: Partial<Record<ArtSensor, CorreccionPid>>;
}
/** Lo que corrió la calibración una medida con transportador: el ángulo medido y el que creía el sensor. */
export interface CorreccionPid { grados: number; antes: number; diferencia: number }
export interface MuestraPid { t: number; ref: number; med: number | null; orden: number }
export interface MetricasPid {
  mae: number; rmse: number; error_max: number; error_final: number; tiempo_subida_s: number | null;
  tiempo_establecimiento_s: number | null; sobreimpulso_pct: number; dentro_tolerancia: boolean;
}
export interface FinEnsayoPid {
  error: string | null; articulacion: ArtSensor; desde: number; hasta: number;
  ganancias: { kp: number; ki: number; kd: number; tolerancia: number };
  metricas: Record<ModoPid, MetricasPid> | null; csv: string | null; archivo: string | null; simulado: boolean;
}
const HISTORIAL_PID_MS = 15000;
export interface FinCorrida { reporte: string | null; resultados: ResultadoPrueba[] }

interface Estado {
  servidor: "conectando" | "ok" | "caido";
  resumen: Resumen | null;
  estado: EstadoRobot | null;
  sensores: Sensores | null;
  objetivo: Partial<Pose>;
  corrida: Corrida | null;
  pregunta: Pregunta | null;
  metricas: Metricas;
  lineas: Linea[];
  fin: FinCorrida | null;
  versionReportes: number;
  pid: ResumenPid | null;
  estadoPid: EstadoPid | null;
  historialPid: { t: number; e: EstadoPid }[];   // t de performance.now()
  muestrasEnsayo: Record<ModoPid, MuestraPid[]>;
  finEnsayo: FinEnsayoPid | null;
}

let estado: Estado = {
  servidor: "conectando", resumen: null, estado: null, sensores: null, objetivo: {}, corrida: null, pregunta: null,
  metricas: { latencia_ms: null, conectado_desde: null }, lineas: [], fin: null, versionReportes: 0,
  pid: null, estadoPid: null, historialPid: [], muestrasEnsayo: { SIN_PID_EXTERNO: [], CON_PID_EXTERNO: [] }, finEnsayo: null,
};
const oyentes = new Set<() => void>();
function cambiar(parcial: Partial<Estado>) {
  estado = { ...estado, ...parcial };
  oyentes.forEach((o) => o());
}
export function useBanco<T>(elegir: (e: Estado) => T): T {
  return useSyncExternalStore(
    (o) => { oyentes.add(o); return () => oyentes.delete(o); },
    () => elegir(estado),
  );
}
export const leer = () => estado;

/* ------------------------------------------------------------------ servidor */
export async function api<T = unknown>(ruta: string, cuerpo?: unknown): Promise<T> {
  let r: Response;
  try {
    r = await fetch(ruta, cuerpo === undefined ? undefined : {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(cuerpo),
    });
  } catch {
    throw new Error("No hay conexión con el servidor. ¿Sigue abierto `python -m eezybot web`?");
  }
  const datos = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error((datos as { error?: string }).error || `Error ${r.status}`);
  return datos as T;
}

// Estas órdenes mandan el robot a otro lado: lo que se estaba siguiendo con los mandos ya no vale.
const MUEVEN = new Set(["/api/home", "/api/habilitar", "/api/comando", "/api/calibracion/probar", "/api/pruebas/ejecutar", "/api/ir"]);
/** Orden al robot que avisa con un toast si falla. */
export async function orden<T = unknown>(ruta: string, cuerpo: unknown = {}): Promise<T | undefined> {
  if (MUEVEN.has(ruta)) { enCola = null; cambiar({ objetivo: {} }); }
  try {
    return await api<T>(ruta, cuerpo);
  } catch (e) {
    toast.error((e as Error).message);
    return undefined;
  }
}

let idLinea = 0;
function aplicarEstadoRobot(e: EstadoRobot) {
  // Un objetivo se olvida al llegar, con el PARO, o si el robot lleva un rato quieto sin ir hacia él.
  const olvidado = e.detenido || (!e.moviendo && !enCola && !enVuelo && performance.now() - ultimoSeguir > 1000);
  const objetivo = olvidado ? {} : { ...estado.objetivo };
  for (const art of Object.keys(objetivo) as Art[]) if (e.posiciones[art] === objetivo[art]) delete objetivo[art];
  cambiar({ estado: e, objetivo });
}

export function iniciarEventos() {
  const fuente = new EventSource("/api/eventos");
  fuente.onopen = () => cambiar({ servidor: "ok" });
  fuente.onerror = () => cambiar({ servidor: "caido" });
  fuente.onmessage = (m) => {
    const d = JSON.parse(m.data);
    switch (d.tipo) {
      case "conexion": {
        const r = d as Resumen;
        cambiar({ resumen: r, corrida: r.corrida, pregunta: r.pregunta, metricas: r.metricas ?? estado.metricas, servidor: "ok", sensores: r.sensores ?? null });
        if (r.estado) aplicarEstadoRobot(r.estado);
        else cambiar({ estado: null });
        if (!r.con_pid) cambiar({ pid: null, estadoPid: null, historialPid: [] });
        else void api<ResumenPid>("/api/pid").then(aplicarPid).catch(() => {});
        break;
      }
      case "pid": aplicarEstadoPid(d.estado as EstadoPid); break;
      case "pid_ajuste": { const { tipo: _, ...resto } = d; aplicarPid(resto as ResumenPid); break; }
      case "pid_muestra": {
        const modo = d.modo as ModoPid;
        cambiar({ muestrasEnsayo: { ...estado.muestrasEnsayo, [modo]: [...estado.muestrasEnsayo[modo], { t: d.t, ref: d.ref, med: d.med, orden: d.orden }] } });
        break;
      }
      case "pid_fin": {
        const fin = d as FinEnsayoPid;
        cambiar({ finEnsayo: fin });
        if (fin.error) toast.error(fin.error);
        else toast.success(`Ensayo terminado: ${fin.archivo ?? ""}`);
        break;
      }
      case "pid_barrido_fin": {
        const fin = d as FinBarridoPid;
        if (fin.error) toast.error(fin.error);
        else toast.success(`Sensor de ${fin.articulacion} calibrado con ${fin.puntos.length} puntos`);
        break;
      }
      case "estado": aplicarEstadoRobot(d as EstadoRobot); break;
      case "metricas": cambiar({ metricas: d as Metricas }); break;
      case "sensores": cambiar({ sensores: d.sensores as Sensores }); break;
      case "linea": {
        const lineas = estado.lineas.length > 1500 ? estado.lineas.slice(-1200) : estado.lineas.slice();
        lineas.push({ id: ++idLinea, t: d.t, dir: d.dir, texto: d.texto });
        cambiar({ lineas });
        break;
      }
      case "aviso": toast(d.texto); break;
      case "pregunta": cambiar({ pregunta: d.pregunta }); break;
      case "corrida": cambiar({ corrida: d as Corrida }); break;
      case "fin_corrida": {
        const fin = d as FinCorrida;
        cambiar({ corrida: null, pregunta: null, fin, versionReportes: estado.versionReportes + 1 });
        const malas = fin.resultados.filter((r) => r.veredicto === "FAIL" || r.veredicto === "ERROR").length;
        if (!fin.resultados.length) toast.error("La corrida no llegó a ejecutar ninguna prueba.");
        else if (malas) toast.error(`Corrida terminada: ${malas} prueba(s) con problemas.`);
        else toast.success("Corrida terminada: todo aprobado.");
        break;
      }
      case "calibracion":
        if (estado.resumen) cambiar({ resumen: { ...estado.resumen, articulaciones: d.articulaciones } });
        break;
    }
  };
}

/** Lo que contesta /api/pid o llega por el evento pid_ajuste. Al empezar un ensayo se borran las muestras del anterior. */
export function aplicarPid(p: ResumenPid) {
  const empieza = !!p.ensayo && !estado.pid?.ensayo;
  cambiar({ pid: p, ...(empieza ? { muestrasEnsayo: { SIN_PID_EXTERNO: [], CON_PID_EXTERNO: [] }, finEnsayo: null } : {}) });
  if (p.estado) aplicarEstadoPid(p.estado);
}
function aplicarEstadoPid(e: EstadoPid) {
  const t = performance.now();
  const historialPid = estado.historialPid.filter((h) => h.t > t - HISTORIAL_PID_MS);
  historialPid.push({ t, e });
  cambiar({ estadoPid: e, historialPid });
}

/* ------------------------------------------------------------------ mando */
/** Hasta dónde puede ir ahora una articulación: el brazo y el antebrazo se limitan entre sí para no chocar. */
export function alcance(r: Resumen, meta: Pose, art: Art): { min: number; max: number } {
  const { min, max } = r.articulaciones[art];
  if (art !== "BRAZO" && art !== "ANTEBRAZO") return { min, max };
  const otra = art === "BRAZO" ? meta.ANTEBRAZO : meta.BRAZO;  // el codo es la suma ANTEBRAZO + BRAZO (firmware 0.4)
  const [a, b] = [r.codo.min - otra, r.codo.max - otra];
  const desde = Math.max(min, a), hasta = Math.min(max, b);
  return desde <= hasta ? { min: desde, max: hasta } : { min: meta[art], max: meta[art] };
}

export const libre = (e: Estado = estado) => !!e.resumen?.conectado && !e.corrida && !e.pid?.ensayo && !e.pid?.barrido && !e.estado?.detenido;

// Seguimiento en vivo: junta las órdenes y manda una a la vez, tan rápido como responda el robot.
let enCola: Partial<Pose> | null = null;
let enVuelo = false;
let ultimoSeguir = 0;
let parando = false;   // desde que se toca PARO hasta que el robot informa que está detenido
export function seguir(pose: Partial<Pose>) {
  if (!libre() || parando) return;
  ultimoSeguir = performance.now();
  cambiar({ objetivo: { ...estado.objetivo, ...pose } });
  // Se mandan todos los objetivos pendientes: la articulación que no va en la orden se queda donde está, a medio camino.
  enCola = { ...estado.objetivo };
  if (!enVuelo) void enviar();
}
async function enviar() {
  if (!enCola) return;
  const pose = enCola;
  enCola = null;
  enVuelo = true;
  try {
    await api("/api/seguir", { pose });
  } catch (e) {
    if (!parando) toast.error((e as Error).message);   // tras un PARO es normal que el robot la rechace
    const objetivo = { ...estado.objetivo };
    for (const art of Object.keys(pose) as Art[]) delete objetivo[art];
    cambiar({ objetivo });
  } finally {
    enVuelo = false;
    if (enCola) setTimeout(enviar, 40);
  }
}

export async function parar() {
  if (!estado.resumen?.conectado) return;
  parando = true;
  enCola = null;
  try {
    await api("/api/parar", {});
    toast.warning("Parada de emergencia: servos sueltos.");
  } catch (e) {
    toast.error((e as Error).message);
  } finally {
    setTimeout(() => { parando = false; }, 300);
  }
}
