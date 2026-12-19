import { Crosshair, RotateCcw, Save } from "lucide-react";

import { ARTS, COLOR_VAR, NOMBRES } from "@/banco";
import { Ayuda, Boton, BotonAccion, Tarjeta } from "@/componentes/comunes";
import { cn } from "@/lib/utils";
import { CAMPOS, useCalibracion, type PaginaCalibracion } from "./logica/calibracion";

/** La página de Calibración: lo que hace está en logica/calibracion.ts; aquí solo se dibuja (cuando el robot ya mandó sus límites). */
export function Calibracion() {
  const p = useCalibracion();
  return p && <VistaCalibracion p={p} />;
}

function VistaCalibracion({ p }: { p: PaginaCalibracion }) {
  const { datos, pos, puede, editado, error, malos, cambiar } = p;

  return (
    <div className="grid gap-(--hueco)">
      <p className="px-2 pt-1 text-[15px] text-muted-foreground">
        Hasta dónde llega cada articulación <span className="text-foreground">sin trabarse ni zumbar</span>.
      </p>
      <div className="grid gap-(--hueco) md:grid-cols-2">
        {ARTS.map((art) => (
          <Tarjeta key={art}>
            <div className="grid gap-5 p-6">
              <div className="flex items-center justify-between">
                <h2 className="flex items-center gap-2.5 text-[16px] font-semibold">
                  <span className="size-2.5 rounded-full" style={{ background: COLOR_VAR[art], boxShadow: `0 0 0 3px color-mix(in srgb, ${COLOR_VAR[art]} 22%, transparent)` }} />
                  {NOMBRES[art]}
                </h2>
                <span className="font-mono text-[22px] font-medium">{pos ? `${pos[art]}°` : "—"}</span>
              </div>
              {/* Barra con el rango calibrado dentro de 0–180° */}
              <div className="relative h-2.5 rounded-full bg-muted" aria-hidden="true">
                {Number.isFinite(datos[art].min) && Number.isFinite(datos[art].max) && (
                  <span className="absolute inset-y-0 rounded-full opacity-70" style={{
                    background: COLOR_VAR[art], left: `${(datos[art].min / 180) * 100}%`, width: `${(Math.max(0, datos[art].max - datos[art].min) / 180) * 100}%`,
                  }} />
                )}
                {pos && <span className="absolute -top-1 h-4 w-1 rounded-full bg-foreground" style={{ left: `calc(${(pos[art] / 180) * 100}% - 2px)` }} />}
              </div>
              <div className="grid grid-cols-3 gap-3">
                {CAMPOS.map((c) => (
                  <div key={c.id} className="grid gap-1.5">
                    <label className="pl-1 text-[13px] text-muted-foreground" htmlFor={`${art}-${c.id}`}>{c.nombre}</label>
                    <input
                      id={`${art}-${c.id}`} type="number" min={0} max={180}
                      value={Number.isFinite(datos[art][c.id]) ? datos[art][c.id] : ""}
                      aria-invalid={malos.has(`${art}.${c.id}`) || undefined}
                      onChange={(e) => cambiar(art, c.id, e.target.value)}
                      className="hoja campo h-11 w-full min-w-0 rounded-campo px-3 font-mono text-[16px] outline-none aria-invalid:!bg-falla/15 aria-invalid:text-falla"
                    />
                    <Ayuda texto="Mover lento hasta este ángulo">
                      <span className="grid">
                        <BotonAccion
                          className="h-8 gap-1.5 px-1 text-[13px] sm:px-4" disabled={!puede || !Number.isFinite(datos[art][c.id])}
                          accion={() => p.probar(art, datos[art][c.id])}
                        >
                          <Crosshair className="size-3.5" /> Probar
                        </BotonAccion>
                      </span>
                    </Ayuda>
                  </div>
                ))}
              </div>
            </div>
          </Tarjeta>
        ))}
      </div>
      <div className="flex flex-wrap items-center gap-3 px-1 pt-1">
        <BotonAccion variante="primario" disabled={!!error || !editado} accion={p.guardar}>
          <Save className="size-4" /> Guardar
        </BotonAccion>
        <Boton disabled={!editado} onClick={p.descartar}><RotateCcw className="size-4" /> Descartar</Boton>
        <p role="alert" className={cn("text-sm text-falla", !error && "invisible")}>{error || "·"}</p>
      </div>
    </div>
  );
}
