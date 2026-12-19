// Escena 3D del EEZYbotARM MK1 con Three.js (guardado en vendor/, funciona sin internet).
// Es una maqueta: proporciones del MK1, no sus medidas exactas. Expone window.Escena3D.
import * as THREE from "three";
import { OrbitControls } from "./vendor/OrbitControls.js";

const COLORES = { BASE: 0x2a78d6, BRAZO: 0xeb6834, ANTEBRAZO: 0x1baf7a, GRIPPER: 0xeda100 };
const ALTO_HOMBRO = 82;   // mm sobre la mesa
const L1 = 80;            // brazo
const L2 = 92;            // antebrazo, del codo a la muñeca
const COLA = 22;          // prolongación trasera del antebrazo (paralelogramo)
const ANTEBRAZO_HORIZONTAL = 150;
const rad = THREE.MathUtils.degToRad;

const VISTAS = {
  "3/4": { pos: [330, 245, 390], mira: [35, 95, 0] },
  frente: { pos: [520, 120, 0], mira: [40, 80, 0] },
  lado: { pos: [50, 120, 520], mira: [50, 80, 0] },
  arriba: { pos: [60, 560, 1], mira: [60, 0, 0] },
};

/* ------------------------------------------------------------------ texturas */
function texturaPlancha() {
  const c = document.createElement("canvas");
  c.width = c.height = 2048;
  const g = c.getContext("2d");
  const px = 2048 / 600; // la plancha mide 600 mm
  g.fillStyle = "#1d5a4a";
  g.fillRect(0, 0, 2048, 2048);
  for (let mm = 0; mm <= 600; mm += 10) {
    const fuerte = mm % 50 === 0;
    g.strokeStyle = fuerte ? "rgba(236,244,239,0.30)" : "rgba(236,244,239,0.11)";
    g.lineWidth = fuerte ? 3 : 1.5;
    g.beginPath(); g.moveTo(mm * px, 0); g.lineTo(mm * px, 2048); g.stroke();
    g.beginPath(); g.moveTo(0, mm * px); g.lineTo(2048, mm * px); g.stroke();
  }
  // Transportador amarillo alrededor de la base, como las guías de una plancha de corte.
  const cx = 300 * px, cy = 300 * px;
  g.strokeStyle = "rgba(242,210,75,0.55)";
  g.fillStyle = "rgba(242,210,75,0.85)";
  g.font = `600 ${11 * px}px -apple-system, Segoe UI, sans-serif`;
  g.textAlign = "center";
  g.textBaseline = "middle";
  for (let a = 0; a <= 180; a += 15) {
    const r1 = 70 * px, r2 = (a % 45 === 0 ? 215 : 190) * px;
    const x = Math.cos(rad(a)), y = Math.sin(rad(a));
    g.lineWidth = a % 45 === 0 ? 3 : 1.6;
    g.setLineDash(a % 45 === 0 ? [] : [10, 14]);
    g.beginPath(); g.moveTo(cx + x * r1, cy - y * r1); g.lineTo(cx + x * r2, cy - y * r2); g.stroke();
    if (a % 45 === 0) g.fillText(`${a}°`, cx + x * 232 * px, cy - y * 232 * px);
  }
  g.setLineDash([]);
  g.lineWidth = 2.5;
  for (const r of [70, 140]) { g.beginPath(); g.arc(cx, cy, r * px, Math.PI, 0); g.stroke(); }
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 8;
  return t;
}

function texturaCapas() {
  // Líneas de capa de la impresión 3D, como relieve muy sutil.
  const c = document.createElement("canvas");
  c.width = 8; c.height = 64;
  const g = c.getContext("2d");
  for (let y = 0; y < 64; y++) {
    const v = 128 + 70 * Math.sin((y / 64) * Math.PI * 2 * 16);
    g.fillStyle = `rgb(${v},${v},${v})`;
    g.fillRect(0, y, 8, 1);
  }
  const t = new THREE.CanvasTexture(c);
  t.wrapS = t.wrapT = THREE.RepeatWrapping;
  return t;
}

/* ------------------------------------------------------------------ geometría */
function caja(w, h, d, mat, x = 0, y = 0, z = 0) {
  const m = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), mat);
  m.position.set(x, y, z);
  m.castShadow = m.receiveShadow = true;
  return m;
}

function eslabon(largo, ancho, grueso, mat) {
  // Barra con extremos redondos; el pivote queda en el origen y apunta a +X.
  const forma = new THREE.Shape();
  const r = ancho / 2;
  forma.moveTo(0, -r);
  forma.lineTo(largo, -r);
  forma.absarc(largo, 0, r, -Math.PI / 2, Math.PI / 2, false);
  forma.lineTo(0, r);
  forma.absarc(0, 0, r, Math.PI / 2, (3 * Math.PI) / 2, false);
  const agujero = (x) => { const h = new THREE.Path(); h.absarc(x, 0, 2.2, 0, Math.PI * 2, true); return h; };
  forma.holes.push(agujero(0), agujero(largo));
  const geo = new THREE.ExtrudeGeometry(forma, { depth: grueso, bevelEnabled: true, bevelThickness: 0.8, bevelSize: 0.8, bevelSegments: 2, curveSegments: 18 });
  geo.translate(0, 0, -grueso / 2);
  const m = new THREE.Mesh(geo, mat);
  m.castShadow = m.receiveShadow = true;
  return m;
}

function varilla(radio, mat) {
  const m = new THREE.Mesh(new THREE.CylinderGeometry(radio, radio, 1, 14), mat);
  m.castShadow = true;
  return m;
}
const _a = new THREE.Vector3(), _b = new THREE.Vector3(), _eje = new THREE.Vector3(0, 1, 0);
function ubicarVarilla(m, desde, hasta) {
  _a.copy(hasta).sub(desde);
  const largo = Math.max(_a.length(), 0.001);
  m.scale.set(1, largo, 1);
  m.position.copy(desde).addScaledVector(_a, 0.5);
  m.quaternion.setFromUnitVectors(_eje, _a.normalize());
}

function servo(mat, matTapa, x, y, z, rotY = 0) {
  // SG90: cuerpo azul de 23 × 12 × 22 mm con orejas de montaje.
  const g = new THREE.Group();
  g.add(caja(23, 22, 12, mat));
  g.add(caja(32, 2.5, 12, mat, 0, 6, 0));
  const eje = new THREE.Mesh(new THREE.CylinderGeometry(2.6, 2.6, 4, 16), matTapa);
  eje.rotation.x = Math.PI / 2;
  eje.position.set(6, 6, 7);
  g.add(eje);
  g.position.set(x, y, z);
  g.rotation.y = rotY;
  return g;
}

function anillo(color, radio = 9) {
  const m = new THREE.Mesh(new THREE.TorusGeometry(radio, 1.6, 10, 40),
    new THREE.MeshStandardMaterial({ color, roughness: 0.35, emissive: color, emissiveIntensity: 0.25 }));
  m.castShadow = true;
  return m;
}

/* El brazo: devuelve el grupo y una función que lo pone en una pose. */
function construirBrazo(mats, fantasma = false) {
  const raiz = new THREE.Group();
  const giro = new THREE.Group();
  raiz.add(giro);

  if (!fantasma) {
    // Base fija y servo de la base.
    const base = new THREE.Mesh(new THREE.CylinderGeometry(58, 62, 20, 48), mats.oscuro);
    base.position.y = 10;
    base.castShadow = base.receiveShadow = true;
    raiz.add(base);
    raiz.add(servo(mats.servo, mats.metal, 0, 31, 0));
  }
  // Plato giratorio con marca de orientación.
  const plato = new THREE.Mesh(new THREE.CylinderGeometry(50, 50, 8, 48), mats.pla);
  plato.position.y = 26;
  plato.castShadow = plato.receiveShadow = true;
  giro.add(plato);
  if (!fantasma) {
    const flecha = new THREE.Mesh(new THREE.ConeGeometry(6, 14, 3), new THREE.MeshStandardMaterial({ color: COLORES.BASE, roughness: 0.4 }));
    flecha.rotation.z = -Math.PI / 2;
    flecha.position.set(42, 31, 0);
    giro.add(flecha);
  }
  // Torres laterales que sostienen el hombro.
  for (const z of [-24, 24]) {
    const torre = caja(30, ALTO_HOMBRO - 22, 8, mats.pla, -4, 30 + (ALTO_HOMBRO - 30) / 2, z);
    giro.add(torre);
  }
  if (!fantasma) {
    giro.add(servo(mats.servo, mats.metal, -6, ALTO_HOMBRO - 2, 36));
    giro.add(servo(mats.servo, mats.metal, -6, ALTO_HOMBRO - 2, -36, Math.PI));
    const aBrazo = anillo(COLORES.BRAZO); aBrazo.position.set(0, ALTO_HOMBRO, 43); giro.add(aBrazo);
    const aAnte = anillo(COLORES.ANTEBRAZO); aAnte.position.set(0, ALTO_HOMBRO, -43); giro.add(aAnte);
  }

  // Brazo (lo mueve el servo BRAZO).
  const brazo = new THREE.Group();
  brazo.position.set(0, ALTO_HOMBRO, 0);
  brazo.add(eslabon(L1, 16, 10, mats.pla));
  giro.add(brazo);

  // Manivela y biela del paralelogramo que mueve el antebrazo.
  const manivela = new THREE.Group();
  manivela.position.set(0, ALTO_HOMBRO, -15);
  manivela.add(eslabon(COLA, 10, 5, mats.pla));
  giro.add(manivela);
  const biela = varilla(2.6, mats.pla);
  giro.add(biela);

  // Antebrazo: ángulo absoluto respecto de la mesa, gracias al paralelogramo.
  const antebrazo = new THREE.Group();
  const barra = eslabon(L2 + COLA, 13, 9, mats.pla);
  barra.position.x = -COLA;
  antebrazo.add(barra);
  giro.add(antebrazo);

  // Varilla niveladora: mantiene el gripper horizontal.
  const niveladora = varilla(1.8, mats.pla);
  giro.add(niveladora);

  // Gripper, siempre horizontal.
  const pinza = new THREE.Group();
  pinza.add(caja(14, 16, 26, mats.pla, 7, 0, 0));
  if (!fantasma) {
    pinza.add(servo(mats.servo, mats.metal, 8, 14, 0, Math.PI / 2));
    const aGrip = anillo(COLORES.GRIPPER, 7); aGrip.rotation.x = Math.PI / 2; aGrip.position.set(8, 27, 0); pinza.add(aGrip);
  }
  const dedos = [1, -1].map((lado) => {
    const g = new THREE.Group();
    g.add(caja(34, 8, 4, mats.pla, 17, 0, 0));
    g.add(caja(5, 8, 7, mats.pla, 32, 0, -lado * 3));
    pinza.add(g);
    return { g, lado };
  });
  giro.add(pinza);

  const codo = new THREE.Vector3(), cola = new THREE.Vector3(), munheca = new THREE.Vector3();
  const pMan = new THREE.Vector3(), pNivA = new THREE.Vector3(), pNivB = new THREE.Vector3();

  function poner(p, lim) {
    giro.rotation.y = rad(p.BASE - 90);
    const t1 = rad(p.BRAZO);
    const t2 = rad(p.ANTEBRAZO - ANTEBRAZO_HORIZONTAL);
    brazo.rotation.z = t1;
    codo.set(L1 * Math.cos(t1), ALTO_HOMBRO + L1 * Math.sin(t1), 0);
    antebrazo.position.copy(codo);
    antebrazo.rotation.z = t2;
    munheca.set(codo.x + L2 * Math.cos(t2), codo.y + L2 * Math.sin(t2), 0);
    // Paralelogramo: manivela opuesta al antebrazo, biela paralela al brazo.
    manivela.rotation.z = t2 + Math.PI;
    pMan.set(-COLA * Math.cos(t2), ALTO_HOMBRO - COLA * Math.sin(t2), -15);
    cola.set(codo.x - COLA * Math.cos(t2), codo.y - COLA * Math.sin(t2), -15);
    ubicarVarilla(biela, pMan, cola);
    pNivA.set(codo.x + 4, codo.y + 14, 12);
    pNivB.set(munheca.x - 4, munheca.y + 14, 12);
    ubicarVarilla(niveladora, pNivA, pNivB);
    pinza.position.copy(munheca);
    const abre = lim ? (p.GRIPPER - lim.GRIPPER.min) / Math.max(1, lim.GRIPPER.max - lim.GRIPPER.min) : 0;
    for (const { g, lado } of dedos) {
      g.position.set(12, 0, lado * (4 + abre * 9));
      g.rotation.y = -lado * rad(4 + abre * 22);
    }
  }
  return { raiz, poner };
}

/* ------------------------------------------------------------------ escena */
function crear(contenedor) {
  const renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: "high-performance" });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.05;
  contenedor.append(renderer.domElement);

  const escena = new THREE.Scene();
  const fondo = new THREE.Color(0xe7ebe7);
  escena.background = fondo;
  escena.fog = new THREE.Fog(fondo, 650, 1500);

  const camara = new THREE.PerspectiveCamera(34, 1, 1, 4000);
  camara.position.set(...VISTAS["3/4"].pos);
  const controles = new OrbitControls(camara, renderer.domElement);
  controles.target.set(...VISTAS["3/4"].mira);
  controles.enableDamping = true;
  controles.dampingFactor = 0.08;
  controles.minDistance = 180;
  controles.maxDistance = 1000;
  controles.maxPolarAngle = rad(88);
  controles.update();

  escena.add(new THREE.HemisphereLight(0xffffff, 0x58806f, 1.25));
  const sol = new THREE.DirectionalLight(0xfff6e8, 2.4);
  sol.position.set(160, 380, 240);
  sol.castShadow = true;
  sol.shadow.mapSize.set(2048, 2048);
  Object.assign(sol.shadow.camera, { left: -260, right: 260, top: 260, bottom: -260, near: 50, far: 900 });
  sol.shadow.radius = 5;
  sol.shadow.bias = -0.0004;
  escena.add(sol);
  const relleno = new THREE.DirectionalLight(0xdfe9ff, 0.6);
  relleno.position.set(-300, 160, -200);
  escena.add(relleno);

  const plancha = new THREE.Mesh(new THREE.PlaneGeometry(600, 600),
    new THREE.MeshStandardMaterial({ map: texturaPlancha(), roughness: 0.92 }));
  // Orientar la plancha para que cada marca del transportador coincida con el ángulo
  // de la base: 90° al frente (+X), 0° a la derecha (+Z), 180° a la izquierda (−Z).
  plancha.setRotationFromMatrix(new THREE.Matrix4().makeBasis(
    new THREE.Vector3(0, 0, 1), new THREE.Vector3(1, 0, 0), new THREE.Vector3(0, 1, 0)));
  plancha.receiveShadow = true;
  escena.add(plancha);
  const mesa = new THREE.Mesh(new THREE.PlaneGeometry(4000, 4000), new THREE.MeshStandardMaterial({ color: 0xdfe4df, roughness: 1 }));
  mesa.rotation.x = -Math.PI / 2;
  mesa.position.y = -0.5;
  mesa.receiveShadow = true;
  escena.add(mesa);

  const capas = texturaCapas();
  capas.repeat.set(1, 6);
  const mats = {
    pla: new THREE.MeshStandardMaterial({ color: 0xf4f5f2, roughness: 0.55, bumpMap: capas, bumpScale: 0.35 }),
    oscuro: new THREE.MeshStandardMaterial({ color: 0x2b3431, roughness: 0.7 }),
    servo: new THREE.MeshStandardMaterial({ color: 0x1f4aa8, roughness: 0.45 }),
    metal: new THREE.MeshStandardMaterial({ color: 0xd7d9dc, roughness: 0.3, metalness: 0.8 }),
  };
  const matFantasma = new THREE.MeshBasicMaterial({ color: 0xf2c200, transparent: true, opacity: 0.28, depthWrite: false });
  const real = construirBrazo(mats);
  const fantasma = construirBrazo({ pla: matFantasma, oscuro: matFantasma, servo: matFantasma, metal: matFantasma }, true);
  escena.add(real.raiz, fantasma.raiz);
  fantasma.raiz.visible = false;

  // La vista se suaviza entre lecturas del firmware (10 por segundo) para que el movimiento se vea continuo.
  let mostrado = null, informado = null, objetivo = null, limites = null;
  let viaje = null;

  function tamano() {
    const { clientWidth: w, clientHeight: h } = contenedor;
    if (!w || !h) return;
    renderer.setSize(w, h, false);
    camara.aspect = w / h;
    camara.updateProjectionMatrix();
  }
  new ResizeObserver(tamano).observe(contenedor);
  tamano();

  let anterior = performance.now();
  function cuadro(ahora) {
    const dt = Math.min(0.1, (ahora - anterior) / 1000);
    anterior = ahora;
    if (informado) {
      if (!mostrado) mostrado = { ...informado };
      const k = 1 - Math.exp(-dt / 0.09);
      for (const a of Object.keys(informado)) mostrado[a] += (informado[a] - mostrado[a]) * k;
      real.poner(mostrado, limites);
    }
    if (objetivo && informado) {
      const distinto = Object.keys(objetivo).some((a) => Math.abs(objetivo[a] - informado[a]) > 0.5);
      fantasma.raiz.visible = distinto;
      if (distinto) fantasma.poner(objetivo, limites);
    }
    if (viaje) {
      const s = Math.min(1, (ahora - viaje.t0) / 650);
      const e = 1 - Math.pow(1 - s, 3);
      camara.position.lerpVectors(viaje.desdePos, viaje.haciaPos, e);
      controles.target.lerpVectors(viaje.desdeMira, viaje.haciaMira, e);
      if (s >= 1) viaje = null;
    }
    controles.update();
    renderer.render(escena, camara);
    requestAnimationFrame(cuadro);
  }
  requestAnimationFrame(cuadro);

  return {
    poner(pos, obj, lim) {
      informado = { ...pos };
      objetivo = obj ? { ...obj } : null;
      limites = lim;
    },
    vista(nombre) {
      const v = VISTAS[nombre];
      if (!v) return;
      viaje = {
        t0: performance.now(),
        desdePos: camara.position.clone(), haciaPos: new THREE.Vector3(...v.pos),
        desdeMira: controles.target.clone(), haciaMira: new THREE.Vector3(...v.mira),
      };
    },
  };
}

window.Escena3D = { crear, colores: COLORES };
window.dispatchEvent(new Event("escena3d-lista"));
