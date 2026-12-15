import * as React from "react";

import { leer, useBanco, type Pose } from "@/banco";
import { useTema } from "@/componentes/comunes";
import { VistaPlano } from "@/componentes/VistaPlano";
import { cn } from "@/lib/utils";
import { crearEscena, type ColoresMesa, type Escena, type NombreVista } from "@/tres/escena";

export type Modo = "3d" | "plano";

/** Colores de la mesa ya resueltos por el navegador (los tokens pueden ser mezclas). */
function coloresMesa(caja: HTMLElement): ColoresMesa {
  const prueba = document.createElement("i");
  caja.append(prueba);
  const leerColor = (token: string) => { prueba.style.color = `var(${token})`; return getComputedStyle(prueba).color; };
  const colores = { fondo: leerColor("--mesa"), linea: leerColor("--mesa-linea"), guia: leerColor("--mesa-guia") };
  prueba.remove();
  return colores;
}

/** El robot dibujado: en 3D (cámara libre) o en plano (perfil sobre la plancha).
 *  La cámara se cambia con el evento eezybot:vista (lo usan el botón de centrar y la paleta ⌘K). */
export function Vista3D({ modo, onSin3D }: { modo: Modo; onSin3D?: () => void }) {
  const caja = React.useRef<HTMLDivElement>(null);
  const escena = React.useRef<Escena | null>(null);
  const sin3D = React.useRef(onSin3D);
  const [oscuro] = useTema();
  const estado = useBanco((e) => e.estado);
  const objetivo = useBanco((e) => e.objetivo);
  const limites = useBanco((e) => e.resumen?.articulaciones);

  React.useEffect(() => {
    if (!caja.current) return;
    try {
      escena.current = crearEscena(caja.current, () => sin3D.current?.());
      escena.current.tema(document.documentElement.classList.contains("dark"));
    } catch {
      sin3D.current?.();
    }
    const cambiarVista = (e: Event) => escena.current?.vista((e as CustomEvent<NombreVista>).detail);
    window.addEventListener("eezybot:vista", cambiarVista);
    return () => {
      window.removeEventListener("eezybot:vista", cambiarVista);
      escena.current?.destruir();
      escena.current = null;
    };
  }, []);

  // La mesa toma sus colores de los tokens de la página, así que se repinta al cambiar de tema.
  React.useEffect(() => {
    escena.current?.tema(oscuro);
    escena.current?.mesa(coloresMesa(caja.current!));
    const repintar = () => { escena.current?.encajar(); escena.current?.mesa(coloresMesa(caja.current!)); };
    window.addEventListener("eezybot:estilo", repintar);
    return () => window.removeEventListener("eezybot:estilo", repintar);
  }, [oscuro]);

  React.useEffect(() => {
    const lim = limites ?? leer().resumen?.articulaciones;
    if (!estado || !lim || !escena.current) return;
    escena.current.poner(estado.posiciones, { ...estado.posiciones, ...objetivo } as Pose, lim);
  }, [estado, objetivo, limites]);

  return (
    <div className="absolute inset-0">
      <div ref={caja} className={cn("absolute inset-0 cursor-grab active:cursor-grabbing", modo === "plano" && "invisible")}
        role="img" aria-label="Robot en 3D: arrastra para girar la cámara" />
      {modo === "plano" && <div data-zona="plano" className="absolute inset-0 grid place-items-center bg-(--mesa)"><VistaPlano /></div>}
    </div>
  );
}
