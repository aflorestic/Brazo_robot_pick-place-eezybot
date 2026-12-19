import { Box, Focus, Power, Ruler } from "lucide-react";
import { AnimatePresence, motion } from "motion/react";
import * as React from "react";

import { orden, useBanco } from "@/banco";
import { Ayuda, BotonAccion, Segmento } from "@/componentes/comunes";
import { PanelMando } from "@/componentes/Diales";
import { FichaSensores } from "@/componentes/FichaSensores";
import { PanelPickPlace } from "@/componentes/PanelPickPlace";
import { PanelPunto } from "@/componentes/PanelPunto";
import { Indicadores } from "@/componentes/Indicadores";
import { Telemetria } from "@/componentes/Telemetria";
import { Vista3D, type Modo } from "@/componentes/Vista3D";
import { cn } from "@/lib/utils";

/** El robot (3D o plano) con el selector de vista y su estado. */
function Escenario({ className }: { className?: string }) {
  const [modo, setModoEstado] = React.useState<Modo>(() => (localStorage.getItem("eezybot-vista") === "plano" ? "plano" : "3d"));
  const [sin3D, setSin3D] = React.useState(false);
  const estado = useBanco((e) => e.estado);
  const enCorrida = useBanco((e) => !!e.corrida);
  const modoReal: Modo = sin3D ? "plano" : modo;
  const setModo = (m: Modo) => { localStorage.setItem("eezybot-vista", m); setModoEstado(m); };

  React.useEffect(() => {
    const irAPlano = () => setModo("plano");
    const ir3D = () => setModo("3d");
    window.addEventListener("eezybot:plano", irAPlano);
    window.addEventListener("eezybot:vista", ir3D);
    return () => { window.removeEventListener("eezybot:plano", irAPlano); window.removeEventListener("eezybot:vista", ir3D); };
  }, []);

  const detenido = !!estado?.detenido && !enCorrida;
  const chip = enCorrida ? "Pruebas en curso" : detenido ? "Detenido" : estado?.moviendo ? "Moviéndose" : "En reposo";

  return (
    <div data-zona="escenario" className={cn("hoja relative isolate overflow-hidden rounded-panel after:pointer-events-none after:absolute after:inset-0 after:shadow-(--contorno)", className)}>
      <Vista3D modo={modoReal} onSin3D={() => setSin3D(true)} />

      <div data-zona="vista" className="absolute top-4 left-4 flex items-center gap-2">
          <Segmento etiqueta="Vista" valor={modoReal} onCambio={setModo}
            opciones={[
              { valor: "3d", nombre: <span className="inline-flex items-center gap-1.5"><Box className="size-3.5" />3D</span> },
              { valor: "plano", nombre: <span className="inline-flex items-center gap-1.5"><Ruler className="size-3.5" />Plano</span> },
            ]} />
          {modoReal === "3d" && (
            <Ayuda texto="Centrar la cámara">
              <button onClick={() => window.dispatchEvent(new CustomEvent("eezybot:vista", { detail: "3/4" }))} aria-label="Centrar la cámara"
                className="tecla grid size-10 place-items-center">
                <Focus className="size-[17px]" strokeWidth={1.8} />
              </button>
            </Ayuda>
          )}
      </div>

      <div data-zona="estado" className="pointer-events-none absolute bottom-4 left-4 flex items-center gap-2">
        <span className={cn("hoja inline-flex items-center gap-2 rounded-control px-4 py-2 text-[13px] font-medium",
          detenido && "!bg-falla text-background")}>
          <span className={cn("size-2 rounded-full", detenido ? "bg-background" : estado?.moviendo || enCorrida ? "bg-[#f2b90f] [animation:latido_.9s_ease-in-out_infinite]" : "bg-ok")} />
          {chip}
        </span>
      </div>

      <AnimatePresence>
        {detenido && (
          <motion.div initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: 8 }}
            data-zona="detenido" className="absolute inset-x-4 bottom-16 flex justify-center sm:bottom-4">
            <div className="hoja campo flex items-center gap-4 rounded-aviso py-2 pr-2 pl-5">
              <Ayuda texto="Al reactivar, cada servo va a su posición de reposo (HOME): deja el brazo cerca de ella">
                <span className="text-[14px]">Servos sueltos</span>
              </Ayuda>
              <BotonAccion variante="primario" accion={() => orden("/api/habilitar")}><Power className="size-4" /> Reactivar</BotonAccion>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}

/** El robot arriba, sus datos a la derecha y los mandos abajo, a lo ancho, como en un pupitre. */
export function Control() {
  return (
    <div data-zona="control" className="grid gap-(--hueco) lg:h-(--alto-pagina) lg:min-h-[600px] lg:grid-cols-[1fr_340px] lg:grid-rows-[minmax(0,1fr)_auto]">
      <Escenario className="h-[300px] lg:h-auto" />
      {/* La telemetría se achica para que entren todas las placas sin barra de desplazamiento. Solo en una ventana
          muy baja, donde ni así caben, la columna se desplaza con la rueda (sin barra a la vista; el margen negativo
          deja ver las sombras del vidrio). */}
      <div className="order-last flex flex-col gap-(--hueco) lg:order-none lg:-mx-4 lg:-mt-4 lg:min-h-0 lg:overflow-y-auto lg:px-4 lg:pt-4 lg:pb-1 lg:[scrollbar-width:none]">
        <Indicadores />
        <FichaSensores />
        <Telemetria />
        <PanelPunto />
        <PanelPickPlace />
      </div>
      <PanelMando className="lg:col-span-2" />
    </div>
  );
}
