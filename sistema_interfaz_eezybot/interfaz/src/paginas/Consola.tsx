// La Consola, «Monitor» (parte 7 del rediseño, elegida el 5 dic 2026): un aparato de banco. Arriba se escribe la orden (como en
// el Monitor Serie del Arduino IDE), en el medio una pantalla que muestra todo lo que pasa por el cable y al costado teclas de
// función para ver solo un tipo de línea: lo enviado, las respuestas, los errores o los avisos (con cuántos hay de cada uno).
// Sin ninguna hundida se ve todo. Debajo, dos interruptores (mostrar el tiempo y seguir lo último) y limpiar la pantalla.
// Bajo la pantalla, una fila con los atajos. La pantalla se arma en vidrio.css (sección 4c) con los colores --pantalla-* de
// index.css; lo que la página hace está en logica/consola.ts.
// Ideas tomadas (sin copiar código):
//  - Arduino IDE 2, Monitor Serie: la línea para escribir arriba, el autodesplazamiento, la marca de tiempo y «borrar salida».
//  - Chrome DevTools, consola: filtrar por nivel con la cuenta de cada uno.
//  - 21st.dev, «Log Viewer» de klyv-ui (MIT): seguir el final se pausa al subir, con una tecla para volver a lo último.
//  - Osciloscopios y fuentes de banco: la pantalla con las teclas de función al costado y debajo.
import { ArrowDownToLine, ChevronRight, CornerDownLeft, Eraser, Radio, RotateCcw, SendHorizontal, X } from "lucide-react";
import * as React from "react";

import { ARTS, COLOR_VAR, type Art } from "@/banco";
import { Ayuda, Boton, Interruptor } from "@/componentes/comunes";
import { cn } from "@/lib/utils";
import { contar, useConsola, useSeguirFinal, type TipoLinea } from "./logica/consola";

const FILTROS: { tipo: TipoLinea; nombre: string; icono: typeof X; ayuda: string }[] = [
  { tipo: "envio", nombre: "Enviado", icono: ChevronRight, ayuda: "Solo lo que mandó la computadora (>)" },
  { tipo: "recibe", nombre: "Respuestas", icono: CornerDownLeft, ayuda: "Solo lo que contestó el Arduino (<)" },
  { tipo: "error", nombre: "Errores", icono: X, ayuda: "Solo las órdenes que el Arduino rechazó (ERR)" },
  { tipo: "evento", nombre: "Avisos", icono: Radio, ayuda: "Solo lo que el Arduino dice sin que se lo pidan: READY si se reinició, EVT WATCHDOG si se soltó" },
];
/** Ninguna tecla hundida: se ve todo. Hundir una o varias deja ver solo esas (como los niveles de la consola de Chrome). */
const NINGUNO: Record<TipoLinea, boolean> = { envio: false, recibe: false, error: false, evento: false };

const esArt = (t: string): t is Art => (ARTS as readonly string[]).includes(t);

/** El texto de una línea, con un cuadrito del color de cada articulación que nombra. */
function Texto({ texto, className }: { texto: string; className?: string }) {
  const partes = texto.split(/(\s+)/);
  return (
    <span className={className}>
      {partes.map((parte, i) => esArt(parte) ? (
        <span key={i} className="whitespace-nowrap">
          <span aria-hidden="true" className="mr-[0.3em] inline-block size-[0.62em] rounded-[calc(var(--r-marca)/3)] align-[0.02em] shadow-[0_0_0_1px_var(--surco)]"
            style={{ background: COLOR_VAR[parte] }} />
          {parte}
        </span>
      ) : parte)}
    </span>
  );
}

/** Un ajuste de sí o no, con su ayuda al pasar el mouse o al llegar con el teclado. */
function Ajuste({ marcado, onCambio, etiqueta, ayuda }: { marcado: boolean; onCambio: (v: boolean) => void; etiqueta: string; ayuda: string }) {
  return (
    <Ayuda texto={ayuda} lado="left">
      <span className="inline-flex min-h-11 items-center lg:px-1"><Interruptor marcado={marcado} onCambio={onCambio} etiqueta={etiqueta} /></span>
    </Ayuda>
  );
}

/** Tecla de función que se queda hundida mientras está encendida. */
function TeclaFuncion({ encendida, onCambio, icono: Icono, children, ayuda }: {
  encendida: boolean; onCambio: (v: boolean) => void; icono: typeof X; children: React.ReactNode; ayuda: string;
}) {
  return (
    <Ayuda texto={ayuda} lado="left">
      <button role="checkbox" aria-checked={encendida} onClick={() => onCambio(!encendida)}
        className="tecla flex h-11 min-w-0 items-center gap-2 px-3 text-[13.5px] font-medium">
        <Icono className="size-4 shrink-0" strokeWidth={2} aria-hidden="true" />
        {children}
      </button>
    </Ayuda>
  );
}

export function Consola() {
  const p = useConsola();
  const [solo, setSolo] = React.useState(NINGUNO);
  const [tiempo, setTiempo] = React.useState(true);
  const [seguir, setSeguir] = React.useState(true);
  /** Limpiar no borra nada: esconde lo que había hasta esa línea (con «Deshacer» vuelve todo). Se puede limpiar las veces que se quiera. */
  const [corte, setCorte] = React.useState<number | null>(null);

  const desde = corte === null ? p.lineas : p.lineas.filter((l) => l.id > corte);
  const cuenta = contar(desde);
  const filtrado = FILTROS.some((f) => solo[f.tipo]);
  const vistas = filtrado ? desde.filter((l) => solo[l.tipo]) : desde;
  const s = useSeguirFinal<HTMLDivElement>(vistas.map((l) => l.id), `${tiempo} ${FILTROS.map((f) => +solo[f.tipo]).join("")}`, seguir);
  const limpiar = () => setCorte(p.lineas.length ? p.lineas[p.lineas.length - 1].id : null);

  return (
    <div data-zona="monitor" className="lg:h-(--alto-pagina)">
      <section data-zona="tarjeta" aria-label="Monitor serie"
        className="hoja grid gap-4 rounded-panel p-4 lg:h-full lg:grid-cols-[minmax(0,1fr)_188px] lg:grid-rows-[auto_minmax(0,1fr)_auto] lg:p-5">

        <form onSubmit={(e) => { e.preventDefault(); p.enviar(); }} className="order-1 flex items-center gap-2 lg:order-none lg:col-span-2">
          <input value={p.texto} onChange={(e) => p.setTexto(e.target.value)}
            onKeyDown={(e) => {
              if (e.key !== "ArrowUp" && e.key !== "ArrowDown") return;
              e.preventDefault();
              p.historial(e.key === "ArrowUp" ? -1 : 1);
            }}
            spellCheck={false} autoComplete="off" autoCorrect="off" autoCapitalize="characters" enterKeyHint="send"
            aria-label="Orden para el Arduino" placeholder="Escribe una orden y Enter"
            className="hoja campo h-12 min-w-0 flex-1 rounded-campo px-4 text-[15px] font-semibold uppercase outline-none placeholder:font-normal placeholder:normal-case placeholder:text-muted-foreground" />
          <Boton variante="primario" type="submit" disabled={!p.conectado} className="h-12 px-5">
            <SendHorizontal className="size-4" aria-hidden="true" /><span className="max-sm:sr-only">Enviar</span>
          </Boton>
        </form>

        <div className="mon-marco relative order-2 flex min-h-0 flex-col lg:order-none lg:col-start-1 lg:row-start-2">
          <div className="mon-pantalla flex min-h-0 flex-1 flex-col">
            <div className="mon-estado flex items-center justify-between gap-3 px-4 py-2 text-[12px] font-semibold tracking-[0.03em]">
              <span>SERIE 115200</span>
              <span className="tabular-nums">
                {vistas.length} {vistas.length === 1 ? "LÍNEA" : "LÍNEAS"}
                {filtrado && <span className="max-sm:hidden"> · FILTRADO</span>}
                {" · "}{seguir && !s.lejos ? "SIGUE" : "PAUSA"}
              </span>
            </div>
            <div ref={s.ref} onScroll={s.alDesplazar} role="log" tabIndex={0} aria-label="Pantalla del monitor serie"
              className="h-[max(260px,calc(var(--alto)-420px))] overflow-auto py-2 text-[14px] leading-[1.75] lg:h-auto lg:min-h-0 lg:flex-1">
              {vistas.length === 0 ? (
                <div className="grid h-full place-content-center gap-1 px-6 text-center">
                  <p className="font-semibold">{desde.length ? "Nada de este tipo" : corte !== null ? "Pantalla limpia" : "Sin datos todavía"}</p>
                  <p className="mon-tenue text-[13px]">
                    {desde.length ? "Suelta el filtro para ver todo" : corte !== null ? "Lo nuevo aparece aquí" : "Lo que se mande o conteste aparece aquí"}
                  </p>
                </div>
              ) : vistas.map((l) => (
                <div key={l.id} data-tipo={l.tipo}
                  className={cn("mon-linea grid gap-x-2.5 px-4 break-words whitespace-pre-wrap", tiempo ? "grid-cols-[6.5ch_1.4ch_minmax(0,1fr)]" : "grid-cols-[1.4ch_minmax(0,1fr)]")}>
                  {tiempo && <span className="mon-tenue text-right tabular-nums whitespace-nowrap">{l.t.toFixed(1)}</span>}
                  <span className="mon-tenue">{l.dir}</span>
                  <Texto texto={l.texto} className="mon-texto min-w-0" />
                </div>
              ))}
            </div>
          </div>
          {(s.lejos || s.nuevas > 0) && (
            <button onClick={() => { setSeguir(true); s.irAlFinal(); }} className="tecla mon-nuevas inline-flex h-10 items-center gap-2 px-3.5 text-[13px] font-medium">
              <ArrowDownToLine className="size-4" aria-hidden="true" />{s.nuevas > 0 ? `${s.nuevas} nuevas` : "Ir al final"}
            </button>
          )}
        </div>

        <div className="order-4 grid content-start gap-3 lg:order-none lg:col-start-2 lg:row-start-2">
          <div role="group" aria-labelledby="mon-solo">
            <p id="mon-solo" className="mb-2 text-[12px] font-semibold text-muted-foreground">Ver solo</p>
            <div className="grid grid-cols-2 gap-2 lg:grid-cols-1">
              {FILTROS.map((f) => (
                <TeclaFuncion key={f.tipo} encendida={solo[f.tipo]} icono={f.icono} ayuda={f.ayuda}
                  onCambio={(v) => setSolo((x) => ({ ...x, [f.tipo]: v }))}>
                  <span className="truncate">{f.nombre}</span>
                  <span className="ml-auto tabular-nums opacity-75">{cuenta[f.tipo]}</span>
                </TeclaFuncion>
              ))}
            </div>
          </div>
          <div aria-hidden="true" className="h-px bg-(--linea) max-lg:hidden" />
          <div role="group" aria-label="Pantalla" className="flex flex-wrap items-center gap-x-5 gap-y-1 lg:grid lg:gap-1">
            <Ajuste marcado={tiempo} onCambio={setTiempo} etiqueta="Tiempo" ayuda="Muestra los segundos desde que se conectó" />
            <Ajuste marcado={seguir} onCambio={setSeguir} etiqueta="Seguir" ayuda="Baja sola a lo último que llega. Apágalo para leer tranquilo" />
            <div className="ml-auto flex gap-2 lg:mt-2 lg:ml-0 lg:grid">
              <Ayuda texto="Borra la pantalla (no el robot ni el historial)" lado="left">
                <button onClick={limpiar} disabled={!desde.length} className="tecla flex h-11 min-w-0 items-center gap-2 px-3 text-[13.5px] font-medium disabled:opacity-40">
                  <Eraser className="size-4 shrink-0" strokeWidth={2} aria-hidden="true" />Limpiar
                </button>
              </Ayuda>
              {corte !== null && (
                <Ayuda texto="Vuelve a mostrar lo que se limpió" lado="left">
                  <button onClick={() => setCorte(null)} className="tecla flex h-11 min-w-0 items-center gap-2 px-3 text-[13.5px] font-medium">
                    <RotateCcw className="size-4 shrink-0" strokeWidth={2} aria-hidden="true" /><span className="truncate">Deshacer</span>
                  </button>
                </Ayuda>
              )}
            </div>
          </div>
        </div>

        <div role="group" aria-label="Atajos: mandan la orden con un toque"
          className="order-3 grid grid-cols-2 gap-2 sm:grid-cols-4 lg:order-none lg:col-span-2 lg:row-start-3 xl:grid-cols-8">
          {p.atajos.map((a) => (
            <button key={a} onClick={() => p.enviar(a)} disabled={!p.conectado} aria-label={a}
              className="tecla inline-flex h-11 min-w-0 items-center justify-center px-2 text-[12.5px] font-semibold whitespace-nowrap disabled:opacity-40">
              <Texto texto={a} />
            </button>
          ))}
        </div>
      </section>
    </div>
  );
}
