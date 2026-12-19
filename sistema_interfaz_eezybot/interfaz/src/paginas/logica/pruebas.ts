// Lo que hace la página de Pruebas, sin el diseño: qué pruebas hay, cuáles se eligieron, cómo va la corrida, la pregunta
// al operador y los reportes guardados. La página (Pruebas.tsx) solo dibuja lo que llega en `p`.
import * as React from "react";
import { toast } from "sonner";

import { api, orden, useBanco, type Corrida, type FinCorrida, type Pregunta, type ResultadoPrueba } from "@/banco";
import { useReportes, type ResumenReporte } from "@/componentes/Reportes";

export interface InfoPrueba { id: string; nombre: string; descripcion: string; requiere_operador: boolean }
export type Veredicto = ResultadoPrueba["veredicto"];
/** En qué está cada prueba: fuera de la corrida, elegida, esperando, corriendo o con su veredicto. */
export type Paso = "fuera" | "lista" | "cola" | "corriendo" | Veredicto;

export interface PaginaPruebas {
  /** Las 9 pruebas del banco, en el orden en que corren. */
  pruebas: InfoPrueba[];
  /** Las elegidas para la próxima corrida. */
  elegidas: Set<string>;
  alternar: (id: string, elegida: boolean) => void;
  elegirTodas: (todas: boolean) => void;
  /** Sin preguntas al operador: las pruebas visuales quedan sin confirmar. */
  automatico: boolean;
  setAutomatico: (v: boolean) => void;
  /** Minutos de la prueba de resistencia. */
  minutos: number;
  setMinutos: (v: number) => void;
  /** Ciclos de la prueba del gripper. */
  ciclos: number;
  setCiclos: (v: number) => void;

  /** La corrida en curso, o null. */
  corrida: Corrida | null;
  /** La última corrida terminada en esta sesión de la página, o null. */
  fin: FinCorrida | null;
  conectado: boolean;
  paso: (id: string) => Paso;
  resultado: (id: string) => ResultadoPrueba | undefined;
  /** Pruebas terminadas y total de la corrida en curso (0 y 0 sin corrida). */
  hechas: number;
  total: number;
  /** 0 a 100. */
  progreso: number;
  /** Cuántas pruebas de la última corrida terminaron con ese veredicto. */
  cuenta: (v: Veredicto) => number;
  ejecutar: () => Promise<void>;
  cancelar: () => Promise<void>;

  /** Lo que el banco le pregunta al operador mientras corre (o null). Tipos: confirmar (Sí/No), numero (mm) o pausa (Listo). */
  pregunta: Pregunta | null;
  responder: (valor: unknown) => Promise<void>;

  /** Reportes guardados en reportes/, el más nuevo primero. Cada uno tiene reporte.md, resultados.csv y protocolo.log. */
  reportes: ResumenReporte[];
}

/** Arma lo que sale de las pruebas elegidas y de los datos de la corrida. */
function armar(base: {
  pruebas: InfoPrueba[]; elegidas: Set<string>; setElegidas: (s: Set<string>) => void; corrida: Corrida | null; fin: FinCorrida | null;
}) {
  const { pruebas, elegidas, setElegidas, corrida, fin } = base;
  const hechas = new Map((corrida?.hechas ?? fin?.resultados ?? []).map((r) => [r.id, r]));
  const paso = (id: string): Paso => {
    if (corrida) {
      if (hechas.has(id)) return hechas.get(id)!.veredicto;
      if (corrida.actual === id) return "corriendo";
      return corrida.ids.includes(id) ? "cola" : "fuera";
    }
    if (hechas.has(id)) return hechas.get(id)!.veredicto;
    return elegidas.has(id) ? "lista" : "fuera";
  };
  const total = corrida?.ids.length ?? 0;
  return {
    alternar: (id: string, si: boolean) => {
      const s = new Set(elegidas);
      if (si) s.add(id); else s.delete(id);
      setElegidas(s);
    },
    elegirTodas: (todas: boolean) => setElegidas(todas ? new Set(pruebas.map((p) => p.id)) : new Set()),
    paso,
    resultado: (id: string) => hechas.get(id),
    hechas: corrida?.hechas.length ?? 0,
    total,
    progreso: total ? (corrida!.hechas.length / total) * 100 : 0,
    cuenta: (v: Veredicto) => (fin?.resultados ?? []).filter((r) => r.veredicto === v).length,
  };
}

/** La página de verdad, contra el servidor. */
export function usePruebas(): PaginaPruebas {
  const [pruebas, setPruebas] = React.useState<InfoPrueba[]>([]);
  const [elegidas, setElegidas] = React.useState<Set<string>>(new Set());
  const [automatico, setAutomatico] = React.useState(false);
  const [minutos, setMinutos] = React.useState(15);
  const [ciclos, setCiclos] = React.useState(20);
  const corrida = useBanco((e) => e.corrida);
  const fin = useBanco((e) => e.fin);
  const pregunta = useBanco((e) => e.pregunta);
  const conectado = useBanco((e) => !!e.resumen?.conectado);
  const reportes = useReportes();

  React.useEffect(() => {
    api<InfoPrueba[]>("/api/pruebas").then((l) => { setPruebas(l); setElegidas(new Set(l.map((p) => p.id))); })
      .catch((e) => toast.error(e.message));
  }, []);

  const ejecutar = async () => {
    if (!(minutos > 0) || !(ciclos >= 1)) { toast.error("Revisa los minutos de resistencia y los ciclos del gripper."); return; }
    await orden("/api/pruebas/ejecutar", {
      ids: pruebas.filter((p) => elegidas.has(p.id)).map((p) => p.id), automatico,
      opciones: { resistencia_minutos: minutos, gripper_ciclos: Math.round(ciclos) },
    });
  };

  return {
    pruebas, elegidas, automatico, setAutomatico, minutos, setMinutos, ciclos, setCiclos, corrida, fin, conectado,
    ...armar({ pruebas, elegidas, setElegidas, corrida, fin }),
    ejecutar,
    cancelar: async () => { await orden("/api/pruebas/cancelar"); },
    pregunta,
    responder: async (valor) => { await orden("/api/pruebas/responder", { valor }); },
    reportes,
  };
}
