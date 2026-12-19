// Carga las piezas reales del EEZYbotARM MK1 (piezas.bin, hecho con `npm run piezas`).
// Cada pieza llega en milímetros, en la postura de reposo del ensamblaje y con los ejes de la escena.
import * as THREE from "three";

import url from "./piezas.bin?url";

export type ClavePieza =
  | "001" | "002" | "003a" | "003b" | "003c" | "004" | "005" | "006" | "009a" | "009b"
  | "011" | "012" | "013" | "014" | "015" | "016";
export type Piezas = Record<ClavePieza, THREE.BufferGeometry>;

interface Entrada { pos: number; nrm: number; idx: number; vertices: number; indices: number }

/** Convierte el contenido de piezas.bin en geometrías (el formato se explica en herramientas/generar-piezas.mjs). */
export function leerPiezas(datos: ArrayBuffer): Piezas {
  const largo = new DataView(datos).getUint32(0, true);
  const { escala, piezas } = JSON.parse(new TextDecoder().decode(new Uint8Array(datos, 4, largo))) as
    { escala: number; piezas: Record<ClavePieza, Entrada> };
  const inicio = 4 + largo;
  const salida = {} as Piezas;
  for (const [clave, e] of Object.entries(piezas) as [ClavePieza, Entrada][]) {
    const g = new THREE.BufferGeometry();
    const pos = Float32Array.from(new Int16Array(datos, inicio + e.pos, e.vertices * 3), (v) => v / escala);
    g.setAttribute("position", new THREE.BufferAttribute(pos, 3));
    g.setAttribute("normal", new THREE.BufferAttribute(new Int8Array(datos, inicio + e.nrm, e.vertices * 3), 3, true));
    g.setIndex(new THREE.BufferAttribute(new Uint16Array(datos, inicio + e.idx, e.indices), 1));
    salida[clave] = g;
  }
  return salida;
}

let descarga: Promise<ArrayBuffer> | null = null;

/** Geometrías nuevas en cada llamada; el archivo se descarga una sola vez. */
export async function cargarPiezas(): Promise<Piezas> {
  descarga ??= fetch(url).then((r) => {
    if (!r.ok) throw new Error(`No se pudieron cargar las piezas del robot (${r.status})`);
    return r.arrayBuffer();
  });
  try {
    return leerPiezas(await descarga);
  } catch (e) {
    descarga = null;      // para que se pueda reintentar
    throw e;
  }
}
