// El brazo de la maqueta 3D, armado con las piezas reales del EEZYbotARM MK1 (ver piezas.ts) y movido con su
// mecanismo completo: tres paralelogramos que mantienen la pinza horizontal. Todo en milímetros.
// Ejes de la escena: X al frente del robot, Y arriba, Z a su derecha.
import * as THREE from "three";
import { toCreasedNormals } from "three/examples/jsm/utils/BufferGeometryUtils.js";

import type { ClavePieza, Piezas } from "./piezas";

export type Articulacion = "BASE" | "BRAZO" | "ANTEBRAZO" | "GRIPPER";
export type Pose = Record<Articulacion, number>;
export type Limites = Record<Articulacion, { min: number; max: number; home: number }>;

/* ------------------------------------------------------------------ lo que se ajusta a mano */

// Base del robot real: no es la del MK1 y no hay archivo de sus piezas. Dos discos fijos unidos por columnas (el
// servo de la base va entre los dos) y, encima, el plato que gira, con la torre atornillada adentro.
// Medidas ESTIMADAS en las fotos y el video del 5 dic 2026, con dos reglas tomadas de las piezas STL: los pernos que
// fijan la torre al plato (28 mm entre ejes) y los servos del hombro (89 mm de punta a punta). Error probable: ±6 mm
// en los diámetros y ±3 mm en las alturas. Cuando se midan con regla, cámbialas aquí y en plato_sobre_mesa de
// eezybot/cinematica.py (un test compara las dos), y vuelve a correr `npm run build`.
export const BASE_REAL = {
  diametro: 160,          // los dos discos fijos, el de abajo y el de arriba
  grosorAbajo: 8,
  grosorArriba: 8,
  alto: 47,               // de la mesa a la cara de arriba del disco de arriba
  columnas: 4,            // columnas entre los dos discos, cada una con un tornillo arriba
  columnaDiametro: 10,
  columnaRadio: 62,       // del eje de la base al centro de cada columna
  platoDiametro: 100,     // plato giratorio: un cilindro con el borde levantado
  platoLuz: 1,            // entre el disco de arriba y el plato, para que gire
  platoAlto: 18,          // del fondo del plato a la punta del borde
  platoBorde: 3,          // cuánto sube el borde sobre la cara donde apoya la torre
  platoPared: 3.5,
};
// Cara del plato donde apoya la torre, sobre la mesa (en eezybot/cinematica.py es plato_sobre_mesa).
const PLATO_SOBRE_MESA = BASE_REAL.alto + BASE_REAL.platoLuz + BASE_REAL.platoAlto - BASE_REAL.platoBorde;

// Cómo se traducen los ángulos de los servos. Si la maqueta se ve girada distinto del brazo real, es aquí:
// BASE 90 = al frente · BRAZO 90 = brazo vertical · ANTEBRAZO_HORIZONTAL (175, estimado) = antebrazo paralelo a la mesa.
// (El dibujo plano, VistaPlano.tsx, tiene su propia copia de ANTEBRAZO_HORIZONTAL.)
export const BASE_AL_FRENTE = 90;
export const BRAZO_VERTICAL = 90;
export const ANTEBRAZO_HORIZONTAL = 175;  // estimado en el robot real (9 dic 2026), medir con escuadra
// Sentido de giro de los servos del hombro (1 o -1): con 1, al subir los grados el brazo se inclina hacia atrás y la
// pinza sube con el antebrazo. Visto en el robot real el 9 dic 2026: el BRAZO va al revés (al subir los grados se
// inclina hacia adelante) y el ANTEBRAZO no (con menos grados la pinza baja). Iguales en VistaPlano.tsx y en
// eezybot/cinematica.py. Como quedan distintos, el límite del codo usa la SUMA ANTEBRAZO + BRAZO.
export const SENTIDO_BRAZO = -1;
export const SENTIDO_ANTEBRAZO = 1;
const APERTURA_DEDO = 25;   // grados que gira cada dedo con el gripper abierto del todo

/* ------------------------------------------------------------------ medidas del ensamblaje */

export const COLORES: Record<Articulacion, number> = { BASE: 0x2a78d6, BRAZO: 0xeb6834, ANTEBRAZO: 0x1baf7a, GRIPPER: 0xeda100 };
const rad = THREE.MathUtils.degToRad;

// Postura en la que vienen dibujadas las piezas (la misma de dinamica/modelo.py).
const ALFA_REPOSO = rad(72);
const BETA_REPOSO = -0.087377;
// La torre 001 apoya en el plato con la cara de abajo de su pie. El robot real no usa el plato 011 del MK1: la torre
// va atornillada directo en el plato de su base.
const PIE_EN_ENSAMBLAJE = 35.5;
const ALZA = PLATO_SOBRE_MESA - PIE_EN_ENSAMBLAJE;

const punto = (x: number, y: number, z: number) => new THREE.Vector3(x, y, z);
// Ejes de las articulaciones en esa postura (puntos_articulacion() de dinamica/modelo.py).
const EJES = {
  centro: punto(0, 0, 0),
  hombro: punto(0, 65.9, 20.22),
  codo: punto(24.72, 141.99, 20.22),
  palanca: punto(-34.87, 68.95, -17),        // palanca 002 con biela 003a
  colaAntebrazo: punto(-10.15, 145.04, -2),  // biela 003a con la cola del antebrazo 005
  oreja: punto(-36.1, 83.13, 23.74),         // oreja fija de la torre con biela 003b
  trianguloAtras: punto(-11.38, 159.21, 13), // biela 003b con el triángulo 006
  trianguloFrente: punto(34.88, 159.21, 15.44), // triángulo 006 con biela 003c
  pinzaArriba: punto(114.57, 152.23, 6),     // biela 003c con el soporte de la pinza 012
  muneca: punto(104.41, 135.01, -2),         // antebrazo 005 con el soporte de la pinza 012
  dedoDerecho: punto(118.92, 119.86, 10.98),
  dedoIzquierdo: punto(118.92, 119.86, -7.12),
  servoPinza: punto(136.75, 124.5, 1.93),    // eje del servo del gripper, sobre la placa 012
};
// El ensamblaje trae el engranaje 015 bajo el dedo derecho, pero va en el eje del servo: de ahí al 016 hay 20 mm,
// justo lo que piden sus 8 y 12 dientes de módulo 2.
const ENGRANAJE_DIBUJADO = punto(118.9, 0, 11.7);
const GIRO_ENGRANAJE_016 = rad(43.7);        // deja sus dientes engranados con los del servo
const RELACION_ENGRANAJES = 12 / 8;

/* ------------------------------------------------------------------ materiales */
type NombreMaterial = "pla" | "base" | "sg90" | "etiquetaSg90" | "mg90s" | "etiquetaMg90s" | "metal";
export type Materiales = Record<NombreMaterial, THREE.Material>;

export function crearMateriales(): Materiales {
  const m = (color: number, roughness: number, metalness = 0) => new THREE.MeshStandardMaterial({ color, roughness, metalness });
  return {
    pla: m(0xfaf7ef, 0.5),
    base: m(0xf8f4ea, 0.56),
    sg90: m(0x1f4fb8, 0.3),              // SG90: caja azul translúcida y etiqueta dorada ("Micro Servo 9g")
    etiquetaSg90: m(0x9c8038, 0.45, 0.1),
    mg90s: m(0x2a2a30, 0.22),            // MG90S: caja negra translúcida y etiqueta rosada
    etiquetaMg90s: m(0xc8407a, 0.42),
    metal: m(0xb4b9be, 0.34, 0.25),      // poco "metalness": la escena no tiene reflejos y se vería negro
  };
}

/* ------------------------------------------------------------------ piezas sueltas */
function malla(geo: THREE.BufferGeometry, mat: THREE.Material) {
  const m = new THREE.Mesh(geo, mat);
  m.castShadow = m.receiveShadow = true;
  return m;
}
const cilindro = (radio: number, alto: number, mat: THREE.Material, y = 0, lados = 24) => {
  const m = malla(new THREE.CylinderGeometry(radio, radio, alto, lados), mat);
  m.position.y = y;
  return m;
};
const caja = (x0: number, x1: number, y0: number, y1: number, z: number, mat: THREE.Material) => {
  const m = malla(new THREE.BoxGeometry(x1 - x0, y1 - y0, z), mat);
  m.position.set((x0 + x1) / 2, (y0 + y1) / 2, 0);
  return m;
};

/** Servo SG90 (azul) o MG90S (negro): tienen la misma forma. El eje apunta a +Y, el cuerpo se alarga hacia +X y el
 *  origen está sobre el eje, en la cara de las orejas. */
function servo(mats: Materiales, modelo: "SG90" | "MG90S") {
  const [carcasa, etiqueta] = modelo === "SG90" ? [mats.sg90, mats.etiquetaSg90] : [mats.mg90s, mats.etiquetaMg90s];
  const g = new THREE.Group();
  g.add(caja(-5.9, 16.6, -18.4, 4.3, 11.8, carcasa));
  g.add(caja(-10.75, 21.45, -2.5, 0, 11.8, carcasa));
  g.add(caja(-2.5, 13.5, -15.5, -4.5, 12, etiqueta));
  g.add(cilindro(5.9, 4, carcasa, 6.3), cilindro(2.4, 3.2, mats.metal, 9.9, 16));
  return g;
}

/** Perno M3 con arandelas, a lo largo de Z: cabeza en `cabeza`, tuerca en `tuerca` y un poco de rosca a la vista.
 *  Las arandelas son anchas, como las del robot real (unos 11 mm). */
function perno(mats: Materiales, cabeza: number, tuerca: number) {
  const g = new THREE.Group();
  const s = Math.sign(tuerca - cabeza), largo = Math.abs(tuerca - cabeza);
  const eje = new THREE.Group();                // aquí Y va de la cabeza a la tuerca
  eje.add(cilindro(1.5, largo + 8, mats.metal, largo / 2 + 3, 12));
  eje.add(cilindro(5.5, 0.7, mats.metal, -0.35, 28), cilindro(5.5, 0.7, mats.metal, largo + 0.35, 28));
  eje.add(cilindro(2.8, 1.9, mats.metal, -1.65, 20), cilindro(3.1, 2.3, mats.metal, largo + 1.85, 6));
  eje.rotation.x = s * Math.PI / 2;
  eje.position.z = cabeza;
  g.add(eje);
  return g;
}

/** Aro del color de la articulación, para reconocer su servo. */
function aroColor(color: number, radio: number, grosor: number) {
  return malla(new THREE.TorusGeometry(radio, grosor, 12, 72),
    new THREE.MeshStandardMaterial({ color, roughness: 0.35, emissive: color, emissiveIntensity: 0.25 }));
}

const BISEL = 0.8;
/** Pieza de revolución (alrededor de Y) con el perfil dado, de abajo hacia arriba. */
function torno(perfil: [number, number][], mat: THREE.Material) {
  const geo = new THREE.LatheGeometry(perfil.map(([x, y]) => new THREE.Vector2(x, y)), 128);
  return malla(toCreasedNormals(geo, rad(30)), mat);
}
/** Canto de un disco de radio `r` entre las alturas y0 e y1, con los bordes biselados. */
const canto = (r: number, y0: number, y1: number): [number, number][] =>
  [[r - BISEL, y0], [r, y0 + BISEL], [r, y1 - BISEL], [r - BISEL, y1]];

/** Base fija: dos discos unidos por columnas. El servo que hace girar el plato (un MG996R) va adentro, pero no se ve
 *  en ninguna foto ni en el video: no se dibuja hasta saber dónde y cómo va montado. */
function base(mats: Materiales) {
  const b = BASE_REAL, r = b.diametro / 2, techo = b.alto - b.grosorArriba;
  const g = new THREE.Group();
  g.add(torno([[0, 0], ...canto(r, 0, b.grosorAbajo), [0, b.grosorAbajo]], mats.base));
  g.add(torno([[0, techo], ...canto(r, techo, b.alto), [0, b.alto]], mats.base));
  const entre = techo - b.grosorAbajo;
  for (let i = 0; i < b.columnas; i++) {
    const a = rad(45 + (360 / b.columnas) * i);
    const x = b.columnaRadio * Math.cos(a), z = b.columnaRadio * Math.sin(a);
    const columna = cilindro(b.columnaDiametro / 2, entre, mats.base, b.grosorAbajo + entre / 2, 32);
    const tornillo = cilindro(3, 0.6, mats.metal, b.alto + 0.3, 20);
    columna.position.x = tornillo.position.x = x;
    columna.position.z = tornillo.position.z = z;
    g.add(columna, tornillo);
  }
  return g;
}

/** Plato giratorio con el borde levantado. El origen está en el centro de la cara donde apoya la torre. */
function plato(mats: Materiales) {
  const b = BASE_REAL, r = b.platoDiametro / 2, adentro = r - b.platoPared;
  const fondo = b.platoBorde - b.platoAlto, borde = b.platoBorde;
  return torno([
    [0, fondo], ...canto(r, fondo, borde),
    [adentro + BISEL, borde], [adentro, borde - BISEL], [adentro, 0], [0, 0],
  ], mats.base);
}

/* ------------------------------------------------------------------ el brazo */
export interface Brazo {
  raiz: THREE.Group;
  /** Pone el brazo en los ángulos de los servos. Con `lim`, el gripper abre según sus límites. */
  poner(p: Pose, lim: Limites | null): void;
}

/** Arma el brazo con las piezas impresas. `dibujar` convierte cada pieza en lo que se ve (brazo real o fantasma). */
function armar(piezas: Piezas, dibujar: (geo: THREE.BufferGeometry) => THREE.Object3D) {
  const raiz = new THREE.Group();
  const anclas = new Map<THREE.Object3D, THREE.Vector3>();
  /** Pone algo dentro de un cuerpo usando coordenadas del ensamblaje. */
  const poner = <T extends THREE.Object3D>(cuerpo: THREE.Object3D, objeto: T, donde: THREE.Vector3) => {
    objeto.position.copy(donde).sub(anclas.get(cuerpo)!);
    cuerpo.add(objeto);
    return objeto;
  };
  const cuerpo = (padre: THREE.Object3D, eje: THREE.Vector3, ...claves: ClavePieza[]) => {
    const g = new THREE.Group();
    anclas.set(g, eje);
    if (padre === raiz) { g.position.set(0, ALZA, 0); raiz.add(g); } else poner(padre, g, eje);
    for (const c of claves) poner(g, dibujar(piezas[c]), EJES.centro);
    return g;
  };

  const torreta = cuerpo(raiz, EJES.centro, "001");
  // Las orejas de los servos del hombro van entre la torre y estas placas, que por eso quedan 2,5 mm más afuera.
  poner(torreta, dibujar(piezas["009a"]), punto(0, 0, -2.5));
  poner(torreta, dibujar(piezas["009b"]), punto(0, 0, 2.5));
  const brazo = cuerpo(torreta, EJES.hombro, "004");
  const palanca = cuerpo(torreta, EJES.hombro, "002");
  const bielaTorre = cuerpo(torreta, EJES.oreja, "003b");
  const bielaPalanca = cuerpo(palanca, EJES.palanca, "003a");
  const antebrazo = cuerpo(brazo, EJES.codo, "005");
  const triangulo = cuerpo(brazo, EJES.codo, "006");
  const bielaPinza = cuerpo(triangulo, EJES.trianguloFrente, "003c");
  const pinza = cuerpo(antebrazo, EJES.muneca, "012");
  const dedoDerecho = cuerpo(pinza, EJES.dedoDerecho, "013");
  const dedoIzquierdo = cuerpo(pinza, EJES.dedoIzquierdo, "014");
  const e016 = new THREE.Group();
  e016.rotation.y = GIRO_ENGRANAJE_016;
  dedoIzquierdo.add(e016);
  anclas.set(e016, EJES.dedoIzquierdo);
  poner(e016, dibujar(piezas["016"]), EJES.centro);
  const motriz = cuerpo(pinza, EJES.servoPinza);
  const e015 = dibujar(piezas["015"]);
  e015.position.copy(ENGRANAJE_DIBUJADO).negate().setY(-EJES.servoPinza.y);
  motriz.add(e015);

  function mover(p: Pose, lim: Limites | null) {
    const alfa = rad(SENTIDO_BRAZO * (p.BRAZO - BRAZO_VERTICAL) + 90) - ALFA_REPOSO;
    const beta = rad(SENTIDO_ANTEBRAZO * (p.ANTEBRAZO - ANTEBRAZO_HORIZONTAL)) - BETA_REPOSO;
    torreta.rotation.y = rad(p.BASE - BASE_AL_FRENTE);
    // Cada giro es relativo a la pieza que la sostiene: las bielas copian al brazo o al antebrazo, y el
    // triángulo y la pinza no giran respecto de la mesa.
    brazo.rotation.z = alfa;
    palanca.rotation.z = beta;
    bielaTorre.rotation.z = alfa;
    bielaPalanca.rotation.z = alfa - beta;
    antebrazo.rotation.z = beta - alfa;
    triangulo.rotation.z = -alfa;
    bielaPinza.rotation.z = beta;
    pinza.rotation.z = -beta;
    const abre = lim ? THREE.MathUtils.clamp((p.GRIPPER - lim.GRIPPER.min) / Math.max(1, lim.GRIPPER.max - lim.GRIPPER.min), 0, 1) : 0;
    const dedo = rad(APERTURA_DEDO * abre);
    dedoDerecho.rotation.y = -dedo;
    dedoIzquierdo.rotation.y = dedo;
    motriz.rotation.y = -dedo * RELACION_ENGRANAJES;
  }
  return { raiz, mover, poner, cuerpos: { torreta, brazo, palanca, bielaTorre, bielaPalanca, antebrazo, triangulo, bielaPinza, pinza, dedoDerecho, dedoIzquierdo, motriz } };
}

/** El robot tal como está armado: piezas impresas, servos, pernos, base y un color por articulación. */
export function brazoReal(piezas: Piezas, mats: Materiales): Brazo {
  const { raiz, mover, poner, cuerpos: c } = armar(piezas, (geo) => malla(geo, mats.pla));
  raiz.add(base(mats));
  poner(c.torreta, plato(mats), punto(0, PIE_EN_ENSAMBLAJE, 0));

  // Servos del hombro (los dos MG90S negros), con el eje hacia adentro: el del brazo a la derecha y el del antebrazo
  // a la izquierda.
  for (const [lado, color] of [[1, COLORES.BRAZO], [-1, COLORES.ANTEBRAZO]] as const) {
    const s = servo(mats, "MG90S");
    s.setRotationFromMatrix(new THREE.Matrix4().makeBasis(punto(0, -1, 0), punto(0, 0, -lado), punto(lado, 0, 0)));
    poner(c.torreta, s, punto(EJES.hombro.x, EJES.hombro.y, lado * 26));
    poner(c.torreta, aroColor(color, 9.6, 1.3), punto(EJES.hombro.x, EJES.hombro.y, lado * 31.2));
    for (const x of [-9.9, 9.9]) poner(c.torreta, perno(mats, lado * 22, lado * 31), punto(x, 60.5, 0));
  }
  // Servo del gripper (SG90 azul), parado sobre la placa y con el eje hacia abajo.
  const sg = servo(mats, "SG90");
  sg.setRotationFromMatrix(new THREE.Matrix4().makeBasis(punto(-1, 0, 0), punto(0, -1, 0), punto(0, 0, 1)));
  poner(c.pinza, sg, EJES.servoPinza);
  const aroPinza = poner(c.pinza, aroColor(COLORES.GRIPPER, 4.2, 1), EJES.servoPinza.clone().setY(143));
  aroPinza.rotation.x = Math.PI / 2;

  // Pernos de las articulaciones (los números son las caras donde apoyan la cabeza y la tuerca).
  const en = (cuerpo: THREE.Object3D, eje: THREE.Vector3, cabeza: number, tuerca: number) =>
    poner(cuerpo, perno(mats, cabeza, tuerca), punto(eje.x, eje.y, 0));
  en(c.brazo, EJES.codo, 20, -6);
  en(c.palanca, EJES.palanca, -2, -17);
  en(c.antebrazo, EJES.colaAntebrazo, 6, -7);
  en(c.torreta, EJES.oreja, 15.1, 26);
  en(c.triangulo, EJES.trianguloAtras, 11, 20.1);
  en(c.triangulo, EJES.trianguloFrente, 16.1, 6);
  en(c.pinza, EJES.pinzaArriba, 16.1, 1.2);
  en(c.pinza, EJES.muneca, 10.4, -6.6);
  // Pernos verticales: los dos que fijan la torre al plato (con arandela y tuerca sobre el pie, a 40,5) y los que
  // sostienen los dedos.
  for (const z of [-14, 14]) {
    poner(c.torreta, cilindro(1.5, 14, mats.metal, 0, 12), punto(0, 40, z));
    poner(c.torreta, cilindro(4, 0.7, mats.metal, 0, 24), punto(0, 40.85, z));
    poner(c.torreta, cilindro(3.1, 2.3, mats.metal, 0, 6), punto(0, 42.35, z));
  }
  for (const eje of [EJES.dedoDerecho, EJES.dedoIzquierdo]) {
    poner(c.pinza, cilindro(1.5, 28, mats.metal, 0, 12), punto(eje.x, 117, eje.z));
    poner(c.pinza, cilindro(3.1, 2.3, mats.metal, 0, 6), punto(eje.x, 125.7, eje.z));
  }

  // Flecha azul en el plato: señala el ángulo de la base sobre el transportador de la mesa. El aro azul, sobre el
  // borde del plato, marca la articulación.
  const flecha = malla(new THREE.ConeGeometry(5, 11, 3), new THREE.MeshStandardMaterial({ color: COLORES.BASE, roughness: 0.4, emissive: COLORES.BASE, emissiveIntensity: 0.25 }));
  flecha.rotation.set(0, 0, -Math.PI / 2);
  poner(c.torreta, flecha, punto(38.5, 38, 0));
  const aroBase = aroColor(COLORES.BASE, BASE_REAL.platoDiametro / 2 - BASE_REAL.platoPared / 2, 0.9);
  aroBase.rotation.x = Math.PI / 2;
  poner(c.torreta, aroBase, punto(0, PIE_EN_ENSAMBLAJE + BASE_REAL.platoBorde, 0));
  return { raiz, poner: mover };
}

/** El brazo amarillo translúcido que muestra a dónde va a llegar: solo las piezas impresas, sin la base. */
export function brazoFantasma(piezas: Piezas): Brazo {
  // Primero se dibuja solo la profundidad, para ver una silueta limpia y no las piezas unas a través de otras.
  // El desplazamiento lo deja apenas detrás del brazo real donde los dos coinciden, y así no parpadea.
  const atras = { polygonOffset: true, polygonOffsetFactor: 2, polygonOffsetUnits: 4 };
  const fondo = new THREE.MeshBasicMaterial({ colorWrite: false, ...atras });
  const color = new THREE.MeshLambertMaterial({ color: 0xf2c200, emissive: 0x6b5200, transparent: true, opacity: 0.5, depthWrite: false, ...atras });
  const { raiz, mover } = armar(piezas, (geo) => {
    const g = new THREE.Group();
    const a = new THREE.Mesh(geo, fondo), b = new THREE.Mesh(geo, color);
    a.renderOrder = 1;
    b.renderOrder = 2;
    return g.add(a, b);
  });
  return { raiz, poner: mover };
}
