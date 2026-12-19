// Taller de diseño: se abre con ?taller en la dirección y deja probar, sobre la página de verdad, las opciones
// de la parte que se está eligiendo. No toca el robot ni guarda nada en el proyecto.
// Ahora no hay ninguna parte en prueba: la última, la 9 (dónde se ven los sensores), quedó elegida el 9 dic 2026.
// Para una parte nueva: sus opciones van en una carpeta propia dentro de taller/, y cada una se muestra con un
// radiogroup (letras para elegir con el teclado y la elegida guardada en localStorage). Si un panel nuevo no existe
// en la página, se deja ahí una ranura vacía (<div data-zona="ranura-…" className="contents" />) y el taller dibuja
// en ella con createPortal. El taller se monta en otra raíz de React: por eso va envuelto en ProveedorAyudas.
import { ChevronDown, Moon, Paintbrush, Sun } from "lucide-react";
import * as React from "react";

import { ProveedorAyudas, useTema } from "@/componentes/comunes";
import "./estilos.css";

const PARTE = { nombre: "Taller", detalle: "Sin opciones en prueba ahora" };

export function Taller() {
  const [oscuro, setOscuro] = useTema();
  const [abierto, setAbierto] = React.useState(true);

  React.useEffect(() => {
    const raiz = document.documentElement;
    if (abierto) raiz.dataset.barra = ""; else delete raiz.dataset.barra;
    return () => { delete raiz.dataset.barra; };
  }, [abierto]);

  const boton = "flex h-10 shrink-0 items-center gap-2 rounded-[6px] px-3 whitespace-nowrap transition-colors hover:bg-white/12";
  if (!abierto) return (
    <button onClick={() => setAbierto(true)} style={{ fontFamily: "system-ui, sans-serif" }}
      className="fixed top-1/2 left-0 z-[60] flex h-10 items-center gap-2 rounded-[8px] bg-black px-3.5 text-[13px] font-medium text-white">
      <Paintbrush className="size-4" /> Taller
    </button>
  );
  return (
    <aside aria-label="Taller de diseño" style={{ fontFamily: "system-ui, sans-serif" }}
      className="fixed inset-x-0 bottom-0 z-[60] flex h-14 items-center gap-4 overflow-x-auto bg-black px-4 text-[13px] text-white">
      <span className="shrink-0 leading-tight">
        <b className="block font-semibold">{PARTE.nombre}</b>
        <span className="text-white/65">{PARTE.detalle}</span>
      </span>
      <button onClick={() => setOscuro(!oscuro)} className={`${boton} ml-auto`}>
        {oscuro ? <Sun className="size-4" /> : <Moon className="size-4" />}{oscuro ? "Ver en claro" : "Ver en oscuro"}
      </button>
      <button onClick={() => setAbierto(false)} aria-label="Ocultar el taller" className={boton}><ChevronDown className="size-4" /></button>
    </aside>
  );
}

/** Se monta aparte de la aplicación, para poder quitarlo sin tocar nada más. */
export async function abrirTaller() {
  const { createRoot } = await import("react-dom/client");
  const caja = document.createElement("div");
  document.body.append(caja);
  createRoot(caja).render(<ProveedorAyudas><Taller /></ProveedorAyudas>);
}
