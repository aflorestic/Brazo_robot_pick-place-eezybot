// Panel «Pick & place automático» (agregado el 11 dic 2026, pedido de Alex): repite solo, hasta que se detenga,
//   bajar en A -> cerrar la pinza -> subir -> girar a B -> bajar -> abrir -> subir
// y luego al revés (de B a A), y así sucesivamente. Solo usa órdenes que ya existían (/api/mover y /api/gripper):
// no cambia nada del servidor ni del firmware. El PARO (o Esc) lo corta al instante; «Detener» lo corta al terminar
// el paso en curso. Si se sale de la página Control, también se detiene.
import { MapPin, Play, Repeat, Square } from "lucide-react";
import * as React from "react";
import { toast } from "sonner";

import { api, leer, libre, useBanco, type Pose, type Resumen } from "@/banco";
import { Ayuda, Boton, Segmento } from "@/componentes/comunes";
import { cn } from "@/lib/utils";

type PoseBrazo = Pick<Pose, "BASE" | "BRAZO" | "ANTEBRAZO">;
type Lugar = "A" | "B";
/** vaiven: de A a B y de vuelta de B a A. ida: siempre recoge en A, deja en B y vuelve vacío a A. */
type Modo = "vaiven" | "ida";

const CLAVE = "eezybot-pickplace";
const CLAVE_MODO = "eezybot-pickplace-modo";
const PAUSA_MS = 300;            // respiro entre un paso y el siguiente (que la pinza termine de cerrar, etc.)
const MAX_ESPERA_MS = 20000;     // si un movimiento tarda más, algo anda mal

/** Si nadie guardó A y B: 30° a cada lado de HOME de la base (sin salir de sus límites), con el brazo bajo. */
function porDefecto(r: Resumen | null): Record<Lugar, PoseBrazo> {
  const b = r?.articulaciones.BASE ?? { min: 0, max: 180, home: 90 };
  const abajo = { BRAZO: 125, ANTEBRAZO: 115 };
  return {
    A: { BASE: Math.max(b.min, b.home - 30), ...abajo },
    B: { BASE: Math.min(b.max, b.home + 30), ...abajo },
  };
}

/** Los puntos guardados, o null si nadie los fijó todavía. */
function cargarLugares(): Record<Lugar, PoseBrazo> | null {
  try {
    const d = JSON.parse(localStorage.getItem(CLAVE) || "null");
    if (d?.A && d?.B) return d;
  } catch { /* lo de siempre */ }
  return null;
}

class Detenido extends Error {}
const dormir = (ms: number) => new Promise((r) => setTimeout(r, ms));

/** Revisa límites y codo de una pose antes de mandarla. Devuelve el problema o null. */
function problema(r: Resumen, p: PoseBrazo, nombre: string): string | null {
  for (const art of ["BASE", "BRAZO", "ANTEBRAZO"] as const) {
    const { min, max } = r.articulaciones[art];
    if (p[art] < min || p[art] > max) return `${nombre}: ${art} en ${p[art]}° está fuera de ${min} a ${max}°`;
  }
  const suma = p.BRAZO + p.ANTEBRAZO;
  if (suma < r.codo.min || suma > r.codo.max)
    return `${nombre}: el codo choca (BRAZO + ANTEBRAZO = ${suma}, debe ir de ${r.codo.min} a ${r.codo.max})`;
  return null;
}

/** Espera a que el robot termine de moverse (y, si se da, a que llegue a esa pose). */
async function esperarQuieto(sigue: () => boolean, destino?: Partial<Pose>) {
  await dormir(250);   // que llegue al menos un STATUS nuevo
  const t0 = performance.now();
  while (performance.now() - t0 < MAX_ESPERA_MS) {
    if (!sigue()) throw new Detenido();
    const e = leer();
    if (!e.resumen?.conectado) throw new Detenido("Se desconectó el robot");
    if (e.estado?.detenido) throw new Detenido("PARO: servos sueltos");
    if (e.corrida || e.pid?.ensayo || e.pid?.barrido) throw new Detenido("Empezó otra tarea");
    const pos = e.estado?.posiciones;
    const llego = !destino || (pos && Object.entries(destino).every(([a, g]) => Math.abs(pos[a as keyof Pose] - (g as number)) <= 1));
    if (e.estado && !e.estado.moviendo && llego) return;
    await dormir(100);
  }
  throw new Error("El robot no terminó de moverse en 20 s");
}

export function PanelPickPlace() {
  const resumen = useBanco((e) => e.resumen);
  const puede = useBanco((e) => libre(e));
  const posiciones = useBanco((e) => e.estado?.posiciones);
  const [guardados, setGuardados] = React.useState(cargarLugares);
  const lugares = guardados ?? porDefecto(resumen);
  const [corriendo, setCorriendo] = React.useState(false);
  const [paso, setPaso] = React.useState<string | null>(null);
  const [ciclos, setCiclos] = React.useState(0);
  const [modo, setModoEstado] = React.useState<Modo>(() => (localStorage.getItem(CLAVE_MODO) === "ida" ? "ida" : "vaiven"));
  const setModo = (m: Modo) => { localStorage.setItem(CLAVE_MODO, m); setModoEstado(m); };
  const vivo = React.useRef(false);

  // Al salir de la página, se detiene.
  React.useEffect(() => () => { vivo.current = false; }, []);

  const guardar = (lugar: Lugar) => {
    if (!posiciones) return;
    const nuevo = { ...lugares, [lugar]: { BASE: posiciones.BASE, BRAZO: posiciones.BRAZO, ANTEBRAZO: posiciones.ANTEBRAZO } };
    setGuardados(nuevo);
    localStorage.setItem(CLAVE, JSON.stringify(nuevo));
    toast.success(`Punto ${lugar} guardado: base ${posiciones.BASE}°, brazo ${posiciones.BRAZO}°, antebrazo ${posiciones.ANTEBRAZO}°`);
  };

  const iniciar = async () => {
    if (!resumen || vivo.current) return;
    const home = resumen.articulaciones;
    const arriba = { BRAZO: home.BRAZO.home, ANTEBRAZO: home.ANTEBRAZO.home };   // subir = brazo y antebrazo en HOME
    const error = problema(resumen, lugares.A, "Punto A") ?? problema(resumen, lugares.B, "Punto B")
      ?? problema(resumen, { BASE: lugares.A.BASE, ...arriba }, "Altura de subida (HOME)");
    if (error) { toast.error(error); return; }

    vivo.current = true;
    setCorriendo(true);
    setCiclos(0);
    const sigue = () => vivo.current;
    const mover = async (texto: string, pose: Partial<Pose>) => {
      if (!sigue()) throw new Detenido();
      setPaso(texto);
      await api("/api/mover", { pose });
      await esperarQuieto(sigue, pose);
      await dormir(PAUSA_MS);
    };
    const pinza = async (texto: string, abrir: boolean) => {
      if (!sigue()) throw new Detenido();
      setPaso(texto);
      await api("/api/gripper", { abrir });
      await esperarQuieto(sigue);
      await dormir(PAUSA_MS);
    };

    try {
      let desde: Lugar = "A";
      await pinza("Abriendo la pinza", true);
      await mover(`Subiendo`, arriba);
      for (let n = 1; ; n++) {
        const hasta: Lugar = desde === "A" ? "B" : "A";
        const origen = lugares[desde], destino = lugares[hasta];
        await mover(`Ciclo ${n} · Yendo sobre ${desde}`, { BASE: origen.BASE, ...arriba });
        await mover(`Ciclo ${n} · Bajando en ${desde}`, origen);
        await pinza(`Ciclo ${n} · Recogiendo (cierra la pinza)`, false);
        await mover(`Ciclo ${n} · Subiendo con la pieza`, { BASE: origen.BASE, ...arriba });
        await mover(`Ciclo ${n} · Llevando a ${hasta}`, { BASE: destino.BASE, ...arriba });
        await mover(`Ciclo ${n} · Bajando en ${hasta}`, destino);
        await pinza(`Ciclo ${n} · Dejando (abre la pinza)`, true);
        await mover(`Ciclo ${n} · Subiendo`, { BASE: destino.BASE, ...arriba });
        setCiclos(n);
        if (modo === "vaiven") desde = hasta;   // la próxima vuelta la trae de regreso
        else await mover(`Ciclo ${n} · Volviendo vacío a A`, { BASE: lugares.A.BASE, ...arriba });
      }
    } catch (e) {
      if (leer().estado?.detenido) {
        toast.warning("Pick & place detenido por el PARO: servos sueltos");
      } else if (e instanceof Detenido) {
        if (e.message) toast.warning(`Pick & place detenido: ${e.message}`);
      } else {
        toast.error(`Pick & place detenido: ${(e as Error).message}`);
      }
    } finally {
      vivo.current = false;
      setCorriendo(false);
      setPaso(null);
    }
  };

  const detener = () => { vivo.current = false; setPaso("Deteniendo al terminar este paso…"); };
  const texto = (p: PoseBrazo) => `${p.BASE}° · ${p.BRAZO}° · ${p.ANTEBRAZO}°`;

  return (
    <section aria-label="Pick and place automático" data-zona="pickplace" className="hoja grid gap-3 p-5 lg:[@media(max-height:860px)]:gap-2 lg:[@media(max-height:860px)]:p-4">
      <header className="flex items-center justify-between gap-3">
        <Ayuda texto="Ida y vuelta: lleva la pieza de A a B y la trae de regreso de B a A. Solo A → B: siempre recoge en A, deja en B y vuelve vacío a A por la siguiente. Se repite hasta que lo detengas. Para fijar A o B, lleva el brazo abajo con los diales y toca el botón. Sube a la altura de HOME. El PARO (Esc) lo corta al instante.">
          <h2 tabIndex={0} className="inline-flex items-center gap-1.5 text-[15px] font-semibold"><Repeat className="size-4" />Pick & place automático</h2>
        </Ayuda>
        {(corriendo || ciclos > 0) && <span className="text-[13px] whitespace-nowrap text-muted-foreground">{ciclos} {ciclos === 1 ? "ciclo" : "ciclos"}</span>}
      </header>

      <Segmento etiqueta="Patrón" valor={modo} onCambio={setModo} disabled={corriendo}
        opciones={[
          { valor: "vaiven", nombre: "Ida y vuelta", ayuda: "A → B, luego B → A, y así sucesivamente" },
          { valor: "ida", nombre: "Solo A → B", ayuda: "Recoge en A, deja en B, vuelve vacío a A y repite" },
        ]} />

      <div className="grid grid-cols-2 gap-2">
        {(["A", "B"] as const).map((l) => (
          <Ayuda key={l} texto={`Guardar la pose de ahora como punto ${l} (${l === "A" ? "recoger" : "dejar"}), con la pinza abajo`}>
            <Boton className="h-auto flex-col items-start gap-0.5 py-2 text-left" disabled={corriendo || !posiciones} onClick={() => guardar(l)}>
              <span className="inline-flex items-center gap-1.5"><MapPin className="size-3.5" />Fijar {l} aquí</span>
              <span className="font-mono text-[12px] font-normal text-muted-foreground">{texto(lugares[l])}</span>
            </Boton>
          </Ayuda>
        ))}
      </div>

      <div className="flex min-h-10 items-center justify-between gap-3">
        <p aria-live="polite" className={cn("text-[13px] leading-snug", !paso && "text-muted-foreground")}>
          {paso ?? (puede ? "Base · brazo · antebrazo de cada punto" : "Conecta y reactiva el robot")}
        </p>
        {corriendo
          ? <Boton variante="peligro" className="shrink-0" onClick={detener}><Square className="size-4" />Detener</Boton>
          : <Boton variante="primario" className="shrink-0" disabled={!puede} onClick={() => void iniciar()}><Play className="size-4" />Iniciar</Boton>}
      </div>
    </section>
  );
}
