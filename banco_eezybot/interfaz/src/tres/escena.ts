// Escena 3D del EEZYbotARM MK1 con Three.js: mesa, luces, cámara y animación. El robot se arma en brazo.ts con
// las piezas reales; ahí están también las medidas de la base y los ángulos de los servos que se pueden ajustar.
import * as THREE from "three";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";

import { BASE_REAL, brazoFantasma, brazoReal, crearMateriales, type Brazo, type Limites, type Pose } from "./brazo";
import { cargarPiezas } from "./piezas";

export type NombreVista = "3/4" | "frente" | "lado" | "arriba";

const rad = THREE.MathUtils.degToRad;
const RADIO_GUIA = Math.ceil(BASE_REAL.diametro / 20) * 10 + 10;   // el transportador empieza justo afuera de la base

// Antes de la primera lectura del firmware: al frente, brazo vertical y antebrazo paralelo a la mesa.
const EN_REPOSO: Pose = { BASE: 90, BRAZO: 90, ANTEBRAZO: 150, GRIPPER: 0 };

const VISTAS: Record<NombreVista, { pos: [number, number, number]; mira: [number, number, number] }> = {
  "3/4": { pos: [345, 275, 405], mira: [42, 92, 0] },
  frente: { pos: [560, 140, 0], mira: [40, 92, 0] },
  lado: { pos: [42, 140, 560], mira: [42, 92, 0] },
  arriba: { pos: [50, 600, 1], mira: [50, 0, 0] },
};

/* ------------------------------------------------------------------ texturas */
export interface ColoresMesa { fondo: string; linea: string; guia: string }

function texturaPlancha({ fondo, linea, guia }: ColoresMesa) {
  const c = document.createElement("canvas");
  c.width = c.height = 2048;
  const g = c.getContext("2d")!;
  const px = 2048 / 600; // la plancha mide 600 mm
  g.fillStyle = fondo;
  g.fillRect(0, 0, 2048, 2048);
  g.strokeStyle = linea;
  for (let mm = 0; mm <= 600; mm += 10) {
    const fuerte = mm % 50 === 0;
    g.globalAlpha = fuerte ? 1 : 0.37;
    g.lineWidth = fuerte ? 3 : 1.5;
    g.beginPath(); g.moveTo(mm * px, 0); g.lineTo(mm * px, 2048); g.stroke();
    g.beginPath(); g.moveTo(0, mm * px); g.lineTo(2048, mm * px); g.stroke();
  }
  // Transportador amarillo alrededor de la base, como las guías de una plancha de corte.
  const cx = 300 * px, cy = 300 * px;
  g.strokeStyle = g.fillStyle = guia;
  g.globalAlpha = 0.6;
  g.font = `600 ${11 * px}px -apple-system, Segoe UI, sans-serif`;
  g.textAlign = "center";
  g.textBaseline = "middle";
  for (let a = 0; a <= 180; a += 15) {
    const r1 = RADIO_GUIA * px, r2 = (a % 45 === 0 ? 215 : 190) * px;
    const x = Math.cos(rad(a)), y = Math.sin(rad(a));
    g.lineWidth = a % 45 === 0 ? 3 : 1.6;
    g.setLineDash(a % 45 === 0 ? [] : [10, 14]);
    g.beginPath(); g.moveTo(cx + x * r1, cy - y * r1); g.lineTo(cx + x * r2, cy - y * r2); g.stroke();
    if (a % 45 === 0) { g.globalAlpha = 0.9; g.fillText(`${a}°`, cx + x * 232 * px, cy - y * 232 * px); g.globalAlpha = 0.6; }
  }
  g.setLineDash([]);
  g.lineWidth = 2.5;
  for (const r of [RADIO_GUIA, 150]) { g.beginPath(); g.arc(cx, cy, r * px, Math.PI, 0); g.stroke(); }
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 8;
  return t;
}

/* ------------------------------------------------------------------ escena */
export interface Escena {
  poner(pos: Pose, objetivo: Pose | null, lim: Limites): void;
  vista(nombre: NombreVista): void;
  tema(oscuro: boolean): void;
  /** Cambia los colores de la mesa (fondo, cuadrícula y transportador). */
  mesa(colores: ColoresMesa): void;
  /** Vuelve a leer `--vista-arriba`, `-derecha`, `-abajo` e `-izquierda`: los píxeles que tapan los paneles. */
  encajar(): void;
  destruir(): void;
}

/** `alFallar` avisa si no se pudieron cargar las piezas, para mostrar el dibujo plano. */
export function crearEscena(contenedor: HTMLElement, alFallar?: () => void): Escena {
  const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: "high-performance" });
  renderer.setClearColor(0x000000, 0);
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFShadowMap;
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.05;
  Object.assign(renderer.domElement.style, { display: "block", width: "100%", height: "100%" });
  contenedor.append(renderer.domElement);

  const escena = new THREE.Scene();
  escena.background = null;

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

  escena.add(new THREE.HemisphereLight(0xffffff, 0x7d9a8c, 1.6));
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
    new THREE.MeshStandardMaterial({ roughness: 0.92 }));
  // Orientar la plancha para que cada marca del transportador coincida con el ángulo
  // de la base: 90° al frente (+X), 0° a la derecha (+Z), 180° a la izquierda (−Z).
  plancha.setRotationFromMatrix(new THREE.Matrix4().makeBasis(
    new THREE.Vector3(0, 0, 1), new THREE.Vector3(1, 0, 0), new THREE.Vector3(0, 1, 0)));
  plancha.receiveShadow = true;
  escena.add(plancha);
  // Sombra suave alrededor de la plancha, sobre la hoja.
  const sombraPiso = new THREE.Mesh(new THREE.PlaneGeometry(1400, 1400), new THREE.ShadowMaterial({ opacity: 0.12 }));
  sombraPiso.rotation.x = -Math.PI / 2;
  sombraPiso.position.y = -0.5;
  sombraPiso.receiveShadow = true;
  escena.add(sombraPiso);

  let real: Brazo | null = null, fantasma: Brazo | null = null;
  cargarPiezas().then((piezas) => {
    if (!vivo) return;
    real = brazoReal(piezas, crearMateriales());
    fantasma = brazoFantasma(piezas);
    fantasma.raiz.visible = false;
    real.poner(mostrado ?? EN_REPOSO, limites);
    escena.add(real.raiz, fantasma.raiz);
  }).catch(() => { if (vivo) alFallar?.(); });

  // La vista se suaviza entre lecturas del firmware (10 por segundo) para que el movimiento se vea continuo.
  let mostrado: Pose | null = null, informado: Pose | null = null, objetivo: Pose | null = null;
  let limites: Limites | null = null;
  let viaje: { t0: number; desdePos: THREE.Vector3; haciaPos: THREE.Vector3; desdeMira: THREE.Vector3; haciaMira: THREE.Vector3 } | null = null;
  let vivo = true;

  function tamano() {
    const { clientWidth: W, clientHeight: H } = contenedor;
    if (!W || !H) return;
    renderer.setSize(W, H, false);
    // El robot se encuadra en la parte libre del lienzo; la mesa sigue por debajo de los paneles.
    const estilo = getComputedStyle(contenedor), tapa = (lado: string) => parseFloat(estilo.getPropertyValue(`--vista-${lado}`)) || 0;
    const izq = tapa("izquierda"), arr = tapa("arriba");
    const w = Math.max(80, W - izq - tapa("derecha")), h = Math.max(80, H - arr - tapa("abajo"));
    camara.setViewOffset(w, h, -izq, -arr, W, H);
    camara.aspect = w / h;
    // En pantallas angostas (celular) se abre el ángulo vertical para mantener el horizontal
    // y que el brazo siga entrando completo.
    const ANCHO_REF = 1.6;
    camara.fov = camara.aspect >= ANCHO_REF ? 34
      : THREE.MathUtils.radToDeg(2 * Math.atan(Math.tan(THREE.MathUtils.degToRad(17)) * ANCHO_REF / camara.aspect));
    camara.updateProjectionMatrix();
  }
  const observador = new ResizeObserver(tamano);
  observador.observe(contenedor);
  tamano();

  let anterior = performance.now();
  function cuadro(ahora: number) {
    if (!vivo) return;
    const dt = Math.min(0.1, (ahora - anterior) / 1000);
    anterior = ahora;
    if (informado) {
      if (!mostrado) mostrado = { ...informado };
      const k = 1 - Math.exp(-dt / 0.09);
      for (const a of Object.keys(informado) as (keyof Pose)[]) mostrado[a] += (informado[a] - mostrado[a]) * k;
      real?.poner(mostrado, limites);
    }
    if (objetivo && informado && fantasma) {
      const o = objetivo, inf = informado;
      const distinto = (Object.keys(o) as (keyof Pose)[]).some((a) => Math.abs(o[a] - inf[a]) > 0.5);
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
    tema(oscuro) {
      renderer.toneMappingExposure = oscuro ? 0.95 : 1.05;
      (sombraPiso.material as THREE.ShadowMaterial).opacity = oscuro ? 0.3 : 0.12;
    },
    mesa(colores) {
      plancha.material.map?.dispose();
      plancha.material.map = texturaPlancha(colores);
      plancha.material.needsUpdate = true;
    },
    encajar: tamano,
    destruir() {
      vivo = false;
      plancha.material.map?.dispose();
      observador.disconnect();
      controles.dispose();
      escena.traverse((o) => {
        if (!(o instanceof THREE.Mesh)) return;
        o.geometry.dispose();
        for (const m of [o.material].flat() as THREE.Material[]) m.dispose();
      });
      renderer.dispose();
      renderer.domElement.remove();
    },
  };
}
