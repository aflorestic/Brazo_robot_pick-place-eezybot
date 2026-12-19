// Piezas reutilizadas en todas las páginas: hojas, botones, segmentos, ayudas y la parada de emergencia.
import * as Tooltip from "@radix-ui/react-tooltip";
import { motion } from "motion/react";
import * as React from "react";

import { parar, useBanco } from "@/banco";
import { cn } from "@/lib/utils";

/** Hoja con título, la superficie base de todas las páginas. */
export function Tarjeta({ titulo, accion, className, children }: {
  titulo?: React.ReactNode; accion?: React.ReactNode; className?: string; children: React.ReactNode;
}) {
  return (
    <section data-zona="tarjeta" className={cn("hoja rounded-panel text-card-foreground", className)}>
      {(titulo || accion) && (
        <header className="flex min-h-12 items-center justify-between gap-3 px-6 pt-5">
          {titulo && <h2 className="text-[15px] font-semibold">{titulo}</h2>}
          {accion}
        </header>
      )}
      {children}
    </section>
  );
}

type Variante = "normal" | "primario" | "peligro";
export function Boton({ variante = "normal", className, ...props }: React.ComponentProps<"button"> & { variante?: Variante }) {
  return (
    <button
      data-variante={variante}
      className={cn(
        "tecla inline-flex h-10 items-center justify-center gap-2 px-4 text-[14px] font-medium",
        "disabled:pointer-events-none disabled:opacity-40 aria-busy:cursor-progress aria-busy:opacity-70",
        className,
      )}
      {...props}
    />
  );
}

/** Botón que muestra "ocupado" mientras corre la acción. */
export function BotonAccion({ accion, children, ...props }: Omit<React.ComponentProps<typeof Boton>, "onClick"> & { accion: () => Promise<unknown> }) {
  const [ocupado, setOcupado] = React.useState(false);
  return (
    <Boton
      aria-busy={ocupado || undefined}
      onClick={async () => {
        setOcupado(true);
        try { await accion(); } finally { setOcupado(false); }
      }}
      {...props}
    >
      {children}
    </Boton>
  );
}

/** Ayuda emergente: lo que antes era un párrafo fijo, ahora aparece solo al pasar el mouse. */
export function Ayuda({ texto, children, lado = "top" }: { texto: React.ReactNode; children: React.ReactElement; lado?: "top" | "bottom" | "left" | "right" }) {
  return (
    <Tooltip.Root delayDuration={250}>
      <Tooltip.Trigger asChild>{children}</Tooltip.Trigger>
      <Tooltip.Portal>
        <Tooltip.Content side={lado} sideOffset={8} data-zona="ayuda"
          className="hoja campo z-50 max-w-64 rounded-campo px-3.5 py-2 text-[13px] leading-snug text-foreground">
          {texto}
        </Tooltip.Content>
      </Tooltip.Portal>
    </Tooltip.Root>
  );
}
export const ProveedorAyudas = Tooltip.Provider;

/** Fila de teclas para elegir una opción: la elegida se queda hundida. */
export function Segmento<T extends string>({ opciones, valor, onCambio, etiqueta, className, disabled }: {
  opciones: { valor: T; nombre: React.ReactNode; ayuda?: string }[]; valor: T; onCambio: (v: T) => void;
  etiqueta: string; className?: string; disabled?: boolean;
}) {
  return (
    <div role="radiogroup" aria-label={etiqueta} data-zona="segmento" className={cn("flex gap-[3px]", disabled && "pointer-events-none opacity-45", className)}>
      {opciones.map((o) => {
        const boton = (
          <button key={o.valor} role="radio" aria-checked={o.valor === valor} onClick={() => onCambio(o.valor)}
            className="tecla inline-flex h-10 flex-1 items-center justify-center px-2.5 text-[13px] font-medium whitespace-nowrap">
            {o.nombre}
          </button>
        );
        return o.ayuda ? <Ayuda key={o.valor} texto={o.ayuda}>{boton}</Ayuda> : boton;
      })}
    </div>
  );
}

export function Interruptor({ marcado, onCambio, etiqueta, disabled }: {
  marcado: boolean; onCambio: (v: boolean) => void; etiqueta: string; disabled?: boolean;
}) {
  return (
    <label className={cn("inline-flex cursor-pointer items-center gap-3 text-[14px]", disabled && "pointer-events-none opacity-45")}>
      <button
        type="button" role="switch" aria-checked={marcado} disabled={disabled} onClick={() => onCambio(!marcado)}
        className={cn("relative h-[26px] w-[44px] rounded-tecla shadow-[0_0_0_1px_var(--foreground)] transition-colors duration-200",
          marcado ? "bg-primary" : "bg-(--tecla-lado)")}
      >
        <motion.span layout transition={{ type: "spring", stiffness: 500, damping: 32 }}
          className={cn("absolute top-[3px] size-5 rounded-[5px] bg-(--tecla) shadow-[0_0_0_1px_var(--foreground)]", marcado ? "right-[3px]" : "left-[3px]")} />
      </button>
      {etiqueta}
    </label>
  );
}

export function useTema() {
  const [oscuro, setOscuro] = React.useState(() => document.documentElement.classList.contains("dark"));
  const cambiar = React.useCallback((v: boolean) => {
    document.documentElement.classList.toggle("dark", v);
    localStorage.setItem("eezybot-tema", v ? "oscuro" : "claro");
    setOscuro(v);
    window.dispatchEvent(new CustomEvent("eezybot:tema", { detail: v }));
  }, []);
  React.useEffect(() => {
    const oir = (e: Event) => setOscuro((e as CustomEvent<boolean>).detail);
    window.addEventListener("eezybot:tema", oir);
    return () => window.removeEventListener("eezybot:tema", oir);
  }, []);
  return [oscuro, cambiar] as const;
}

/** Parada de emergencia, también con la tecla Esc. Tocarla siempre detiene, nunca reactiva: en un apuro se toca varias veces.
 *  Es la única tecla roja y lleva impreso su atajo. Referencia: 21st.dev, Tactile 3D Button (Bidyut) y Chrome Keycap (Syed). */
export function BotonParo({ className }: { className?: string }) {
  const conectado = useBanco((e) => !!e.resumen?.conectado);
  return (
    <Ayuda texto="Parada de emergencia: suelta todos los servos. Tecla Esc." lado="top">
      <button onClick={parar} disabled={!conectado} aria-label="Parada de emergencia" data-zona="paro"
        className={cn("group grid touch-manipulation select-none focus-visible:outline-3 focus-visible:outline-foreground disabled:opacity-40 disabled:grayscale", className)}>
        <span className="m-1.5 grid rounded-aviso bg-paro-lado p-[3px_5px_10px] shadow-[0_0_0_1.5px_var(--foreground)] transition-[padding] duration-75 group-active:pt-[9px] group-active:pb-1 lg:m-2">
          <span className="grid content-between rounded-[6px] bg-paro p-[5px_7px] text-left text-white shadow-[inset_0_0_0_1px_var(--paro-filo)] lg:p-[7px_9px]">
            <span className="text-[11px] leading-none font-medium lg:text-[12px]">esc</span>
            <span className="text-[17px] leading-none font-bold lg:text-[21px]">Paro</span>
          </span>
        </span>
      </button>
    </Ayuda>
  );
}

export function Insignia({ tono, children }: { tono: "ok" | "falla" | "alerta" | "neutro" | "activo"; children: React.ReactNode }) {
  return (
    <span className={cn(
      "inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-[11px] font-semibold tracking-wide whitespace-nowrap",
      tono === "ok" && "bg-ok/14 text-ok",
      tono === "falla" && "bg-falla/14 text-falla",
      tono === "alerta" && "bg-alerta/16 text-alerta",
      tono === "neutro" && "bg-muted text-muted-foreground",
      tono === "activo" && "bg-primary text-primary-foreground",
    )}>
      {children}
    </span>
  );
}
