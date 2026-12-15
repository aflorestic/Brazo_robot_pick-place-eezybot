import { Activity, Bot, Command as IconoComando, ListChecks, LogOut, Moon, Ruler, Sun, Terminal } from "lucide-react";
import * as React from "react";

import { orden } from "@/banco";
import { Ayuda, BotonParo } from "@/componentes/comunes";
import type { Pagina } from "@/componentes/Paleta";
import { cn } from "@/lib/utils";

const PAGINAS: { id: Pagina; nombre: string; icono: typeof Bot }[] = [
  { id: "control", nombre: "Control", icono: Bot },
  { id: "pid", nombre: "PID", icono: Activity },
  { id: "pruebas", nombre: "Pruebas", icono: ListChecks },
  { id: "calibracion", nombre: "Calibración", icono: Ruler },
  { id: "consola", nombre: "Consola", icono: Terminal },
];

interface PropsMarco {
  pagina: Pagina;
  irA: (p: Pagina) => void;
  conectado: boolean;
  corrida: boolean;
  conexion: { texto: string; color: string };
  oscuro: boolean;
  setOscuro: (v: boolean) => void;
  abrirPaleta: () => void;
  children: React.ReactNode;
}

function Marca({ className = "size-9" }: { className?: string }) {
  return (
    <svg viewBox="0 0 32 32" className={className} aria-hidden="true">
      <rect width="32" height="32" style={{ rx: "var(--r-marca)" }} fill="var(--primary)" />
      <path d="M6 27h20M10 27v-4h12v4M16 23V15l8-6M24 9l3-2M24 9l2 3" fill="none" stroke="var(--primary-foreground)" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" />
      <circle cx="16" cy="15" r="2.4" fill="#f2d24b" /><circle cx="24" cy="9" r="2.1" fill="#f2d24b" />
    </svg>
  );
}

function Conexion({ p, className }: { p: PropsMarco; className?: string }) {
  return (
    <span title={p.conexion.texto} className={cn("inline-flex min-w-0 items-center gap-2 text-[13px] text-muted-foreground", className)}>
      <span className={cn("size-2 shrink-0 rounded-full", p.conexion.color)} /><span className="truncate">{p.conexion.texto}</span>
    </span>
  );
}

/** Buscar, tema y desconectar, en íconos con ayuda emergente. */
function Herramientas({ p, lado = "bottom", className }: { p: PropsMarco; lado?: "right" | "bottom"; className?: string }) {
  const items = [
    { nombre: "Buscar comando (⌘K)", icono: IconoComando, accion: p.abrirPaleta },
    { nombre: p.oscuro ? "Tema claro" : "Tema oscuro", icono: p.oscuro ? Sun : Moon, accion: () => p.setOscuro(!p.oscuro) },
    ...(p.conectado ? [{ nombre: "Desconectar", icono: LogOut, accion: () => void orden("/api/desconectar") }] : []),
  ];
  return (
    <div className={cn("flex items-center gap-[5px]", className)}>
      {items.map((i) => (
        <Ayuda key={i.nombre} texto={i.nombre} lado={lado}>
          <button onClick={i.accion} aria-label={i.nombre}
            className="tecla grid size-10 place-items-center">
            <i.icono className="size-[18px]" strokeWidth={1.8} />
          </button>
        </Ayuda>
      ))}
    </div>
  );
}

/** Armazón de la página, como el pupitre de un robot industrial: el menú en un riel a la izquierda (abajo en el celular)
 *  y el PARO siempre en su esquina. Deja en `--alto-pagina` el alto que le queda a la sección. */
export function Marco(p: PropsMarco) {
  return (
    <div className="p-(--hueco) pb-[calc(84px+var(--hueco))] [--alto-pagina:calc(var(--alto)-2*var(--hueco))] lg:grid lg:grid-cols-[104px_1fr] lg:gap-(--hueco) lg:pb-(--hueco)">
      <h1 className="sr-only">{p.conectado ? PAGINAS.find((x) => x.id === p.pagina)!.nombre : "Banco EEZYbot"}</h1>
      <div data-zona="cabecera" className="hoja mb-(--hueco) flex items-center gap-3 p-2 pl-3 lg:hidden">
        <Marca /><Conexion p={p} /><Herramientas p={p} className="ml-auto" />
      </div>

      <aside data-zona="riel" className="hoja fixed inset-x-0 bottom-(--barra,0px) z-20 flex h-[76px] items-stretch lg:sticky lg:top-(--hueco) lg:h-(--alto-pagina) lg:flex-col">
        <div className="hidden flex-col items-center gap-1.5 px-2 py-4 lg:flex">
          <Marca className="size-11" /><Conexion p={p} className="max-w-full gap-1.5 text-[12px]" />
        </div>
        <nav aria-label="Secciones" className="grid flex-1 grid-cols-5 gap-[3px] px-1 py-1.5 lg:flex-none lg:grid-cols-1 lg:gap-[5px] lg:px-1.5">
          {PAGINAS.map((x) => {
            const aqui = p.conectado && p.pagina === x.id;
            return (
              <button key={x.id} onClick={() => p.irA(x.id)} disabled={!p.conectado} aria-current={aqui ? "page" : undefined}
                className="tecla flex flex-col items-center justify-center gap-1 text-[11px] font-medium disabled:pointer-events-none disabled:opacity-40 lg:h-[66px] lg:text-[13px]">
                <x.icono className="size-[22px] shrink-0" strokeWidth={1.8} />
                <span>{x.nombre}</span>
                {x.id === "pruebas" && p.corrida && (
                  <span role="img" aria-label="en curso" className="absolute top-1.5 right-1.5 size-2 rounded-full bg-[#f2b90f] [animation:latido_1.2s_ease-in-out_infinite]" />
                )}
              </button>
            );
          })}
        </nav>
        <Herramientas p={p} lado="right" className="mt-auto hidden flex-col pb-2 lg:flex" />
        <BotonParo className="w-[88px] lg:h-[104px] lg:w-full" />
      </aside>
      <main className="min-w-0">{p.children}</main>
    </div>
  );
}
