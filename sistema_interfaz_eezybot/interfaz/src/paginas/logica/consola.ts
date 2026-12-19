// Lo que hace la página de Consola, sin el diseño: el tráfico con el Arduino (cada línea ya clasificada), la línea que se
// está escribiendo, el historial con las flechas, los atajos, cuántas líneas hay de cada tipo y el registro que baja solo.
// La página (Consola.tsx) solo dibuja.
import * as React from "react";

import { orden, useBanco, type Linea } from "@/banco";

/** envio: lo que mandó la PC (>) · recibe: respuesta normal · error: ERR … · evento: lo que el Arduino avisa solo (EVT, READY). */
export type TipoLinea = "envio" | "recibe" | "error" | "evento";
export interface LineaConsola extends Linea { tipo: TipoLinea }

/** Órdenes que se mandan con un toque (el protocolo del firmware: PING, STATUS, INFO, MOVE, TRACK, GRIP, HOME, LIMITS…). */
export const ATAJOS = ["PING", "STATUS", "INFO", "LIMITS BRAZO", "HOME", "GRIP OPEN", "GRIP CLOSE", "TRACK 90 90 150 0"];

export interface PaginaConsola {
  /** Todo lo enviado y recibido desde que se abrió la página (t en segundos desde que se conectó). */
  lineas: LineaConsola[];
  /** Lo que está escrito en la línea de órdenes. */
  texto: string;
  setTexto: (t: string) => void;
  /** Manda una orden (en mayúsculas) y la guarda en el historial. Sin argumento manda `texto` y lo borra. */
  enviar: (linea?: string) => void;
  /** Flecha arriba (-1) o abajo (+1): recorre las órdenes mandadas antes. */
  historial: (paso: -1 | 1) => void;
  atajos: string[];
  conectado: boolean;
}

export const tipoDe = (l: Linea): TipoLinea =>
  l.dir === ">" ? "envio" : l.texto.startsWith("ERR") ? "error" : (l.texto.startsWith("EVT") || l.texto.startsWith("READY")) ? "evento" : "recibe";

/** La página, contra el robot. */
export function useConsola(): PaginaConsola {
  const lineas = useBanco((e) => e.lineas);
  const conectado = useBanco((e) => !!e.resumen?.conectado);
  const conTipo = React.useMemo(() => lineas.map((l) => ({ ...l, tipo: tipoDe(l) })), [lineas]);
  const [texto, setTexto] = React.useState("");
  const anteriores = React.useRef<string[]>([]);
  const posicion = React.useRef(0);

  const enviar = (linea?: string) => {
    const desdeTexto = linea === undefined;
    const l = (linea ?? texto).trim().toUpperCase();
    if (!l) return;
    anteriores.current.push(l);
    posicion.current = anteriores.current.length;
    if (desdeTexto) setTexto("");
    void orden("/api/comando", { linea: l });
  };
  const historial = (paso: -1 | 1) => {
    const h = anteriores.current;
    posicion.current = Math.max(0, Math.min(h.length, posicion.current + paso));
    setTexto(h[posicion.current] ?? "");
  };
  return { lineas: conTipo, texto, setTexto, enviar, historial, atajos: ATAJOS, conectado };
}

/** Cuántas líneas hay de cada tipo. */
export function contar(lineas: LineaConsola[]): Record<TipoLinea, number> {
  const c: Record<TipoLinea, number> = { envio: 0, recibe: 0, error: 0, evento: 0 };
  for (const l of lineas) c[l.tipo]++;
  return c;
}

/**
 * Registro que baja solo mientras se está al final. Si la persona sube a leer, se queda quieto y cuenta lo nuevo para
 * ofrecer volver al final. Con `seguir` en false no baja nunca solo.
 * `ids`: los ids de lo que se ve, en orden (ya filtrado); «N nuevas» cuenta solo eso. Se guarda el id de lo último visto,
 * no un largo, para que no se descuente cuando banco.ts recorta el registro.
 * `cambio`: cualquier valor que, al cambiar, deba bajar al final si se está pegado (mostrar el tiempo, cambiar el filtro…).
 * Si lo que se ve ya no llena la pantalla (al limpiar o filtrar) se vuelve a pegar al final, aunque no haya habido scroll.
 */
export function useSeguirFinal<T extends HTMLElement>(ids: readonly number[], cambio: unknown, seguir = true) {
  const ref = React.useRef<T>(null);
  const pegado = React.useRef(true);
  const [lejos, setLejos] = React.useState(false);
  const ultimo = ids.length ? ids[ids.length - 1] : Number.NEGATIVE_INFINITY;
  const [visto, setVisto] = React.useState(ultimo);
  const seguiaAntes = React.useRef(seguir);

  React.useLayoutEffect(() => {
    const r = ref.current;
    if (!r) return;
    if (seguir && !seguiaAntes.current) pegado.current = true;   // al volver a encender «seguir», va al final
    seguiaAntes.current = seguir;
    if (r.scrollHeight - r.clientHeight < 24) { pegado.current = true; setLejos(false); }   // no desborda: no hay a dónde subir
    if (pegado.current && seguir) {
      r.scrollTop = r.scrollHeight;
      setVisto(ultimo);
    }
  }, [ultimo, ids.length, cambio, seguir]);

  // Si la pantalla cambia de alto (la ventana se achica, se gira el celular), lo último sigue a la vista
  React.useEffect(() => {
    const r = ref.current;
    if (!r) return;
    const o = new ResizeObserver(() => { if (pegado.current && seguiaAntes.current) r.scrollTop = r.scrollHeight; });
    o.observe(r);
    return () => o.disconnect();
  }, []);

  const alDesplazar = () => {
    const r = ref.current;
    if (!r) return;
    const abajo = r.scrollHeight - r.scrollTop - r.clientHeight < 24;
    pegado.current = abajo;
    setLejos(!abajo);
    if (abajo) setVisto(ultimo);
  };
  const irAlFinal = () => {
    const r = ref.current;
    if (!r) return;
    r.scrollTop = r.scrollHeight;
    pegado.current = true;
    setLejos(false);
    setVisto(ultimo);
  };
  let nuevas = 0;
  if (lejos || !seguir) for (const id of ids) if (id > visto) nuevas++;
  return { ref, alDesplazar, irAlFinal, lejos, nuevas };
}
