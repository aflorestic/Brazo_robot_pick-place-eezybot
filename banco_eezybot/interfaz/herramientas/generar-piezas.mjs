// Prepara las piezas reales del EEZYbotARM MK1 para la maqueta 3D.
//
//   cd interfaz && npm run piezas      (solo si cambian los STL o las poses del ensamblaje)
//
// Lee dinamica/datos/piezas/*.stl (unos 10 MB) y poses_onshape.json, simplifica cada malla con un error
// máximo de ERROR_MM y escribe src/tres/piezas.bin, que es lo que carga src/tres/piezas.ts.
//
// Formato de piezas.bin (little-endian): uint32 con el largo del encabezado · encabezado JSON, rellenado con
// espacios hasta un múltiplo de 4 · por pieza: posiciones int16×3 (centésimas de mm), normales int8×3 e
// índices uint16, cada bloque alineado a 4 bytes. Las piezas ya están en su sitio, en la postura de reposo del
// ensamblaje y con los ejes de la escena: X al frente, Y arriba, Z a la derecha del robot.
import { readFileSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { MeshoptSimplifier } from "meshoptimizer";

const AQUI = dirname(fileURLToPath(import.meta.url));
const DATOS = join(AQUI, "..", "..", "dinamica", "datos");
const SALIDA = join(AQUI, "..", "src", "tres", "piezas.bin");
const ERROR_MM = 0.05;
const PLIEGUE = Math.cos((32 * Math.PI) / 180);   // aristas más cerradas que esto se ven vivas
const ESCALA = 100;                               // centésimas de mm
// Mismo ajuste que AJUSTE_Z_MM en dinamica/piezas.py: dedos y engranajes van bajo la placa 012.
const AJUSTE_Z_MM = { "013": -5.6, "014": -5.6, "015": -5.5, "016": -7.5 };

function leerStl(ruta) {
  const b = readFileSync(ruta);
  const n = b.readUInt32LE(80);
  const indices = new Uint32Array(n * 3), pos = [], vistos = new Map();
  for (let i = 0; i < n; i++) for (let v = 0; v < 3; v++) {
    const o = 84 + 50 * i + 12 + 12 * v;
    const p = [b.readFloatLE(o), b.readFloatLE(o + 4), b.readFloatLE(o + 8)];
    const clave = p.map((x) => Math.round(x * 2000)).join();
    let k = vistos.get(clave);
    if (k === undefined) { k = pos.length / 3; vistos.set(clave, k); pos.push(...p); }
    indices[3 * i + v] = k;
  }
  return { pos: new Float32Array(pos), indices };
}

/** Ensamblaje (m; x al frente, y a la izquierda, z arriba) → escena (mm; X al frente, Y arriba, Z a la derecha). */
function aEscena(pos, pose, dz) {
  const f = new Float32Array(pos.length);
  for (let i = 0; i < pos.length; i += 3) {
    const [x, y, z] = [0, 1, 2].map((r) =>
      pose[4 * r] * pos[i] + pose[4 * r + 1] * pos[i + 1] + pose[4 * r + 2] * pos[i + 2] + pose[4 * r + 3] * 1000);
    f[i] = x; f[i + 1] = z + dz; f[i + 2] = -y;
  }
  return f;
}

/** Normales suaves dentro de cada superficie y quebradas en las aristas: duplica los vértices que haga falta. */
function conNormales(pos, indices) {
  const nt = indices.length / 3;
  const caras = new Float64Array(nt * 3), unit = new Float64Array(nt * 3), de = new Map();
  for (let t = 0; t < nt; t++) {
    const [a, b, c] = [indices[3 * t] * 3, indices[3 * t + 1] * 3, indices[3 * t + 2] * 3];
    const u = [0, 1, 2].map((k) => pos[b + k] - pos[a + k]), w = [0, 1, 2].map((k) => pos[c + k] - pos[a + k]);
    const n = [u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0]];
    const l = Math.hypot(...n) || 1;
    for (let k = 0; k < 3; k++) { caras[3 * t + k] = n[k]; unit[3 * t + k] = n[k] / l; }
    for (let v = 0; v < 3; v++) {
      const i = indices[3 * t + v];
      if (!de.has(i)) de.set(i, []);
      de.get(i).push(t);
    }
  }
  const p = [], nrm = [], idx = new Uint16Array(indices.length), vistos = new Map();
  for (let t = 0; t < nt; t++) for (let v = 0; v < 3; v++) {
    const i = indices[3 * t + v], s = [0, 0, 0];
    for (const o of de.get(i)) {
      const cos = unit[3 * t] * unit[3 * o] + unit[3 * t + 1] * unit[3 * o + 1] + unit[3 * t + 2] * unit[3 * o + 2];
      if (cos >= PLIEGUE) for (let k = 0; k < 3; k++) s[k] += caras[3 * o + k];
    }
    const l = Math.hypot(...s) || 1;
    const q = s.map((x) => Math.round((x / l) * 127));
    const clave = `${i},${q}`;
    let k = vistos.get(clave);
    if (k === undefined) {
      k = p.length / 3;
      vistos.set(clave, k);
      for (let e = 0; e < 3; e++) { p.push(Math.round(pos[3 * i + e] * ESCALA)); nrm.push(q[e]); }
    }
    idx[3 * t + v] = k;
  }
  if (p.length / 3 > 65535) throw new Error("demasiados vértices para índices de 16 bits");
  return { pos: new Int16Array(p), nrm: new Int8Array(nrm), idx };
}

await MeshoptSimplifier.ready;
const poses = JSON.parse(readFileSync(join(DATOS, "poses_onshape.json"), "utf8"));
const piezas = {}, bloques = [];
let largo = 0, antes = 0, despues = 0;
const agregar = (arreglo) => {
  const b = Buffer.from(arreglo.buffer, arreglo.byteOffset, arreglo.byteLength);
  const relleno = Buffer.alloc((4 - (b.length % 4)) % 4);
  const inicio = largo;
  bloques.push(b, relleno);
  largo += b.length + relleno.length;
  return inicio;
};
for (const clave of Object.keys(poses).sort()) {
  if (clave === "010") continue;                  // la base original no se usa: la real es otra (ver brazo.ts)
  const { pos, indices } = leerStl(join(DATOS, "piezas", `eba_${clave.slice(0, 3)}.stl`));
  const p = aEscena(pos, poses[clave], AJUSTE_Z_MM[clave] ?? 0);
  const [simple, error] = MeshoptSimplifier.simplify(indices, p, 3, 0, ERROR_MM, ["ErrorAbsolute"]);
  const m = conNormales(p, simple);
  piezas[clave] = { pos: agregar(m.pos), nrm: agregar(m.nrm), idx: agregar(m.idx), vertices: m.pos.length / 3, indices: m.idx.length };
  antes += indices.length / 3; despues += simple.length / 3;
  console.log(`${clave.padEnd(5)} ${String(indices.length / 3).padStart(6)} → ${String(simple.length / 3).padStart(5)} triángulos · error ${error.toFixed(3)} mm`);
}
let cabeza = JSON.stringify({ escala: ESCALA, piezas });
cabeza = cabeza.padEnd(Math.ceil(cabeza.length / 4) * 4);
const n = Buffer.alloc(4);
n.writeUInt32LE(cabeza.length);
const salida = Buffer.concat([n, Buffer.from(cabeza, "ascii"), ...bloques]);
writeFileSync(SALIDA, salida);
console.log(`\n${antes} → ${despues} triángulos · ${(salida.length / 1024).toFixed(0)} KB en ${SALIDA}`);
