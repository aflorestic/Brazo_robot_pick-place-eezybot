// Lo que hace la página de Calibración, sin el diseño: los límites guardados de cada articulación, lo que se está editando,
// si es válido, probar un ángulo (mueve el robot despacio hasta ahí), guardar y descartar.
// La página (Calibracion.tsx) solo dibuja lo que llega en `p`.
import * as React from "react";
import { toast } from "sonner";

import { ARTS, NOMBRES, libre, orden, useBanco, type Art, type Limite, type Pose } from "@/banco";

export type Campo = "min" | "home" | "max";
export const CAMPOS: { id: Campo; nombre: string }[] = [{ id: "min", nombre: "Mínimo" }, { id: "home", nombre: "Home" }, { id: "max", nombre: "Máximo" }];

export interface PaginaCalibracion {
  /** Lo que se está editando (un valor vacío o inválido queda en NaN). */
  datos: Record<Art, Limite>;
  /** Dónde está cada articulación ahora (null si el robot no informó todavía). */
  pos: Pose | null;
  /** Si se puede mover el robot ahora: conectado, sin corrida de pruebas y sin PARO. */
  puede: boolean;
  /** Hay cambios sin guardar. */
  editado: boolean;
  /** Qué está mal, en una frase ("" si todo está bien). */
  error: string;
  /** Los campos con problema, como "BASE.min". */
  malos: Set<string>;
  cambiar: (art: Art, campo: Campo, valor: string) => void;
  /** Mueve la articulación despacio hasta ese ángulo (para buscar hasta dónde llega sin trabarse ni zumbar). */
  probar: (art: Art, grados: number) => Promise<void>;
  guardar: () => Promise<void>;
  descartar: () => void;
}

export function validar(datos: Record<Art, Limite>): { error: string; malos: Set<string> } {
  const malos = new Set<string>();
  for (const art of ARTS) {
    const { min, home, max } = datos[art];
    if (![min, home, max].every((v) => Number.isInteger(v) && v >= 0 && v <= 180)) {
      CAMPOS.forEach((c) => malos.add(`${art}.${c.id}`));
      return { error: `${NOMBRES[art]}: usa números enteros entre 0 y 180.`, malos };
    }
    if (min >= max) { malos.add(`${art}.min`); malos.add(`${art}.max`); return { error: `${NOMBRES[art]}: el mínimo tiene que ser menor que el máximo.`, malos }; }
    if (home < min || home > max) { malos.add(`${art}.home`); return { error: `${NOMBRES[art]}: home tiene que quedar entre ${min}° y ${max}°.`, malos }; }
  }
  return { error: "", malos };
}

/** La página de verdad, contra el servidor. Devuelve null mientras el robot no mandó sus límites. */
export function useCalibracion(): PaginaCalibracion | null {
  const guardados = useBanco((e) => e.resumen?.articulaciones);
  const pos = useBanco((e) => e.estado?.posiciones ?? null);
  const puede = useBanco((e) => libre(e));
  const [datos, setDatos] = React.useState(guardados);
  const [editado, setEditado] = React.useState(false);
  React.useEffect(() => { if (!editado) setDatos(guardados); }, [guardados, editado]);
  if (!datos || !guardados) return null;
  const { error, malos } = validar(datos);

  return {
    datos, pos, puede, editado, error, malos,
    cambiar: (art, campo, valor) => {
      setDatos({ ...datos, [art]: { ...datos[art], [campo]: valor.trim() === "" ? NaN : Number(valor) } });
      setEditado(true);
    },
    probar: async (art, grados) => { await orden("/api/calibracion/probar", { articulacion: art, grados }); },
    guardar: async () => {
      const r = await orden("/api/calibracion", { articulaciones: datos });
      if (r) { setEditado(false); toast.success("Calibración guardada en config/calibracion.json y enviada al robot."); }
    },
    descartar: () => { setDatos(guardados); setEditado(false); },
  };
}
