import { Command } from "cmdk";
import { Activity, Box, Hand, House, ListChecks, LogOut, Moon, OctagonX, Play, Power, Ruler, Search, Sun, Terminal, Bot } from "lucide-react";
import * as React from "react";

import { leer, orden, parar, seguir, useBanco } from "@/banco";
import { useTema } from "@/componentes/comunes";

export type Pagina = "control" | "pid" | "pruebas" | "calibracion" | "consola";

/** Paleta de comandos ⌘K / Ctrl+K: escribe lo que quieres hacer y Enter. */
export function Paleta({ abierta, setAbierta, irA }: { abierta: boolean; setAbierta: (v: boolean) => void; irA: (p: Pagina) => void }) {
  const [oscuro, setOscuro] = useTema();
  const conectado = useBanco((e) => !!e.resumen?.conectado);

  React.useEffect(() => {
    const tecla = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") { e.preventDefault(); setAbierta(!abierta); }
    };
    window.addEventListener("keydown", tecla);
    return () => window.removeEventListener("keydown", tecla);
  }, [abierta, setAbierta]);

  // Abierta, oscurece el riel (vidrio.css). Va en <html> y no con :has(): así una línea nueva en la Consola no hace recalcular toda la página.
  React.useEffect(() => {
    const raiz = document.documentElement;
    if (abierta) raiz.dataset.paleta = ""; else delete raiz.dataset.paleta;
    return () => { delete raiz.dataset.paleta; };
  }, [abierta]);

  const hacer = (f: () => unknown) => () => { setAbierta(false); void f(); };
  const vista = (v: string) => hacer(() => { irA("control"); setTimeout(() => window.dispatchEvent(new CustomEvent("eezybot:vista", { detail: v })), 60); });
  const cambiarPinza = () => {
    const e = leer(), l = e.resumen?.articulaciones.GRIPPER;
    if (l) seguir({ GRIPPER: (e.estado?.posiciones.GRIPPER ?? 0) > (l.min + l.max) / 2 ? l.min : l.max });
  };

  if (!abierta) return null;
  const Item = ({ icono: Icono, children, onSelect, atajo, disabled }: {
    icono: typeof Bot; children: React.ReactNode; onSelect: () => void; atajo?: string; disabled?: boolean;
  }) => (
    <Command.Item disabled={disabled} onSelect={onSelect}
      className="flex cursor-pointer items-center gap-3 rounded-campo px-3.5 py-2.5 text-[14px] data-[disabled=true]:pointer-events-none data-[disabled=true]:opacity-40 data-[selected=true]:bg-muted">
      <Icono className="size-4 text-muted-foreground" />{children}
      {atajo && <kbd className="ml-auto rounded border bg-muted px-1.5 py-0.5 font-mono text-[11px] text-muted-foreground">{atajo}</kbd>}
    </Command.Item>
  );
  const grupo = "[&_[cmdk-group-heading]]:px-3 [&_[cmdk-group-heading]]:pt-3 [&_[cmdk-group-heading]]:pb-1 [&_[cmdk-group-heading]]:text-xs [&_[cmdk-group-heading]]:font-semibold [&_[cmdk-group-heading]]:text-muted-foreground";

  return (
    <div data-zona="velo" className="fixed inset-0 z-50 grid place-items-start justify-center bg-black/20 px-4 pt-[14vh] backdrop-blur-[3px]" onMouseDown={() => setAbierta(false)}>
      <Command label="Paleta de comandos" loop onMouseDown={(e) => e.stopPropagation()}
        onKeyDown={(e) => { if (e.key === "Escape") { e.stopPropagation(); setAbierta(false); } }}
        data-zona="paleta" className="hoja w-full max-w-[560px] overflow-hidden rounded-panel text-card-foreground">
        <div className="flex items-center gap-3 border-b px-4">
          <Search className="size-4 text-muted-foreground" />
          <Command.Input autoFocus placeholder="¿Qué quieres hacer? (abrir gripper, home, vista lateral…)" className="h-12 flex-1 bg-transparent text-[15px] outline-none placeholder:text-muted-foreground" />
        </div>
        <Command.List className="max-h-[380px] overflow-auto p-1.5">
          <Command.Empty className="px-3 py-6 text-center text-sm text-muted-foreground">No encontré ese comando.</Command.Empty>
          <Command.Group heading="Robot" className={grupo}>
            <Item icono={OctagonX} onSelect={hacer(parar)} atajo="Esc" disabled={!conectado}>Parada de emergencia</Item>
            <Item icono={Power} onSelect={hacer(() => orden("/api/habilitar"))} disabled={!conectado}>Reactivar después de PARO</Item>
            <Item icono={House} onSelect={hacer(() => orden("/api/home"))} disabled={!conectado}>Ir a home</Item>
            <Item icono={Hand} onSelect={hacer(cambiarPinza)} disabled={!conectado}>Abrir / cerrar gripper</Item>
            <Item icono={Play} onSelect={hacer(() => { irA("pruebas"); return orden("/api/pruebas/ejecutar", { ids: ["conexion", "limites", "watchdog", "parada"], automatico: true, opciones: {} }); })} disabled={!conectado}>
              Prueba rápida de seguridad (automática)
            </Item>
            <Item icono={LogOut} onSelect={hacer(() => orden("/api/desconectar"))} disabled={!conectado}>Desconectar</Item>
          </Command.Group>
          <Command.Group heading="Cámara 3D" className={grupo}>
            <Item icono={Box} onSelect={vista("3/4")}>Vista 3/4</Item>
            <Item icono={Box} onSelect={vista("frente")}>Vista de frente</Item>
            <Item icono={Box} onSelect={vista("lado")}>Vista lateral</Item>
            <Item icono={Box} onSelect={vista("arriba")}>Vista desde arriba</Item>
            <Item icono={Ruler} onSelect={hacer(() => { irA("control"); setTimeout(() => window.dispatchEvent(new Event("eezybot:plano")), 60); })}>Vista plana (perfil en la plancha)</Item>
          </Command.Group>
          <Command.Group heading="Ir a" className={grupo}>
            <Item icono={Bot} onSelect={hacer(() => irA("control"))}>Control</Item>
            <Item icono={Activity} onSelect={hacer(() => irA("pid"))}>PID</Item>
            <Item icono={ListChecks} onSelect={hacer(() => irA("pruebas"))}>Pruebas</Item>
            <Item icono={Ruler} onSelect={hacer(() => irA("calibracion"))}>Calibración</Item>
            <Item icono={Terminal} onSelect={hacer(() => irA("consola"))}>Consola</Item>
            <Item icono={oscuro ? Sun : Moon} onSelect={hacer(() => setOscuro(!oscuro))}>{oscuro ? "Tema claro" : "Tema oscuro"}</Item>
          </Command.Group>
        </Command.List>
      </Command>
    </div>
  );
}
