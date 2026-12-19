// Lo que hace la página PID, sin diseño: calibrar el sensor de cada articulación, las ganancias, encender y apagar el
// PID externo y el ensayo con y sin PID. El PID corre en la placa (firmware 0.3); ver eezybot/pid.py.
import * as React from "react";
import { toast } from "sonner";

import { api, aplicarPid, orden, useBanco, type ArtSensor, type ResumenPid } from "@/banco";

export interface Ganancias { kp: string; ki: string; kd: string; tolerancia: string }
const CAMPOS_GANANCIA = ["kp", "ki", "kd", "tolerancia"] as const;
export const LIMITES_GANANCIA: Record<keyof Ganancias, { min: number; max: number; paso: number }> = {
  kp: { min: 0, max: 5, paso: 0.1 }, ki: { min: 0, max: 5, paso: 0.1 }, kd: { min: 0, max: 0.2, paso: 0.01 },
  tolerancia: { min: 0.1, max: 20, paso: 0.5 },
};

/** Ángulo de cada articulación cuando el sensor da esos mV, con la calibración guardada. */
export function aGrados(cal: [number, number, number, number], mv: number) {
  const [mv1, g1, mv2, g2] = cal;
  return g1 + ((mv - mv1) * (g2 - g1)) / (mv2 - mv1);
}

export function usePid() {
  const resumen = useBanco((e) => e.resumen);
  const pid = useBanco((e) => e.pid);
  const estadoPid = useBanco((e) => e.estadoPid);
  const sensores = useBanco((e) => e.sensores);
  const detenido = useBanco((e) => !!e.estado?.detenido);
  const corrida = useBanco((e) => !!e.corrida);
  const [art, setArt] = React.useState<ArtSensor>("BASE");
  const [angulo, setAngulo] = React.useState("");
  const [ganancias, setGanancias] = React.useState<Ganancias | null>(null);
  const lim = resumen?.articulaciones[art];
  const [anguloReal, setAnguloReal] = React.useState("");
  const [paso, setPaso] = React.useState<"5" | "10" | "15">("10");
  const [escalon, setEscalon] = React.useState<{ desde: string; hasta: string }>({ desde: "", hasta: "" });

  // Al entrar a la página, o con otra placa, pedir el estado del PID.
  React.useEffect(() => {
    if (resumen?.con_pid) void api<ResumenPid>("/api/pid").then(aplicarPid).catch(() => {});
  }, [resumen?.con_pid, resumen?.conexion]);

  // Las ganancias y el escalón de partida de la articulación elegida.
  const ajuste = pid?.ajuste[art];
  React.useEffect(() => {
    if (ajuste) setGanancias({ kp: String(ajuste.kp), ki: String(ajuste.ki), kd: String(ajuste.kd), tolerancia: String(ajuste.tolerancia) });
  }, [art, ajuste?.kp, ajuste?.ki, ajuste?.kd, ajuste?.tolerancia]);   // eslint-disable-line react-hooks/exhaustive-deps
  React.useEffect(() => {
    if (!lim) return;
    const centro = Math.min(Math.max(lim.home, lim.min + 15), lim.max - 15);
    setEscalon({ desde: String(centro - 15), hasta: String(centro + 15) });
    setAngulo("");
    setAnguloReal("");
  }, [art, lim?.min, lim?.max, lim?.home]);   // eslint-disable-line react-hooks/exhaustive-deps

  const ensayo = pid?.ensayo ?? null;
  const barrido = pid?.barrido ?? null;
  const ocupado = !!ensayo || !!barrido || corrida;
  const ultimoBarrido = pid?.ultimo_barrido?.articulacion === art ? pid.ultimo_barrido : null;
  const encendido = !!estadoPid?.encendido[art];
  const mv = sensores?.[art] ?? null;
  const puntos = pid?.puntos[art] ?? {};

  const numero = (v: string) => Number(v.replace(",", "."));
  const errorGanancias = !ganancias ? null : CAMPOS_GANANCIA.map((c) => {
    const v = numero(ganancias[c]), l = LIMITES_GANANCIA[c];
    return ganancias[c].trim() === "" || !Number.isFinite(v) || v < l.min || v > l.max ? `${c === "tolerancia" ? "Tolerancia" : c.toUpperCase()}: de ${l.min} a ${l.max}` : null;
  }).find(Boolean) ?? null;
  const gananciasEditadas = !!ganancias && !!ajuste && CAMPOS_GANANCIA.some((c) => numero(ganancias[c]) !== ajuste[c]);

  const desde = numero(escalon.desde), hasta = numero(escalon.hasta);
  const errorEscalon = !lim ? null
    : !Number.isInteger(desde) || !Number.isInteger(hasta) ? "Escribe dos ángulos enteros"
    : desde < lim.min || desde > lim.max || hasta < lim.min || hasta > lim.max ? `${art} va de ${lim.min} a ${lim.max}°`
    : Math.abs(hasta - desde) < 5 ? "El escalón tiene que ser de 5° o más" : null;

  return {
    resumen, pid, estadoPid, art, setArt, ajuste, mv, puntos, encendido, ensayo, ocupado, detenido,
    angulo, setAngulo, ganancias, setGanancias, errorGanancias, gananciasEditadas, escalon, setEscalon, errorEscalon,
    simulado: !!resumen?.simulado, paso, setPaso, barrido, ultimoBarrido,
    anguloReal, setAnguloReal, correccion: pid?.correcciones?.[art] ?? null,

    /** Corre la calibración para que el voltaje de ahora dé el ángulo medido con transportador. */
    async corregir() {
      const g = numero(anguloReal);
      if (!Number.isFinite(g) || g < 0 || g > 180) { toast.error("Escribe el ángulo medido, de 0 a 180"); return; }
      const r = await orden<ResumenPid>("/api/pid/corregir", { articulacion: art, grados: g });
      if (r) {
        aplicarPid(r);
        const c = r.correcciones[art];
        if (c) toast.success(`Calibración corrida ${c.diferencia.toFixed(1).replace(".", ",")}°`);
        setAnguloReal("");
      }
    },

    /** Calibración automática: recorre todo lo que permiten los límites (y el codo), mide el voltaje y ajusta una recta. */
    async barrer() {
      if (!resumen?.simulado && !window.confirm(
        `Esto mueve el robot de verdad: ${art} recorre todo su rango de a ${paso}°, parando en cada ángulo para medir el ` +
        "voltaje. Las demás articulaciones no se mueven. Deja libre el recorrido y ten a mano el PARO. ¿Seguir?")) return;
      const r = await orden<ResumenPid>("/api/pid/barrido", { articulacion: art, paso: Number(paso) });
      if (r) aplicarPid(r);
    },
    async cancelarBarrido() {
      const r = await orden<ResumenPid>("/api/pid/cancelar", {});
      if (r) aplicarPid(r);
    },

    /** Guarda el punto 1 o 2 de la calibración: el voltaje de ahora y el ángulo real medido con transportador. */
    async punto(n: 1 | 2) {
      const g = numero(angulo);
      if (!Number.isInteger(g) || g < 0 || g > 180) { toast.error("Escribe el ángulo real, un entero de 0 a 180"); return; }
      const r = await orden<ResumenPid>("/api/pid/punto", { articulacion: art, numero: n, grados: g });
      if (r) {
        aplicarPid(r);
        if (r.ajuste[art].cal && !r.puntos[art]) toast.success(`Sensor de ${art} calibrado`);
        setAngulo("");
      }
    },
    async borrarPuntos() {
      const r = await orden<ResumenPid>("/api/pid/borrar_puntos", { articulacion: art });
      if (r) aplicarPid(r);
    },
    async guardarGanancias() {
      if (!ganancias || errorGanancias) return;
      const r = await orden<ResumenPid>("/api/pid/ganancias", {
        articulacion: art, kp: numero(ganancias.kp), ki: numero(ganancias.ki), kd: numero(ganancias.kd), tolerancia: numero(ganancias.tolerancia),
      });
      if (r) { aplicarPid(r); toast.success("Ganancias guardadas"); }
    },
    async encender(si: boolean) {
      const r = await orden<ResumenPid>("/api/pid/encender", { articulacion: art, encender: si });
      if (r) aplicarPid(r);
    },
    async ensayar() {
      if (errorEscalon) return;
      if (!resumen?.simulado && !window.confirm(
        `Esto mueve el robot de verdad: ${art} de ${desde}° a ${hasta}° de golpe, dos veces (sin PID y con PID). ` +
        "Deja libre el recorrido y ten a mano el PARO. ¿Seguir?")) return;
      const r = await orden<ResumenPid>("/api/pid/ensayo", { articulacion: art, desde, hasta });
      if (r) aplicarPid(r);
    },
  };
}
export type PaginaPid = ReturnType<typeof usePid>;

/** Descarga el CSV del último ensayo. */
export function descargarCsv(texto: string, nombre: string) {
  const enlace = document.createElement("a");
  enlace.href = URL.createObjectURL(new Blob([texto], { type: "text/csv" }));
  enlace.download = nombre;
  enlace.click();
  setTimeout(() => URL.revokeObjectURL(enlace.href), 1000);
}
