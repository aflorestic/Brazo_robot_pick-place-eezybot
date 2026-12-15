// Panel «Ir a un punto»: lleva la pinza a X, Y, Z en mm con la cinemática inversa. Se eligió en la parte 8 del rediseño
// («Casillas», 9 dic 2026). La lógica está en componentes/punto.ts; aquí solo va el dibujo.
import { Crosshair, MapPin } from "lucide-react";
import * as React from "react";

import { COLOR_VAR, NOMBRES } from "@/banco";
import { Ayuda, Boton } from "@/componentes/comunes";
import { ARTS_PUNTO, EJES, calcular, useLlevar, type Eje, type Punto, type Solucion } from "@/componentes/punto";
import { cn } from "@/lib/utils";

const AYUDA_EJES = "En mm, desde la mesa bajo el centro de la base: X al frente, Y a la izquierda del robot, Z hacia arriba.";
const AYUDA_REAL = "Con el robot real: antes comprueba hacia dónde giran el brazo y el antebrazo (paso 4 de la primera vez).";
const mm = (v: number) => v.toFixed(0);

/** Nombre del panel y dónde está la pinza ahora. */
function Cabecera({ actual, simulado }: { actual: Punto | null; simulado: boolean }) {
  return (
    <header className="flex items-center justify-between gap-3">
      <Ayuda texto={simulado ? AYUDA_EJES : `${AYUDA_EJES} ${AYUDA_REAL}`}>
        <h2 tabIndex={0} className="inline-flex items-center gap-1.5 text-[15px] font-semibold"><MapPin className="size-4" />Ir a un punto</h2>
      </Ayuda>
      <Ayuda texto="Dónde está la pinza ahora, en mm">
        <span tabIndex={0} className="text-[13px] whitespace-nowrap text-muted-foreground">
          {actual ? EJES.map((e) => `${e.toUpperCase()} ${mm(actual[e])}`).join(" · ") : "—"}
        </span>
      </Ayuda>
    </header>
  );
}

/** Tres casillas X, Y, Z. Mientras se escribe, muestra los ángulos que harían falta (o por qué no llega); «Ir» mueve. */
export function PanelPunto() {
  const { puede, simulado, actual, ir } = useLlevar();
  const [texto, setTexto] = React.useState<Record<Eje, string> | null>(null);
  const [calculo, setCalculo] = React.useState<{ solucion: Solucion } | { motivo: string } | null>(null);

  // Las casillas empiezan con el punto de ahora.
  React.useEffect(() => {
    if (actual && !texto) setTexto({ x: mm(actual.x), y: mm(actual.y), z: mm(actual.z) });
  }, [actual, texto]);

  const punto: Punto | null = texto && EJES.every((e) => texto[e].trim() !== "" && Number.isFinite(Number(texto[e])))
    ? { x: Number(texto.x), y: Number(texto.y), z: Number(texto.z) } : null;
  const clave = punto ? `${punto.x},${punto.y},${punto.z}` : "";
  React.useEffect(() => {
    if (!punto) { setCalculo(null); return; }
    let vigente = true;
    const id = window.setTimeout(() => void calcular(punto).then((r) => { if (vigente) setCalculo(r); }), 250);
    return () => { vigente = false; window.clearTimeout(id); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [clave]);

  const solucion = calculo && "solucion" in calculo ? calculo.solucion : null;
  return (
    <section aria-label="Ir a un punto" data-zona="punto" className="hoja grid gap-3 p-5 lg:[@media(max-height:860px)]:gap-2 lg:[@media(max-height:860px)]:p-4">
      <Cabecera actual={actual} simulado={simulado} />
      <form className="grid grid-cols-[1fr_1fr_1fr_auto] items-end gap-2"
        onSubmit={(e) => { e.preventDefault(); if (punto && solucion && puede) void ir(punto); }}>
        {EJES.map((e) => (
          <label key={e} className="grid gap-1">
            <span className="pl-1 text-[13px] text-muted-foreground">{e.toUpperCase()}</span>
            <input type="number" step={1} inputMode="decimal" value={texto?.[e] ?? ""} disabled={!texto}
              onChange={(ev) => setTexto((t) => (t ? { ...t, [e]: ev.target.value } : t))}
              className="hoja campo h-11 w-full min-w-0 rounded-campo px-2.5 font-mono text-[16px] outline-none disabled:opacity-45" />
          </label>
        ))}
        <Ayuda texto="Copiar el punto de ahora">
          <Boton type="button" aria-label="Copiar el punto de ahora" className="size-11 px-0" disabled={!actual}
            onClick={() => actual && setTexto({ x: mm(actual.x), y: mm(actual.y), z: mm(actual.z) })}>
            <Crosshair className="size-4" />
          </Boton>
        </Ayuda>
        <div className="col-span-4 flex min-h-10 items-center justify-between gap-3">
          <p aria-live="polite" className={cn("text-[13px] leading-snug", !solucion && "text-muted-foreground", calculo && "motivo" in calculo && "text-falla")}>
            {solucion
              ? ARTS_PUNTO.map((a) => (
                <span key={a} className="mr-2.5 inline-flex items-center gap-1 whitespace-nowrap">
                  <span className="size-2 rounded-full" style={{ background: COLOR_VAR[a] }} />
                  {/* En una ventana baja, solo el punto de color: así cabe en una línea */}
                  <span className="lg:[@media(max-height:860px)]:sr-only">{NOMBRES[a]}</span> {solucion.pose[a]}°
                </span>
              ))
              : calculo && "motivo" in calculo ? calculo.motivo.replace(/^No llego a \([^)]*\) mm: /, "No llega: ") : "Escribe X, Y y Z"}
          </p>
          <Boton type="submit" variante="primario" disabled={!puede || !solucion} className="shrink-0">Ir</Boton>
        </div>
      </form>
    </section>
  );
}
