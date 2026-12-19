// Lo que necesita cualquier mando para mover el robot. Aquí no hay diseño: eso va en Diales.tsx.
import * as React from "react";

import { COLOR_VAR, NOMBRES, alcance, libre, orden, seguir, useBanco, type Art, type Pose } from "@/banco";

/** Una articulación: límites, hasta dónde puede ir ahora (`desde` y `hasta`), posición real (`pos`), a dónde va (`meta`)
 * y cómo moverla. Nulo si aún no hay datos. */
export function useEje(art: Art) {
  const resumen = useBanco((e) => e.resumen);
  const posiciones = useBanco((e) => e.estado?.posiciones);
  const objetivo = useBanco((e) => e.objetivo);
  const puede = useBanco((e) => libre(e));
  if (!resumen || !posiciones) return null;
  const lim = resumen.articulaciones[art], metas = { ...posiciones, ...objetivo } as Pose;
  const { min: desde, max: hasta } = alcance(resumen, metas, art);
  return {
    art, nombre: NOMBRES[art], color: COLOR_VAR[art], min: lim.min, max: lim.max, desde, hasta, pos: posiciones[art], meta: metas[art], puede,
    mover: (grados: number) => seguir({ [art]: Math.round(Math.min(hasta, Math.max(desde, grados))) }),
  };
}

/** La pinza: el mínimo es cerrada y el máximo, abierta. */
export function usePinza() {
  const eje = useEje("GRIPPER");
  if (!eje) return null;
  return {
    ...eje, nombre: "Pinza", abierta: eje.meta > (eje.min + eje.max) / 2,
    apertura: (eje.pos - eje.min) / Math.max(1, eje.max - eje.min),
    poner: (abrir: boolean) => eje.mover(abrir ? eje.max : eje.min),
  };
}

export const MOVIMIENTOS = {
  suave: { nombre: "Suave", velocidad: 30, aceleracion: 120, ayuda: "30 °/s, acelera despacio" },
  normal: { nombre: "Normal", velocidad: 60, aceleracion: 240, ayuda: "60 °/s" },
  rapido: { nombre: "Rápido", velocidad: 120, aceleracion: 600, ayuda: "120 °/s, acelera fuerte" },
} as const;
export type Movimiento = keyof typeof MOVIMIENTOS;

// La velocidad queda en el robot hasta desconectar: se recuerda, aunque se recargue la página, mientras dure la conexión.
const CLAVE = "eezybot-movimiento";
function guardado(sesion: number | null): Movimiento {
  const [s, m] = (localStorage.getItem(CLAVE) ?? "").split("|");
  return sesion !== null && s === String(sesion) && m in MOVIMIENTOS ? (m as Movimiento) : "normal";
}
export function useMovimiento() {
  const conectado = useBanco((e) => !!e.resumen?.conectado);
  const sesion = useBanco((e) => e.metricas.conectado_desde);
  const [, repintar] = React.useReducer((n: number) => n + 1, 0);
  const elegir = (m: Movimiento) => {
    localStorage.setItem(CLAVE, `${sesion}|${m}`);
    repintar();
    void orden("/api/velocidad", { grados_s: MOVIMIENTOS[m].velocidad });
    void orden("/api/aceleracion", { grados_s2: MOVIMIENTOS[m].aceleracion });
  };
  return { movimiento: guardado(sesion), elegir, conectado };
}

export function useReposo() {
  const puede = useBanco((e) => libre(e));
  return { puede, ir: () => void orden("/api/home") };
}
