// Lo que necesita cualquier mando para llevar la pinza a un punto (X, Y, Z en mm). Aquí no hay diseño.
// La cuenta la hace el servidor (eezybot/cinematica.py): directa, inversa e ir.
import * as React from "react";

import { api, leer, libre, orden, useBanco, type Art, type Pose } from "@/banco";

export interface Punto { x: number; y: number; z: number }
export interface Solucion { pose: Pose; pedido: Punto; alcanzado: Punto; error_mm: number }
export const EJES = ["x", "y", "z"] as const;
export type Eje = (typeof EJES)[number];
/** Las articulaciones que mueve la cinemática (la pinza no cambia el punto). */
export const ARTS_PUNTO: Art[] = ["BASE", "BRAZO", "ANTEBRAZO"];

/** Dónde está la pinza ahora (se pregunta al servidor cuando cambian los ángulos, como mucho 5 veces por segundo). */
export function usePuntoActual(): Punto | null {
  const pos = useBanco((e) => e.estado?.posiciones);
  const clave = pos ? `${pos.BASE},${pos.BRAZO},${pos.ANTEBRAZO}` : "";
  const [punto, setPunto] = React.useState<Punto | null>(null);
  React.useEffect(() => {
    if (!clave) { setPunto(null); return; }
    let vigente = true;
    const id = window.setTimeout(() => {
      const p = leer().estado?.posiciones;
      if (!p) return;
      api<Punto>("/api/cinematica/directa", { pose: { BASE: p.BASE, BRAZO: p.BRAZO, ANTEBRAZO: p.ANTEBRAZO } })
        .then((r) => { if (vigente) setPunto(r); })
        .catch(() => { /* sin servidor: se queda el último */ });
    }, 200);
    return () => { vigente = false; window.clearTimeout(id); };
  }, [clave]);
  return punto;
}

/** Ángulos para un punto, sin mover nada. Devuelve la solución o el motivo por el que no llega. */
export async function calcular(p: Punto): Promise<{ solucion: Solucion } | { motivo: string }> {
  try {
    return { solucion: await api<Solucion>("/api/cinematica/inversa", p) };
  } catch (e) {
    return { motivo: (e as Error).message };
  }
}

/** Llevar la pinza a un punto. Si no llega, avisa y no mueve. */
export function useLlevar() {
  const puede = useBanco((e) => libre(e));
  const simulado = useBanco((e) => !!e.resumen?.simulado);
  const actual = usePuntoActual();
  const ir = (p: Punto) => orden<Solucion>("/api/ir", p);
  return { puede, simulado, actual, ir };
}
