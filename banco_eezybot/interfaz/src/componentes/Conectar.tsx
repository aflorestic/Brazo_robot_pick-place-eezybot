// La pantalla sin robot, «Testigo» (parte 6 del rediseño, elegida el 5 dic 2026). Contesta una sola pregunta, «¿la compu ve
// el Arduino?», con una luz testigo de cristal en el centro, como la luz piloto de una fuente de laboratorio. Mientras no lo
// ve, vigila el USB sola cada 3 s, así que basta con enchufar el cable. Hay una sola tecla grande, que cambia según el estado,
// y la lista de puertos queda detrás de «Otro puerto…». El simulador va aparte, en su placa chica, siempre a mano.
// Aquí solo se dibuja: buscar, elegir y conectar están en conexion.ts. La luz se arma en vidrio.css (sección 4b) con los
// colores --testigo-* de index.css.
//
// Ideas tomadas (sin copiar código):
//   - arduino-cli `board list --watch`: vuelve a mirar los puertos solo, sin que nadie apriete nada.
//   - AirPods (Apple): se acerca el aparato y la pantalla reacciona; si no, hay un camino a mano («Otro puerto…»).
//   - RobotStudio, «One Click Connect» (ABB): una tecla para el caso común; el caso a mano, aparte.
//   - Connection State de 21st.dev (Pasta UI, MIT): la cuenta hasta el próximo intento y «Retry now» («Buscar ya»).
//   - MCP Server Status de 21st.dev (mayurrawte, MIT): conectado, conectando, desconectado y error, que aquí son la luz.
//   - Empty 8 de 21st.dev (Bundui, MIT): ícono, título, descripción y tecla para reintentar.
//   - esp-web-tools, no-port-picked-dialog (Apache-2.0): lo que se revisa con las manos (cable de datos, la lucecita,
//     el driver CH340, el grupo dialout en Linux).
import { Cable, ChevronDown, FlaskConical, Lightbulb, Plug, RefreshCw, RotateCcw, TriangleAlert, Usb } from "lucide-react";
import * as React from "react";

import { Ayuda, Boton, BotonAccion } from "@/componentes/comunes";
import { useConexion, type Puerto } from "@/componentes/conexion";
import { cn } from "@/lib/utils";

const ESPERA = 3;             // segundos entre búsquedas
const BUSQUEDAS_AYUDA = 3;    // unos 10 s sin encontrar nada: la ayuda sube de importancia

type Estado = "buscando" | "sin" | "con" | "mano" | "conectando" | "error";
type Modo = "serie" | "sim";

/** «/dev/cu.usbmodem14101» → «usbmodem14101». La ruta completa va en `title`. */
const rutaCorta = (d: string) => d.replace(/^\/dev\/(?:cu\.|tty\.)?/, "");
/** Lo que dice el sistema que es (si lo sabe) o, si no, la ruta corta. */
const nombreDe = (p: Puerto) => (p.descripcion && p.descripcion !== "n/a" ? p.descripcion : rutaCorta(p.dispositivo));

const REVISAR = [
  {
    icono: Cable, texto: "Cable de datos, no de carga",
    ayuda: "Muchos cables USB solo cargan: prueba con otro. En Windows, los clones de Arduino (chip CH340) necesitan el driver de WCH. En Linux, tu usuario tiene que estar en el grupo dialout.",
  },
  { icono: Lightbulb, texto: "Luz ON del Arduino encendida", ayuda: "Esa lucecita dice que la placa recibe corriente. Si está apagada, el cable o el puerto no le dan energía." },
  { icono: Usb, texto: "Prueba otro puerto USB", ayuda: "Directo en la computadora, sin hub ni alargador." },
];

const suscribirVisibilidad = (avisar: () => void) => {
  document.addEventListener("visibilitychange", avisar);
  return () => document.removeEventListener("visibilitychange", avisar);
};
/** Si la pestaña se ve: con la pestaña escondida no se vigila. */
const usePestanaVisible = () => React.useSyncExternalStore(suscribirVisibilidad, () => document.visibilityState === "visible");

/** La luz testigo, armada como los relojes: aro pulido, cristal, el brillo fijo arriba y, adentro, el disco de luz. */
function Luz({ estado, vigila, palabra }: { estado: Estado; vigila: boolean; palabra: string }) {
  const dibujo = estado === "con" || estado === "conectando" ? "encendida" : estado === "mano" ? "medias" : estado === "error" ? "alerta" : "apagada";
  return (
    <div role="img" aria-label={palabra} className="testigo" data-luz={dibujo}
      data-late={estado === "conectando" ? "rapido" : estado === "sin" && vigila ? "lento" : undefined}>
      <span className="testigo-disco">
        <span className="testigo-destello" />
        {estado === "sin" && <span className="testigo-brasa" />}
        {estado === "error" && <TriangleAlert className="testigo-icono" strokeWidth={2.2} aria-hidden="true" />}
      </span>
      {estado === "buscando" && <span className="testigo-anillo" />}
    </div>
  );
}

export function Conectar() {
  const c = useConexion();
  const [aMano, setAMano] = React.useState(false);              // la persona eligió un puerto en «Otro puerto…»
  const puertoMano = React.useRef("");                          // cuál: si una búsqueda sola lo pisa, se devuelve
  const [abierta, setAbierta] = React.useState(false);          // la lista de puertos
  const [conectando, setConectando] = React.useState(false);
  const [teclaConectando, setTeclaConectando] = React.useState("Conectar");
  // Con qué y a qué puerto se intentó conectar la última vez: el error vale solo para ese intento (si después se elige
  // otro puerto, ya no). Se anota al apretar, no cuando llega el texto, porque dos fallas seguidas pueden decir lo mismo.
  const [intento, setIntento] = React.useState<{ modo: Modo; puerto: string }>(() => ({ modo: "serie", puerto: c.puerto }));
  const [busquedas, setBusquedas] = React.useState(0);          // búsquedas solas sin encontrar nada
  const [cuenta, setCuenta] = React.useState(ESPERA);
  const [sola, setSola] = React.useState(false);                // la búsqueda en curso la lanzó la vigilancia
  const visible = usePestanaVisible();
  const idLista = React.useId();
  const otro = React.useRef<HTMLButtonElement>(null);
  const filas = React.useRef<(HTMLButtonElement | null)[]>([]);

  const errorSerie = c.error && intento.modo === "serie" && intento.puerto === c.puerto ? c.error : "";
  const errorSim = c.error && intento.modo === "sim" ? c.error : "";

  React.useEffect(() => { if (c.sugerido) setBusquedas(0); }, [c.sugerido]);

  const primera = c.buscando && !c.nota;
  const buscandoAVista = c.buscando && !sola;   // las búsquedas solas no hacen parpadear «Buscando…»
  const estado: Estado = conectando ? "conectando" : errorSerie ? "error" : buscandoAVista ? "buscando"
    : c.puerto && c.puerto !== c.sugerido ? "mano" : c.puerto ? "con" : "sin";

  // La vigilancia: cada 3 s vuelve a mirar el USB, como `arduino-cli board list --watch`. Se para mientras la luz muestra
  // un error; uno que ya no se ve (el del simulador, o el de un puerto que dejó de estar elegido) no la deja en pausa.
  const vigila = !c.sugerido && !aMano && !abierta && !conectando && !errorSerie && visible && !buscandoAVista;
  const buscarSola = React.useEffectEvent(() => {
    if (sola || c.buscando) return;
    setSola(true);
    const { buscar, elegir: elegirPuerto } = c;
    void buscar().finally(() => {
      setSola(false);
      setBusquedas((n) => n + 1);
      // Si mientras buscaba se eligió un puerto a mano, la búsqueda no lo pisa (c.buscar vuelve a poner el sugerido)
      if (puertoMano.current) elegirPuerto(puertoMano.current);
    });
  });
  React.useEffect(() => {
    if (!vigila) return;
    let quedan = ESPERA;
    const id = window.setInterval(() => {
      quedan = quedan > 1 ? quedan - 1 : ESPERA;
      setCuenta(quedan);
      if (quedan === ESPERA) buscarSola();
    }, 1000);
    return () => { window.clearInterval(id); setCuenta(ESPERA); };
  }, [vigila]);

  const ayudaFuerte = busquedas >= BUSQUEDAS_AYUDA && !c.sugerido;

  const buscarAMano = async () => {
    setSola(false);    // si había una búsqueda sola en curso, ahora sí se ve «Buscando…»
    setAMano(false);   // buscar vuelve a poner el puerto sugerido: lo elegido a mano ya no vale
    puertoMano.current = "";
    await c.buscar();
  };
  // Una sola conexión a la vez: apretar otra vez mientras conecta espera la misma (el servidor suelta lo que haya antes de conectar).
  const enCurso = React.useRef<Promise<void> | null>(null);
  const conectarSerie = (tecla: string) => () => {
    if (enCurso.current) return enCurso.current;
    setIntento({ modo: "serie", puerto: c.puerto });
    setTeclaConectando(tecla);
    setConectando(true);
    setAbierta(false);
    const promesa = (async () => {
      try { await c.conectar("serie"); } finally { enCurso.current = null; setConectando(false); }
    })();
    enCurso.current = promesa;
    return promesa;
  };
  const usarSimulador = async () => {
    setIntento({ modo: "sim", puerto: c.puerto });
    await c.conectar("sim");
  };

  const elegir = (dispositivo: string) => { c.elegir(dispositivo); puertoMano.current = dispositivo; setAMano(true); };
  /** En la lista, las flechas mueven la elección (sin cerrarla); Intro, Espacio o un toque la confirman y la cierran. */
  const moverEleccion = (e: React.KeyboardEvent, i: number) => {
    const n = c.puertos.length;
    const saltos: Partial<Record<string, number>> = { ArrowDown: i + 1, ArrowRight: i + 1, ArrowUp: i - 1 + n, ArrowLeft: i - 1 + n, Home: 0, End: n - 1 };
    const j = saltos[e.key];
    if (j === undefined || !n) return;
    e.preventDefault();
    elegir(c.puertos[j % n].dispositivo);
    filas.current[j % n]?.focus();
  };

  const actual = c.puertos.find((p) => p.dispositivo === c.puerto);
  const nombreActual = actual ? nombreDe(actual) : rutaCorta(c.puerto);
  const palabra = {
    buscando: "Buscando…", sin: "Enchufa el Arduino", con: nombreActual, mano: nombreActual,
    conectando: "Conectando…", error: "No se pudo conectar",
  }[estado];
  // Si el servidor no responde, la nota lo dice (y la vigilancia sigue: cuando vuelva, se ve solo).
  const notaRara = estado === "sin" && !!c.nota && !c.nota.startsWith("No veo") && !c.nota.startsWith("Encontrado") ? c.nota : "";

  const tecla = estado === "error" ? { texto: "Reintentar", icono: RotateCcw, accion: conectarSerie("Reintentar") }
    : estado === "conectando" ? { texto: teclaConectando, icono: teclaConectando === "Reintentar" ? RotateCcw : Plug, accion: conectarSerie(teclaConectando) }
    : !c.puerto ? { texto: "Buscar ya", icono: RefreshCw, accion: buscarAMano }
    : { texto: "Conectar", icono: Plug, accion: conectarSerie("Conectar") };
  const teclaApagada = estado === "buscando" && (primera || !!c.puerto);
  const revisar = ayudaFuerte && !c.puerto && (estado === "sin" || estado === "buscando");

  return (
    <div data-zona="conectar" className="relative isolate min-h-(--alto-pagina)">
      <div className="testigo-mesa flex flex-col gap-(--hueco) lg:grid lg:grid-cols-[minmax(0,1fr)_440px_minmax(200px,1fr)] lg:items-start">
        {/* La placa de la luz: lo único que importa al llegar */}
        <section aria-label="Conexión con el Arduino" data-zona="tarjeta" data-estado={estado}
          className="hoja mx-auto flex w-full max-w-[520px] flex-col items-center px-5 py-7 text-center text-card-foreground lg:col-start-2 lg:mx-0 lg:w-[440px] lg:p-8">
          <Luz estado={estado} vigila={vigila} palabra={palabra} />

          <p aria-live="polite" title={estado === "con" || estado === "mano" ? c.puerto : undefined}
            className="mt-4 max-w-full text-[24px] leading-[1.15] font-semibold tracking-[-0.02em] [overflow-wrap:anywhere] lg:mt-[18px] lg:text-[28px]">
            {palabra}
          </p>

          {estado === "error" ? (
            <div role="alert" className="mt-2 grid max-w-[340px] gap-1 text-[13px] leading-snug text-falla">
              <p className="[overflow-wrap:anywhere]">{errorSerie}</p>
              {/ocupado/i.test(errorSerie) && (
                <Ayuda texto="El puerto es de un solo programa a la vez: cierra el Monitor Serie del Arduino IDE, o el programa que lo esté usando, y reintenta.">
                  <span tabIndex={0} className="justify-self-center font-semibold underline decoration-dotted underline-offset-[3px]">Cierra el Monitor Serie.</span>
                </Ayuda>
              )}
            </div>
          ) : notaRara ? (
            <p className="mt-1 max-w-full text-[13.5px] leading-snug text-muted-foreground">{notaRara}</p>
          ) : estado === "sin" && vigila ? (
            <>
              <p aria-hidden="true" className="mt-1 text-[13.5px] text-muted-foreground tabular-nums">Busco otra vez en {cuenta} s</p>
              <span className="sr-only">Vigilo el USB cada {ESPERA} segundos.</span>
            </>
          ) : (
            <p title={estado === "con" || estado === "conectando" ? c.puerto : undefined}
              className="mt-1 max-w-full truncate text-[13.5px] text-muted-foreground">
              {{ buscando: "Revisando el USB", sin: "Búsqueda en pausa", con: rutaCorta(c.puerto), mano: "elegido a mano", conectando: rutaCorta(c.puerto), error: "" }[estado]}
            </p>
          )}

          <BotonAccion variante="primario" accion={tecla.accion} disabled={teclaApagada}
            className="mt-5 h-12 w-full text-[15px] lg:mt-[22px] lg:max-w-[280px]">
            <tecla.icono className="size-[18px]" strokeWidth={2} /> {tecla.texto}
          </BotonAccion>

          {revisar && (
            <ul aria-label="Qué revisar" className="mt-4 grid w-full gap-0.5 text-left text-[13.5px] lg:max-w-[280px]">
              {REVISAR.map((r) => (
                <li key={r.texto}>
                  <Ayuda texto={r.ayuda} lado="right">
                    <span tabIndex={0} className="flex cursor-default items-center gap-2.5 rounded-control px-2 py-1.5">
                      <r.icono className="size-4 shrink-0 text-muted-foreground" strokeWidth={1.8} aria-hidden="true" />{r.texto}
                    </span>
                  </Ayuda>
                </li>
              ))}
            </ul>
          )}

          <div className="mt-3 flex justify-center gap-2">
            <Boton ref={otro} aria-expanded={abierta} aria-controls={abierta ? idLista : undefined} onClick={() => setAbierta(!abierta)}
              className={cn(ayudaFuerte ? "h-10" : "h-9 px-3.5 text-[13px] text-muted-foreground")}>
              Otro puerto…
              <ChevronDown className={cn("size-4 transition-transform duration-150", abierta && "rotate-180")} aria-hidden="true" />
            </Boton>
          </div>

          {abierta && (
            <div id={idLista} className="mt-3 grid w-full gap-2">
              {c.puertos.length ? (
                <div role="radiogroup" aria-label="Puerto serie" className="grid max-h-[212px] gap-1.5 overflow-y-auto p-1.5 text-left">
                  {c.puertos.map((p, i) => {
                    const elegido = p.dispositivo === c.puerto;
                    const ruta = rutaCorta(p.dispositivo);
                    return (
                      <button key={p.dispositivo} ref={(el) => { filas.current[i] = el; }} role="radio" aria-checked={elegido}
                        tabIndex={elegido || (!actual && i === 0) ? 0 : -1} title={p.dispositivo}
                        onKeyDown={(e) => moverEleccion(e, i)}
                        onClick={() => {
                          elegir(p.dispositivo);
                          setAbierta(false);
                          otro.current?.focus();   // la fila desaparece: el foco vuelve a «Otro puerto…» y no se pierde
                        }}
                        className="tecla flex h-11 w-full min-w-0 items-center gap-3 px-3.5 text-[14px] font-medium">
                        <span className="min-w-0 flex-1 truncate">{nombreDe(p)}</span>
                        {nombreDe(p) !== ruta && <span className="max-w-[45%] shrink-0 truncate text-[12.5px] font-normal opacity-70">{ruta}</span>}
                      </button>
                    );
                  })}
                </div>
              ) : (
                <p className="py-1 text-[13.5px] text-muted-foreground">No hay puertos serie.</p>
              )}
              <BotonAccion accion={buscarAMano} className="h-9 justify-self-center px-3.5 text-[13px]">
                <RefreshCw className="size-4" aria-hidden="true" /> Buscar otra vez
              </BotonAccion>
            </div>
          )}
        </section>

        {/* Sin robot: siempre disponible, sin luz propia para no confundirse con la testigo */}
        <section aria-label="Simulador" data-zona="tarjeta"
          className="hoja mx-auto flex w-full max-w-[520px] flex-wrap items-center gap-x-3 gap-y-2 p-4 text-card-foreground lg:col-start-3 lg:mx-0 lg:w-[200px] lg:flex-col lg:flex-nowrap lg:items-stretch lg:justify-self-start lg:p-5">
          <FlaskConical className="size-5 shrink-0 text-muted-foreground" strokeWidth={1.8} aria-hidden="true" />
          <p className="flex-1 text-[15px] font-semibold lg:flex-none">Sin robot</p>
          <Ayuda texto="Practica con un brazo de mentira, que responde igual que el de verdad.">
            <span className="grid lg:mt-1">
              <BotonAccion accion={usarSimulador}>Usar simulador</BotonAccion>
            </span>
          </Ayuda>
          {errorSim && <p role="alert" className="basis-full text-[12.5px] leading-snug text-falla [overflow-wrap:anywhere]">{errorSim}</p>}
        </section>
      </div>
    </div>
  );
}
