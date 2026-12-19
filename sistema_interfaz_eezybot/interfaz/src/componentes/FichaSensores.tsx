// Ficha de los sensores: el voltaje del potenciómetro de BASE, BRAZO y ANTEBRAZO (ADS1115), debajo de los indicadores.
// Se eligió en la parte 9 del rediseño («Ficha», 9 dic 2026). La lógica está en componentes/sensores.ts.
import { Ayuda } from "@/componentes/comunes";
import { AYUDA_SENSOR, useSensores } from "@/componentes/sensores";

/** Una línea, como la ficha de los indicadores: cada articulación con su punto de color. Sin sensores no se dibuja. */
export function FichaSensores() {
  const lecturas = useSensores();
  if (!lecturas) return null;
  return (
    <dl aria-label="Sensores" data-zona="sensores" className="hoja grid grid-cols-3">
      {lecturas.map((l) => (
        <Ayuda key={l.art} texto={`${l.nombre}. ${AYUDA_SENSOR}`} lado="bottom">
          <div tabIndex={0} className="flex items-center justify-center gap-1.5 px-2 py-2.5 not-first:border-l">
            <dt className="sr-only">{l.nombre}</dt>
            <span aria-hidden="true" className="size-2 shrink-0 rounded-full" style={{ background: l.color }} />
            <dd className="text-[13.5px] font-semibold whitespace-nowrap tabular-nums">{l.texto}</dd>
          </div>
        </Ayuda>
      ))}
    </dl>
  );
}
