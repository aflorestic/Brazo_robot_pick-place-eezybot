import { House } from "lucide-react";

import type { Art } from "@/banco";
import { UiDial } from "@/components/ui/ui-dial";
import { Boton, Segmento } from "@/componentes/comunes";
import { MOVIMIENTOS, useEje, useMovimiento, usePinza, useReposo, type Movimiento } from "@/componentes/mando";
import { cn } from "@/lib/utils";

function Dial({ art }: { art: Art }) {
  const eje = useEje(art);
  if (!eje) return null;
  // En el tope del codo se dice qué hay que mover para que pueda seguir.
  const trabado = (eje.meta === eje.desde && eje.desde > eje.min) || (eje.meta === eje.hasta && eje.hasta < eje.max);
  return (
    <UiDial className="mx-auto" label={eje.nombre} min={eje.min} max={eje.max} from={eje.desde} to={eje.hasta} step={1}
      caption={trabado ? <span className="text-foreground">Tope: mueve el {art === "BRAZO" ? "antebrazo" : "brazo"}</span> : undefined} suffix="°" value={eje.meta}
      accent={eje.color} disabled={!eje.puede} onValueChange={eje.mover} onValueCommit={eje.mover} />
  );
}

const DEDO = "M-7 4 C-12 -18 -11 -36 -3 -56 L5 -56 C2 -38 2 -18 7 4 Z";
/** Los dos dedos de la pinza, que se abren lo mismo que los del robot (`apertura`, de 0 a 1). */
function DibujoPinza({ apertura, color, className }: { apertura: number; color: string; className?: string }) {
  return (
    <svg viewBox="26 12 108 80" aria-hidden="true" className={cn("overflow-visible", className)} stroke="var(--foreground)" strokeWidth={1.8} strokeLinejoin="round">
      <rect x={54} y={70} width={52} height={21} fill="var(--panel)" />
      {[-1, 1].map((lado) => (
        // El estado llega 10 veces por segundo: la transición une un dato con el siguiente.
        <g key={lado} className="transition-transform duration-150 ease-linear"
          style={{ transform: `translate(${80 + lado * 14}px, 72px) scaleX(${-lado}) rotate(${9 - apertura * 43}deg)` }}>
          <path d={DEDO} fill={`color-mix(in srgb, ${color} ${Math.round(72 + apertura * 24)}%, var(--panel))`} /><circle r={3.4} fill="var(--panel)" />
        </g>
      ))}
    </svg>
  );
}

/** Pinza: un círculo que se toca para abrir o cerrar. El dibujo se mueve con la pinza de verdad. */
function Pinza() {
  const p = usePinza();
  if (!p) return null;
  const va = Math.abs(p.meta - p.pos) > 1;
  return (
    <div className="grid content-start justify-items-center gap-3">
      <button disabled={!p.puede} onClick={() => p.poner(!p.abierta)} aria-label={p.abierta ? "Cerrar la pinza" : "Abrir la pinza"} data-zona="pinza"
        className="hoja campo grid size-[148px] cursor-pointer place-content-center justify-items-center rounded-full transition-[scale,box-shadow,background-color] duration-150 hover:bg-muted active:scale-95 disabled:pointer-events-none disabled:opacity-45"
        style={{ boxShadow: `0 0 0 ${(p.apertura * 4).toFixed(1)}px ${p.color}, var(--contorno)` }}>
        <DibujoPinza apertura={p.apertura} color={p.color} className="h-[66px]" />
        <span className="mt-1.5 text-[15px] leading-5 font-semibold">{va ? (p.abierta ? "Abriendo" : "Cerrando") : p.abierta ? "Abierta" : "Cerrada"}</span>
      </button>
      <span className="text-[12.5px] text-muted-foreground">Pinza</span>
    </div>
  );
}

/** Velocidad y vuelta al reposo: en la computadora van a la izquierda del panel; en el celular, debajo de los mandos. */
function Ajustes() {
  const { movimiento, elegir, conectado } = useMovimiento();
  const reposo = useReposo();
  return (
    <div className="max-lg:contents lg:flex lg:w-[216px] lg:shrink-0 lg:flex-col">
      <div>
        <h2 className="text-[15px] font-semibold">Mover</h2>
        <p className="mt-1 lg:mb-3 text-[13px] text-muted-foreground">Arrastra un dial o usa las flechas.</p>
      </div>
      <Segmento etiqueta="Tipo de movimiento" className="order-2 lg:mt-auto lg:shrink-0" disabled={!conectado} valor={movimiento} onCambio={elegir}
        opciones={(Object.keys(MOVIMIENTOS) as Movimiento[]).map((m) => ({ valor: m, nombre: MOVIMIENTOS[m].nombre, ayuda: MOVIMIENTOS[m].ayuda }))} />
      <Boton disabled={!reposo.puede} onClick={reposo.ir} className="order-3 lg:mt-2"><House className="size-4" /> Ir a reposo</Boton>
    </div>
  );
}

/** Todo lo necesario para mover el robot, en un solo panel. */
export function PanelMando({ className }: { className?: string }) {
  return (
    <section aria-label="Mover el robot" data-zona="mandos" className={cn("hoja flex flex-col gap-4 p-5 lg:flex-row lg:items-stretch lg:gap-6", className)}>
      <Ajustes />
      <div className="order-1 grid flex-1 grid-cols-2 justify-items-center gap-x-3 gap-y-4 lg:order-none lg:grid-cols-4 lg:border-l lg:pl-6">
        <Dial art="BASE" /><Dial art="BRAZO" /><Dial art="ANTEBRAZO" /><Pinza />
      </div>
    </section>
  );
}
