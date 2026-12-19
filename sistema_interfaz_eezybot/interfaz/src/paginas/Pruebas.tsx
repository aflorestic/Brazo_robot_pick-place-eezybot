import { CircleCheck, CircleDashed, CircleX, Clock, Eye, LoaderCircle, Play, SkipForward, Square, TriangleAlert } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import * as React from "react";

import type { Pregunta as PreguntaBanco } from "@/banco";
import { Ayuda, BotonAccion, Insignia, Interruptor, Tarjeta } from "@/componentes/comunes";
import { Historial, ListaReportes } from "@/componentes/Reportes";
import { cn } from "@/lib/utils";
import { usePruebas, type PaginaPruebas, type Paso } from "./logica/pruebas";

/** La página de Pruebas: lo que hace está en logica/pruebas.ts; aquí solo se dibuja. */
export function Pruebas() {
  return <VistaPruebas p={usePruebas()} />;
}

const NODO: Record<Paso, { icono: typeof CircleCheck; clase: string; texto?: string }> = {
  fuera: { icono: CircleDashed, clase: "text-muted-foreground/50" },
  lista: { icono: CircleDashed, clase: "text-muted-foreground" },
  cola: { icono: Clock, clase: "text-muted-foreground", texto: "EN COLA" },
  corriendo: { icono: LoaderCircle, clase: "text-primary animate-spin", texto: "EN CURSO" },
  PASS: { icono: CircleCheck, clase: "text-ok", texto: "PASS" },
  FAIL: { icono: CircleX, clase: "text-falla", texto: "FAIL" },
  ERROR: { icono: TriangleAlert, clase: "text-alerta", texto: "ERROR" },
  OMITIDA: { icono: SkipForward, clase: "text-muted-foreground", texto: "OMITIDA" },
};
const TONO: Partial<Record<Paso, "ok" | "falla" | "alerta" | "neutro" | "activo">> = {
  cola: "neutro", corriendo: "activo", PASS: "ok", FAIL: "falla", ERROR: "alerta", OMITIDA: "neutro",
};

/** Franja con la pregunta del banco: no es una ventana modal, el resto sigue a la vista. */
function Pregunta({ p, responder }: { p: PreguntaBanco | null; responder: (valor: unknown) => Promise<void> }) {
  const [mm, setMm] = React.useState("");
  const primero = React.useRef<HTMLElement | null>(null);
  React.useEffect(() => { if (p) setTimeout(() => primero.current?.focus(), 50); setMm(""); }, [p]);
  return (
    <AnimatePresence>
    {p && (
    <motion.div role="alert" initial={{ opacity: 0, y: -10, scale: 0.98 }} animate={{ opacity: 1, y: 0, scale: 1 }} exit={{ opacity: 0, y: -8 }}
      data-zona="pregunta" className="hoja flex flex-wrap items-center justify-between gap-4 rounded-panel !bg-[rgba(255,214,90,.32)] px-6 py-4 dark:!bg-[rgba(200,150,20,.22)]">
      <p className="max-w-[60ch] text-[18px] font-semibold">{p.texto}</p>
      <div className="flex items-center gap-2">
        {p.tipo === "confirmar" && <>
          <BotonAccion ref={(n) => { primero.current = n; }} variante="primario" className="h-11 min-w-24" accion={() => responder(true)}>Sí</BotonAccion>
          <BotonAccion variante="peligro" className="h-11 min-w-24" accion={() => responder(false)}>No</BotonAccion>
        </>}
        {p.tipo === "numero" && <>
          <input
            ref={(n) => { primero.current = n; }} type="number" min={0} step={0.5} value={mm} placeholder="mm" aria-label="Respuesta en milímetros"
            onChange={(e) => setMm(e.target.value)} onKeyDown={(e) => e.key === "Enter" && responder(mm)}
            className="hoja campo h-11 w-28 rounded-control px-4 text-base text-foreground outline-none"
          />
          <BotonAccion variante="primario" className="h-11" accion={() => responder(mm)}>Enviar</BotonAccion>
        </>}
        {p.tipo === "pausa" && (
          <BotonAccion ref={(n) => { primero.current = n; }} variante="primario" className="h-11" accion={() => responder(true)}>Listo, seguir</BotonAccion>
        )}
      </div>
    </motion.div>
    )}
    </AnimatePresence>
  );
}

function VistaPruebas({ p }: { p: PaginaPruebas }) {
  const { pruebas, elegidas, corrida, fin, conectado, reportes, paso, total, progreso, cuenta } = p;
  const automatico = p.automatico, minutos = p.minutos, ciclos = p.ciclos;

  return (
    <div className="grid gap-(--hueco)">
      <Pregunta p={p.pregunta} responder={p.responder} />
      <div className="grid items-start gap-(--hueco) xl:grid-cols-[minmax(0,1fr)_360px]">
        <Tarjeta
          titulo="Pruebas"
          accion={!corrida && (
            <button className="text-xs font-medium text-primary hover:underline"
              onClick={() => p.elegirTodas(elegidas.size !== pruebas.length)}>
              {elegidas.size === pruebas.length ? "Quitar todas" : "Elegir todas"}
            </button>
          )}
        >
          {corrida && (
            <div className="px-6 pt-4">
              <div className="mb-1.5 flex justify-between text-xs font-medium text-muted-foreground">
                <span>{corrida.cancelando ? "Cancelando…" : `${p.hechas} de ${total} listas`}</span>
                <span>{Math.round(progreso)}%</span>
              </div>
              <div className="h-2 overflow-hidden rounded-full bg-muted">
                <div className="h-full rounded-full bg-primary transition-[width] duration-500 ease-out" style={{ width: `${progreso}%` }} />
              </div>
            </div>
          )}
          {!corrida && fin && fin.resultados.length > 0 && (
            <div className="flex flex-wrap gap-2 px-6 pt-4">
              <Insignia tono="ok">{cuenta("PASS")} PASS</Insignia>
              {cuenta("FAIL") > 0 && <Insignia tono="falla">{cuenta("FAIL")} FAIL</Insignia>}
              {cuenta("ERROR") > 0 && <Insignia tono="alerta">{cuenta("ERROR")} ERROR</Insignia>}
              {cuenta("OMITIDA") > 0 && <Insignia tono="neutro">{cuenta("OMITIDA")} omitidas</Insignia>}
            </div>
          )}
          <ol className="relative px-6 pt-4 pb-2">
            {pruebas.map((prueba, i) => {
              const estado = paso(prueba.id);
              const nodo = NODO[estado];
              const Icono = nodo.icono;
              const r = p.resultado(prueba.id);
              const ultimo = i === pruebas.length - 1;
              return (
                <li key={prueba.id} className={cn("relative grid grid-cols-[28px_1fr_auto] gap-x-4 pb-5", estado === "fuera" && "opacity-55")}>
                  {!ultimo && (
                    <span aria-hidden="true" className={cn("absolute top-7 bottom-0 left-[13px] w-0.5 rounded-full",
                      ["PASS", "FAIL", "ERROR", "OMITIDA"].includes(estado) ? "bg-primary/40" : "bg-border")} />
                  )}
                  <span className="relative z-10 grid size-7 place-items-center rounded-full">
                    {corrida ? <Icono className={cn("size-[22px]", nodo.clase)} aria-hidden="true" /> : (
                      <input
                        type="checkbox" checked={elegidas.has(prueba.id)} aria-label={prueba.nombre}
                        onChange={(e) => p.alternar(prueba.id, e.target.checked)}
                        className="size-[18px] cursor-pointer accent-[var(--primary)]"
                      />
                    )}
                  </span>
                  <div className="min-w-0 pt-0.5">
                    <div className="flex items-center gap-2 text-[15px] font-medium">
                      <Ayuda texto={prueba.descripcion}><span tabIndex={0} className="cursor-default outline-none">{prueba.nombre}</span></Ayuda>
                      {prueba.requiere_operador && (
                        <Ayuda texto="Te pregunta lo que solo se ve mirando el brazo">
                          <Eye tabIndex={0} className="size-4 text-muted-foreground outline-none" strokeWidth={1.8} aria-label="Pide confirmación visual" />
                        </Ayuda>
                      )}
                    </div>
                    {r && <p className={cn("mt-1 text-[13px] leading-snug", (r.veredicto === "FAIL" || r.veredicto === "ERROR") ? "text-falla" : "text-muted-foreground")}>
                      {r.detalle} · {r.duracion_s.toFixed(1)} s</p>}
                  </div>
                  {nodo.texto && TONO[estado] && <div className="pt-0.5"><Insignia tono={TONO[estado]!}>{nodo.texto}</Insignia></div>}
                </li>
              );
            })}
          </ol>
        </Tarjeta>

        <div className="grid gap-(--hueco)">
          <Tarjeta>
            <div className="grid gap-5 p-6">
              {corrida ? (
                <BotonAccion variante="peligro" className="h-12 text-base" disabled={corrida.cancelando} accion={p.cancelar}>
                  <Square className="size-4" /> Cancelar corrida
                </BotonAccion>
              ) : (
                <BotonAccion variante="primario" className="h-12 text-base" disabled={!conectado || elegidas.size === 0} accion={p.ejecutar}>
                  <Play className="size-4" /> Ejecutar {elegidas.size === pruebas.length ? "todas" : elegidas.size}
                </BotonAccion>
              )}
              <Ayuda texto="Corre sin hacerte preguntas; las pruebas visuales quedan sin confirmar">
                <div><Interruptor marcado={automatico} onCambio={p.setAutomatico} etiqueta="Automático" disabled={!!corrida} /></div>
              </Ayuda>
              <div className="grid gap-3 border-t pt-5 text-[14px]">
                <label className="flex items-center justify-between gap-3 text-muted-foreground">Resistencia
                  <span className="flex items-center gap-2"><input type="number" min={0.1} max={120} step={0.5} value={minutos} disabled={!!corrida}
                    onChange={(e) => p.setMinutos(Number(e.target.value))} className="hoja campo h-9 w-20 rounded-control px-3 text-foreground outline-none" />min</span>
                </label>
                <label className="flex items-center justify-between gap-3 text-muted-foreground">Ciclos del gripper
                  <input type="number" min={1} max={500} value={ciclos} disabled={!!corrida}
                    onChange={(e) => p.setCiclos(Number(e.target.value))} className="hoja campo h-9 w-20 rounded-control px-3 text-foreground outline-none" />
                </label>
              </div>
            </div>
          </Tarjeta>
          <Tarjeta titulo="Historial"><div className="pt-3"><Historial reportes={reportes} /></div></Tarjeta>
          {reportes.length > 0 && <Tarjeta titulo="Reportes"><div className="pt-2"><ListaReportes reportes={reportes} /></div></Tarjeta>}
        </div>
      </div>
    </div>
  );
}

