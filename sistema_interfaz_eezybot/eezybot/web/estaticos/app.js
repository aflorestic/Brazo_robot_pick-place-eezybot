"use strict";
/* Banco EEZYbot — interfaz web. Sin dependencias: habla con el servidor por
   fetch (órdenes) y EventSource (estado, tráfico y pruebas en vivo). */

const ARTS = ["BASE", "BRAZO", "ANTEBRAZO", "GRIPPER"];
const NOMBRES = { BASE: "Base", BRAZO: "Brazo", ANTEBRAZO: "Antebrazo", GRIPPER: "Gripper" };
const SVGNS = "http://www.w3.org/2000/svg";
// Una identidad por articulación (paleta validada para daltonismo): control, gráfica y 3D.
const COLOR = { BASE: "#2a78d6", BRAZO: "#eb6834", ANTEBRAZO: "#1baf7a", GRIPPER: "#eda100" };
const VENTANA_MS = 30000;

// Geometría del esquema lateral (unidades del SVG, no milímetros).
const HOMBRO = { x: 230, y: 292 };
const L1 = 138;
const L2 = 150;
const ANTEBRAZO_HORIZONTAL = 150; // ángulo del servo con el antebrazo paralelo a la mesa

const $ = (sel) => document.querySelector(sel);
const app = {
  resumen: null,
  lim: null,               // {ART: {min, max, home}}
  pos: null,               // posiciones informadas por el firmware
  moviendo: false,
  detenido: false,
  objetivo: {},            // ángulos pedidos que aún no se alcanzan
  pruebas: [],
  corrida: null,
  ultimos: {},             // último resultado por prueba
  pregunta: null,
  historial: [],
  posHistorial: 0,
  escena: null,            // vista 3D (si el navegador soporta WebGL)
  modo: "3d",
  muestras: [],            // telemetría: {t, pos, obj}
  hover: null,
};

/* ------------------------------------------------------------------ utilidades */
async function api(ruta, cuerpo) {
  const opciones = cuerpo === undefined ? {} : {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(cuerpo),
  };
  let respuesta;
  try {
    respuesta = await fetch(ruta, opciones);
  } catch {
    throw new Error("No hay conexión con el servidor. ¿Sigue abierto `python -m eezybot web`?");
  }
  const datos = await respuesta.json().catch(() => ({}));
  if (!respuesta.ok) throw new Error(datos.error || `Error ${respuesta.status}`);
  return datos;
}

function avisar(texto, tipo = "") {
  const el = document.createElement("div");
  el.className = `aviso ${tipo}`;
  el.textContent = texto;
  $("#avisos").append(el);
  setTimeout(() => el.remove(), tipo === "error" ? 7000 : 4200);
  while ($("#avisos").children.length > 4) $("#avisos").firstChild.remove();
}

async function orden(ruta, cuerpo, boton) {
  if (boton) boton.setAttribute("aria-busy", "true");
  try {
    return await api(ruta, cuerpo ?? {});
  } catch (e) {
    avisar(e.message, "error");
    throw e;
  } finally {
    if (boton) boton.removeAttribute("aria-busy");
  }
}

const sujetar = (art, v) => Math.max(app.lim[art].min, Math.min(app.lim[art].max, Math.round(v)));
const rad = (g) => (g * Math.PI) / 180;
const conectado = () => !!(app.resumen && app.resumen.conectado);
const libre = () => conectado() && !app.corrida && !app.detenido;
function el(tag, attrs = {}, hijos = []) {
  const e = tag.startsWith("svg:") ? document.createElementNS(SVGNS, tag.slice(4)) : document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "texto") e.textContent = v;
    else if (v !== null && v !== undefined && v !== false) e.setAttribute(k, v === true ? "" : v);
  }
  for (const h of hijos) e.append(h);
  return e;
}

/* ------------------------------------------------------------------ pestañas */
function mostrarPestana(id) {
  for (const tab of document.querySelectorAll('[role="tab"]')) {
    const activa = tab.id === `tab-${id}`;
    tab.setAttribute("aria-selected", String(activa));
    tab.tabIndex = activa ? 0 : -1;
    $(`#${tab.getAttribute("aria-controls")}`).hidden = !activa;
  }
  if (id === "consola") $("#registro").scrollTop = $("#registro").scrollHeight;
}
document.querySelectorAll('[role="tab"]').forEach((tab, i, todas) => {
  tab.addEventListener("click", () => mostrarPestana(tab.id.slice(4)));
  tab.addEventListener("keydown", (e) => {
    if (e.key !== "ArrowRight" && e.key !== "ArrowLeft") return;
    const sig = todas[(i + (e.key === "ArrowRight" ? 1 : todas.length - 1)) % todas.length];
    sig.focus();
    mostrarPestana(sig.id.slice(4));
  });
});

/* ------------------------------------------------------------------ conexión */
function aplicarResumen(r) {
  const antesLim = JSON.stringify(app.lim);
  app.resumen = r;
  app.lim = r.articulaciones;
  if (r.estado) aplicarEstado(r.estado, false);
  else app.pos = null;

  const enlace = $("#enlace");
  if (r.conectado) {
    enlace.dataset.estado = r.simulado ? "sim" : "ok";
    const fw = r.firmware ? ` · firmware v${r.firmware.version}` : "";
    $("#enlace-texto").textContent = (r.simulado ? "Simulador" : r.conexion.replace("puerto ", "")) + fw;
  } else {
    delete enlace.dataset.estado;
    $("#enlace-texto").textContent = "Sin conexión";
    buscarPuertos();
  }
  $("#boton-desconectar").hidden = !r.conectado;
  $("#boton-paro").disabled = !r.conectado;
  $("#conectar").hidden = r.conectado;
  $("#paneles").hidden = !r.conectado;

  if (JSON.stringify(app.lim) !== antesLim) {
    construirArticulaciones();
    construirCalibracion();
  }
  if (r.corrida) aplicarCorrida(r.corrida);
  if (r.pregunta) mostrarPregunta(r.pregunta);
  refrescarControles();
  dibujar();
}

async function buscarPuertos() {
  const lista = $("#lista-puertos");
  try {
    const { puertos, sugerido } = await api("/api/puertos");
    lista.replaceChildren(...puertos.map((p) => el("option", {
      value: p.dispositivo, selected: p.dispositivo === sugerido,
      texto: p.descripcion && p.descripcion !== "n/a" ? `${p.dispositivo} — ${p.descripcion}` : p.dispositivo,
    })));
    $("#nota-puertos").textContent = sugerido
      ? `Arduino encontrado en ${sugerido}.`
      : "No veo ningún Arduino. Revisa que el cable transmita datos (muchos solo cargan) y pulsa Buscar de nuevo.";
    $("#boton-conectar-serie").disabled = puertos.length === 0;
  } catch (e) {
    $("#nota-puertos").textContent = e.message;
  }
}

async function conectar(modo, boton) {
  $("#error-conexion").textContent = "";
  boton.setAttribute("aria-busy", "true");
  try {
    aplicarResumen(await api("/api/conectar", { modo, puerto: modo === "serie" ? $("#lista-puertos").value : null }));
  } catch (e) {
    $("#error-conexion").textContent = e.message;
  } finally {
    boton.removeAttribute("aria-busy");
  }
}
$("#boton-conectar-serie").addEventListener("click", (e) => conectar("serie", e.currentTarget));
$("#boton-conectar-sim").addEventListener("click", (e) => conectar("sim", e.currentTarget));
$("#boton-refrescar").addEventListener("click", buscarPuertos);
$("#boton-desconectar").addEventListener("click", (e) => orden("/api/desconectar", {}, e.currentTarget).catch(() => {}));

/* ------------------------------------------------------------------ estado */
function aplicarEstado(est, redibujar = true) {
  app.pos = est.posiciones;
  app.moviendo = est.moviendo;
  app.detenido = est.detenido;
  for (const art of Object.keys(app.objetivo)) {
    if (Math.abs(app.pos[art] - app.objetivo[art]) <= 1 || app.detenido) delete app.objetivo[art];
  }
  if (!redibujar) return;
  actualizarValores();
  refrescarControles();
  dibujar();
}

function refrescarControles() {
  const puede = libre();
  document.querySelectorAll(".mando button, .mando input, .mando select").forEach((c) => {
    if (c.id !== "boton-habilitar") c.disabled = !puede;
  });
  $("#aviso-detenido").hidden = !(conectado() && app.detenido && !app.corrida);
  const estado = $("#estado-mov");
  if (app.corrida) { estado.textContent = "Pruebas en curso"; estado.dataset.estado = "moviendo"; }
  else if (app.detenido) { estado.textContent = "Detenido"; estado.dataset.estado = "detenido"; }
  else if (app.moviendo) { estado.textContent = "Moviéndose"; estado.dataset.estado = "moviendo"; }
  else { estado.textContent = "En reposo"; estado.dataset.estado = "reposo"; }
  document.querySelectorAll("#filas-calibracion button").forEach((b) => { b.disabled = !puede; });
  $("#boton-ejecutar").disabled = !conectado() || !!app.corrida;
}

/* ------------------------------------------------------------------ mando */
function construirArticulaciones() {
  const cont = $("#articulaciones");
  cont.replaceChildren();
  if (!app.lim) return;
  for (const art of ["BASE", "BRAZO", "ANTEBRAZO"]) {
    const { min, max } = app.lim[art];
    const rango = el("input", { type: "range", min, max, step: 1, id: `rango-${art}`, "aria-label": NOMBRES[art] });
    const menos = el("button", { class: "paso", texto: "−5", "aria-label": `${NOMBRES[art]} menos 5 grados` });
    const mas = el("button", { class: "paso", texto: "+5", "aria-label": `${NOMBRES[art]} más 5 grados` });
    const fila = el("div", { class: "articulacion-fila", style: `--c: ${COLOR[art]}` }, [
      el("span", { class: "etiqueta" }, [el("span", { class: "punto", "aria-hidden": "true" }), NOMBRES[art]]),
      el("output", { class: "valor", id: `valor-${art}`, for: `rango-${art}` }),
      el("div", { class: "deslizador" }, [menos, rango, mas]),
      el("div", { class: "rango-limites" }, [el("span", { texto: `${min}°` }), el("span", { texto: `${max}°` })]),
    ]);
    // En vivo: mientras arrastras, el brazo te sigue (modo seguimiento del firmware).
    rango.addEventListener("input", () => {
      pintarRango(rango);
      seguir({ [art]: Number(rango.value) });
    });
    const paso = (d) => seguir({ [art]: sujetar(art, (app.objetivo[art] ?? app.pos[art]) + d) });
    menos.addEventListener("click", () => paso(-5));
    mas.addEventListener("click", () => paso(5));
    cont.append(fila);
  }
  actualizarValores();
}

function pintarRango(r) {
  const p = ((r.value - r.min) / (r.max - r.min)) * 100;
  r.style.setProperty("--p", `${p}%`);
}

function actualizarValores() {
  if (!app.pos || !app.lim) return;
  for (const art of ["BASE", "BRAZO", "ANTEBRAZO"]) {
    const salida = $(`#valor-${art}`);
    if (!salida) continue;
    salida.innerHTML = `${app.pos[art]}<small>°</small>`;
    const obj = app.objetivo[art];
    if (obj !== undefined && obj !== app.pos[art]) salida.dataset.objetivo = obj;
    else delete salida.dataset.objetivo;
    const rango = $(`#rango-${art}`);
    if (document.activeElement !== rango || obj === undefined) {
      rango.value = obj ?? app.pos[art];
      pintarRango(rango);
    }
    rango.setAttribute("aria-valuetext", `${app.pos[art]} grados`);
  }
  const g = app.pos.GRIPPER;
  $("#valor-gripper").textContent = `${g}°`;
  const abierto = g > (app.lim.GRIPPER.min + app.lim.GRIPPER.max) / 2;
  $("#boton-abrir").setAttribute("aria-pressed", String(abierto));
  $("#boton-cerrar").setAttribute("aria-pressed", String(!abierto));
  document.querySelectorAll(".ahora").forEach((c) => { c.textContent = `${app.pos[c.dataset.art]}°`; });
}

/* Seguimiento en vivo: junta las órdenes y manda una a la vez, tan rápido como responda el robot. */
let poseEnCola = null;
let enVuelo = false;
function seguir(pose) {
  if (!libre()) return;
  Object.assign(app.objetivo, pose);
  poseEnCola = { ...(poseEnCola || {}), ...pose };
  actualizarValores();
  dibujar();
  if (!enVuelo) enviarSeguimiento();
}
async function enviarSeguimiento() {
  if (!poseEnCola) return;
  const pose = poseEnCola;
  poseEnCola = null;
  enVuelo = true;
  try {
    await api("/api/seguir", { pose });
  } catch (e) {
    avisar(e.message, "error");
    for (const art of Object.keys(pose)) delete app.objetivo[art];
    actualizarValores();
    dibujar();
  } finally {
    enVuelo = false;
    if (poseEnCola) setTimeout(enviarSeguimiento, 40);
  }
}

async function mover(pose) {
  if (!libre()) return;
  Object.assign(app.objetivo, pose);
  actualizarValores();
  dibujar();
  try {
    await orden("/api/mover", { pose });
  } catch {
    for (const art of Object.keys(pose)) delete app.objetivo[art];
    actualizarValores();
    dibujar();
  }
}

$("#boton-abrir").addEventListener("click", (e) => orden("/api/gripper", { abrir: true }, e.currentTarget).catch(() => {}));
$("#boton-cerrar").addEventListener("click", (e) => orden("/api/gripper", { abrir: false }, e.currentTarget).catch(() => {}));
$("#boton-home").addEventListener("click", (e) => orden("/api/home", {}, e.currentTarget).catch(() => {}));
$("#velocidad").addEventListener("change", (e) => orden("/api/velocidad", { grados_s: Number(e.target.value) }).catch(() => {}));
$("#boton-habilitar").addEventListener("click", (e) => orden("/api/habilitar", {}, e.currentTarget).catch(() => {}));

async function parar() {
  if (!conectado()) return;
  try {
    await api("/api/parar", {});
    avisar("Parada de emergencia: servos sueltos.");
  } catch (e) {
    avisar(e.message, "error");
  }
}
$("#boton-paro").addEventListener("click", parar);
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape" && !e.repeat) { e.preventDefault(); parar(); }
});

/* ------------------------------------------------------------------ dibujo */
function cinematica(p) {
  const t1 = rad(p.BRAZO);
  const codo = { x: HOMBRO.x + L1 * Math.cos(t1), y: HOMBRO.y - L1 * Math.sin(t1) };
  const t2 = rad(p.ANTEBRAZO - ANTEBRAZO_HORIZONTAL);
  const punta = { x: codo.x + L2 * Math.cos(t2), y: codo.y - L2 * Math.sin(t2) };
  return { codo, punta, t2 };
}

function arco(cx, cy, r, desde, hasta) {
  const [a, b] = desde <= hasta ? [desde, hasta] : [hasta, desde];
  const p = (g) => `${(cx + r * Math.cos(rad(g))).toFixed(1)} ${(cy - r * Math.sin(rad(g))).toFixed(1)}`;
  return `M ${p(a)} A ${r} ${r} 0 ${b - a > 180 ? 1 : 0} 0 ${p(b)}`;
}

function dibujarBrazo(g, p, fantasma) {
  const { codo, punta, t2 } = cinematica(p);
  const abre = app.lim ? ((p.GRIPPER - app.lim.GRIPPER.min) / Math.max(1, app.lim.GRIPPER.max - app.lim.GRIPPER.min)) * 26 + 9 : 12;
  const mordaza = (signo) => {
    const a = t2 + rad(signo * abre);
    return `M ${punta.x} ${punta.y} L ${punta.x + 38 * Math.cos(a)} ${punta.y - 38 * Math.sin(a)}`;
  };
  const hijos = [];
  if (!fantasma) {
    hijos.push(
      el("svg:rect", { class: "pedestal", x: HOMBRO.x - 62, y: HOMBRO.y + 40, width: 124, height: 30, rx: 5 }),
      el("svg:rect", { class: "pedestal", x: HOMBRO.x - 26, y: HOMBRO.y + 8, width: 52, height: 34, rx: 4 }),
      el("svg:line", { class: "eslabon-borde", x1: HOMBRO.x, y1: HOMBRO.y, x2: codo.x, y2: codo.y, "stroke-width": 26 }),
      el("svg:line", { class: "eslabon-borde", x1: codo.x, y1: codo.y, x2: punta.x, y2: punta.y, "stroke-width": 20 }),
    );
  }
  hijos.push(
    el("svg:line", { class: "eslabon", x1: HOMBRO.x, y1: HOMBRO.y, x2: codo.x, y2: codo.y, "stroke-width": fantasma ? 4 : 22 }),
    el("svg:line", { class: "eslabon", x1: codo.x, y1: codo.y, x2: punta.x, y2: punta.y, "stroke-width": fantasma ? 4 : 16 }),
    el("svg:path", { class: "mordaza", d: mordaza(1) + " " + mordaza(-1) }),
  );
  if (!fantasma) {
    hijos.push(
      el("svg:circle", { class: "articulacion", cx: HOMBRO.x, cy: HOMBRO.y, r: 15 }),
      el("svg:circle", { class: "asa", cx: codo.x, cy: codo.y, r: 13, "data-art": "BRAZO", tabindex: 0, role: "slider",
        "aria-label": "Brazo: arrastra o usa las flechas", "aria-valuenow": p.BRAZO }),
      el("svg:circle", { class: "asa", cx: punta.x, cy: punta.y, r: 11, "data-art": "ANTEBRAZO", tabindex: 0, role: "slider",
        "aria-label": "Antebrazo: arrastra o usa las flechas", "aria-valuenow": p.ANTEBRAZO }),
    );
  }
  g.replaceChildren(...hijos);
}

function dibujarGuias() {
  const g = $("#guias-angulo");
  const hijos = [];
  for (const a of [30, 60, 90, 120, 150]) {
    const x = HOMBRO.x + 200 * Math.cos(rad(a));
    const y = HOMBRO.y - 200 * Math.sin(rad(a));
    hijos.push(el("svg:line", { x1: HOMBRO.x, y1: HOMBRO.y, x2: x, y2: y }));
    hijos.push(el("svg:text", { x: HOMBRO.x + 218 * Math.cos(rad(a)), y: HOMBRO.y - 218 * Math.sin(rad(a)) + 4,
      "text-anchor": "middle", texto: `${a}°` }));
  }
  hijos.push(el("svg:line", { x1: 20, y1: HOMBRO.y + 70, x2: 620, y2: HOMBRO.y + 70 }));
  g.replaceChildren(...hijos);
}

function dibujarVistaSuperior(base, objetivoBase) {
  const R = 54;
  const g = $("#vista-superior");
  const punto = (a, r) => [r * Math.cos(rad(a)), -r * Math.sin(rad(a))];
  const hijos = [
    el("svg:path", { class: "dial", d: `M ${-R - 10} 0 A ${R + 10} ${R + 10} 0 0 1 ${R + 10} 0 Z`, "data-art": "BASE" }),
  ];
  for (const a of [0, 45, 90, 135, 180]) {
    const [x1, y1] = punto(a, R - 2);
    const [x2, y2] = punto(a, R + 8);
    hijos.push(el("svg:line", { class: "marca-dial", x1, y1, x2, y2 }));
  }
  if (objetivoBase !== undefined && objetivoBase !== base) {
    const [x, y] = punto(objetivoBase, R - 6);
    hijos.push(el("svg:line", { class: "aguja-fantasma", x1: 0, y1: 0, x2: x, y2: y }));
  }
  const [x, y] = punto(base, R - 8);
  hijos.push(
    el("svg:line", { class: "aguja", x1: 0, y1: 0, x2: x, y2: y }),
    el("svg:circle", { cx: 0, cy: 0, r: 6, fill: "#f2d24b" }),
    el("svg:text", { x: R + 12, y: 14, texto: "0°" }),
    el("svg:text", { x: -R - 30, y: 14, texto: "180°" }),
    el("svg:text", { class: "titulo", x: -36, y: 32, texto: `Base ${base}°` }),
    el("svg:text", { x: -36, y: 47, texto: "vista superior" }),
  );
  g.replaceChildren(...hijos);
}

function dibujar() {
  if (!app.pos || !app.lim) return;
  const p = app.pos;
  const objetivo = { ...p, ...app.objetivo };
  if (app.escena) app.escena.poner(p, objetivo, app.lim);
  if (app.modo !== "plano") return;
  const hayFantasma = ARTS.some((a) => objetivo[a] !== p[a]);
  dibujarBrazo($("#brazo-real"), p, false);
  $("#brazo-fantasma").hidden = !hayFantasma;
  if (hayFantasma) dibujarBrazo($("#brazo-fantasma"), objetivo, true);

  const { codo, t2 } = cinematica(p);
  const t2g = (t2 * 180) / Math.PI;
  $("#arcos").replaceChildren(
    el("svg:path", { d: arco(HOMBRO.x, HOMBRO.y, 48, 0, p.BRAZO) }),
    el("svg:text", { x: HOMBRO.x + 58, y: HOMBRO.y - 10, texto: `Brazo ${p.BRAZO}°` }),
    el("svg:line", { x1: codo.x, y1: codo.y, x2: codo.x + 48, y2: codo.y, stroke: "#f2d24b", "stroke-dasharray": "3 4", "stroke-width": 1.4 }),
    el("svg:path", { d: arco(codo.x, codo.y, 36, 0, t2g) }),
    el("svg:text", { x: codo.x + 14, y: codo.y + (t2g > 0 ? 26 : -20), texto: `Antebrazo ${p.ANTEBRAZO}°` }),
  );
  dibujarVistaSuperior(p.BASE, objetivo.BASE);
}

// Arrastrar las asas del dibujo y el dial de la base.
(function () {
  const svg = $("#dibujo");
  const aSvg = (e) => {
    const pt = svg.createSVGPoint();
    pt.x = e.clientX;
    pt.y = e.clientY;
    return pt.matrixTransform(svg.getScreenCTM().inverse());
  };
  const angulo = (art, q) => {
    if (art === "BRAZO") return (Math.atan2(HOMBRO.y - q.y, q.x - HOMBRO.x) * 180) / Math.PI;
    if (art === "ANTEBRAZO") {
      const { codo } = cinematica(app.pos);
      return (Math.atan2(codo.y - q.y, q.x - codo.x) * 180) / Math.PI + ANTEBRAZO_HORIZONTAL;
    }
    const cx = 540, cy = 92; // centro del dial
    return (Math.atan2(cy - q.y, q.x - cx) * 180) / Math.PI;
  };
  let activo = null;
  svg.addEventListener("pointerdown", (e) => {
    const art = e.target.dataset && e.target.dataset.art;
    if (!art || !libre()) return;
    activo = { art, objetivo: e.target };
    e.target.classList.add("arrastrando");
    svg.setPointerCapture(e.pointerId);
    e.preventDefault();
  });
  svg.addEventListener("pointermove", (e) => {
    if (!activo) return;
    let a = angulo(activo.art, aSvg(e));
    if (activo.art === "BASE" && a < -90) a += 360; // debajo del dial: seguir el lado más cercano
    const valor = sujetar(activo.art, a);
    if (valor !== app.objetivo[activo.art]) seguir({ [activo.art]: valor });
  });
  const soltar = () => {
    if (!activo) return;
    activo.objetivo.classList.remove("arrastrando");
    activo = null;
  };
  svg.addEventListener("pointerup", soltar);
  svg.addEventListener("pointercancel", soltar);
  svg.addEventListener("keydown", (e) => {
    const art = e.target.dataset && e.target.dataset.art;
    if (!art || !libre()) return;
    const d = { ArrowUp: 2, ArrowRight: 2, ArrowDown: -2, ArrowLeft: -2 }[e.key];
    if (!d) return;
    e.preventDefault();
    seguir({ [art]: sujetar(art, (app.objetivo[art] ?? app.pos[art]) + (e.shiftKey ? d * 5 : d)) });
  });
})();

/* ------------------------------------------------------------------ vista 3D */
const modoPreferido = () => localStorage.getItem("eezybot-vista") || "3d";
function ponerModo(elegido, guardar = true) {
  if (guardar) localStorage.setItem("eezybot-vista", elegido);
  const modo = elegido === "3d" && !app.escena ? "plano" : elegido; // sin WebGL, plano
  app.modo = modo;
  $("#escenario").dataset.modo = modo;
  $("#lienzo3d").hidden = modo !== "3d";
  $("#plano").hidden = modo !== "plano";
  document.querySelectorAll("[data-modo]").forEach((b) => {
    if (b.tagName === "BUTTON") b.setAttribute("aria-pressed", String(b.dataset.modo === modo));
  });
  $("#pista").textContent = modo === "3d"
    ? "Arrastra para girar la cámara · rueda para acercar · clic derecho para desplazar"
    : "Arrastra los círculos blancos para mover el brazo y el antebrazo";
  dibujar();
}
document.querySelectorAll("button[data-modo]").forEach((b) => b.addEventListener("click", () => ponerModo(b.dataset.modo)));
document.querySelectorAll("button[data-vista]").forEach((b) => b.addEventListener("click", () => app.escena && app.escena.vista(b.dataset.vista)));

function iniciar3D() {
  if (app.escena || !window.Escena3D) return;
  try {
    app.escena = window.Escena3D.crear($("#lienzo3d"));
  } catch (e) {
    avisar("Este navegador no pudo iniciar la vista 3D; uso la vista plana.", "error");
  }
  ponerModo(modoPreferido(), false);
}
window.addEventListener("escena3d-lista", iniciar3D);

/* ------------------------------------------------------------------ telemetría */
function construirLeyenda() {
  $("#leyenda").replaceChildren(...ARTS.map((art) => el("li", { style: `--c: ${COLOR[art]}` }, [
    el("i", { "aria-hidden": "true" }), NOMBRES[art], el("b", { id: `ley-${art}`, texto: "—" }),
  ])));
}

function muestrear() {
  if (!app.pos) return;
  const t = performance.now();
  app.muestras.push({ t, pos: { ...app.pos }, obj: { ...app.pos, ...app.objetivo } });
  while (app.muestras.length && app.muestras[0].t < t - VENTANA_MS - 1000) app.muestras.shift();
  for (const art of ARTS) $(`#ley-${art}`).textContent = `${app.pos[art]}°`;
  if (!$("#panel-control").hidden) graficar();
}

function graficar() {
  const lienzo = $("#grafica");
  const caja = lienzo.getBoundingClientRect();
  if (!caja.width) return;
  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  if (lienzo.width !== Math.round(caja.width * dpr) || lienzo.height !== Math.round(caja.height * dpr)) {
    lienzo.width = Math.round(caja.width * dpr);
    lienzo.height = Math.round(caja.height * dpr);
  }
  const g = lienzo.getContext("2d");
  g.setTransform(dpr, 0, 0, dpr, 0, 0);
  const W = caja.width, H = caja.height;
  const m = { izq: 40, der: 12, arr: 8, aba: 22 };
  const ancho = W - m.izq - m.der, alto = H - m.arr - m.aba;
  const ahora = performance.now();
  const x = (t) => m.izq + ancho * (1 - (ahora - t) / VENTANA_MS);
  const y = (v) => m.arr + alto * (1 - v / 180);
  g.clearRect(0, 0, W, H);

  // Rejilla y ejes, discretos.
  g.font = "11px -apple-system, Segoe UI, sans-serif";
  g.fillStyle = "#6d7871";
  g.strokeStyle = "#e4e8e5";
  g.lineWidth = 1;
  g.textAlign = "right";
  g.textBaseline = "middle";
  for (const v of [0, 45, 90, 135, 180]) {
    g.beginPath(); g.moveTo(m.izq, Math.round(y(v)) + 0.5); g.lineTo(W - m.der, Math.round(y(v)) + 0.5); g.stroke();
    g.fillText(`${v}°`, m.izq - 8, y(v));
  }
  g.textAlign = "center";
  g.textBaseline = "top";
  for (const s of [30, 20, 10, 0]) g.fillText(s ? `−${s} s` : "ahora", x(ahora - s * 1000), H - m.aba + 6);

  const pts = app.muestras.filter((p) => p.t >= ahora - VENTANA_MS);
  if (pts.length > 1) {
    g.save();
    g.beginPath(); g.rect(m.izq, 0, ancho, H); g.clip();
    for (const art of ARTS) {
      // Objetivo (punteado) solo donde difiere de la posición.
      g.setLineDash([4, 4]); g.lineWidth = 1.5; g.strokeStyle = COLOR[art]; g.globalAlpha = 0.6;
      g.beginPath();
      let dibujando = false;
      for (const p of pts) {
        if (Math.abs(p.obj[art] - p.pos[art]) > 0.5) {
          if (!dibujando) { g.moveTo(x(p.t), y(p.obj[art])); dibujando = true; } else g.lineTo(x(p.t), y(p.obj[art]));
        } else dibujando = false;
      }
      g.stroke();
      g.setLineDash([]); g.lineWidth = 2; g.globalAlpha = 1;
      g.beginPath();
      pts.forEach((p, i) => (i ? g.lineTo(x(p.t), y(p.pos[art])) : g.moveTo(x(p.t), y(p.pos[art]))));
      g.stroke();
    }
    g.restore();
  }

  // Cruz y ventanita al pasar el mouse.
  const tip = $("#tooltip");
  if (app.hover !== null && pts.length) {
    const tObjetivo = ahora - (1 - (app.hover - m.izq) / ancho) * VENTANA_MS;
    const p = pts.reduce((a, b) => (Math.abs(b.t - tObjetivo) < Math.abs(a.t - tObjetivo) ? b : a));
    const px = x(p.t);
    g.strokeStyle = "#9aa59f"; g.lineWidth = 1;
    g.beginPath(); g.moveTo(Math.round(px) + 0.5, m.arr); g.lineTo(Math.round(px) + 0.5, m.arr + alto); g.stroke();
    for (const art of ARTS) {
      g.beginPath(); g.arc(px, y(p.pos[art]), 4.5, 0, Math.PI * 2);
      g.fillStyle = COLOR[art]; g.fill();
      g.lineWidth = 2; g.strokeStyle = "#fff"; g.stroke();
    }
    tip.replaceChildren(
      el("span", { class: "cuando", texto: `hace ${((ahora - p.t) / 1000).toFixed(1)} s` }),
      ...ARTS.map((art) => el("span", { class: "fila", style: `--c: ${COLOR[art]}` }, [
        el("i"), NOMBRES[art], el("b", { texto: `${p.pos[art]}°` }),
      ])),
    );
    tip.hidden = false;
    tip.style.left = `${Math.min(Math.max(px + 14, 0), W - 170)}px`;
  } else tip.hidden = true;
}
$("#grafica").addEventListener("pointermove", (e) => { app.hover = e.offsetX; graficar(); });
$("#grafica").addEventListener("pointerleave", () => { app.hover = null; graficar(); });

/* ------------------------------------------------------------------ pruebas */
const OJO = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12Z" fill="none" stroke="currentColor" stroke-width="2"/><circle cx="12" cy="12" r="3" fill="currentColor"/></svg>';

function construirPruebas() {
  const lista = $("#lista-pruebas");
  lista.replaceChildren(...app.pruebas.map((p) => {
    const nombre = el("span", { class: "prueba-nombre" });
    nombre.innerHTML = p.requiere_operador ? `${OJO}` : "";
    nombre.prepend(document.createTextNode(p.nombre + " "));
    if (p.requiere_operador) nombre.title = "Te pregunta lo que solo se ve mirando el brazo";
    return el("li", { class: "prueba", id: `prueba-${p.id}` }, [
      el("input", { type: "checkbox", checked: true, value: p.id, "aria-label": p.nombre }),
      nombre,
      el("span", { class: "insignia", hidden: true }),
      el("span", { class: "prueba-desc", texto: p.descripcion }),
      el("span", { class: "prueba-detalle", hidden: true }),
    ]);
  }));
  lista.addEventListener("change", sincronizarMarcar);
  sincronizarMarcar();
}

function sincronizarMarcar() {
  const casillas = [...document.querySelectorAll("#lista-pruebas input")];
  const n = casillas.filter((c) => c.checked).length;
  $("#marcar-todas").checked = n === casillas.length;
  $("#marcar-todas").indeterminate = n > 0 && n < casillas.length;
  $("#boton-ejecutar").textContent = n === casillas.length ? "Ejecutar las 9 pruebas" : `Ejecutar ${n} prueba${n === 1 ? "" : "s"}`;
  $("#boton-ejecutar").disabled = n === 0 || !conectado() || !!app.corrida;
}
$("#marcar-todas").addEventListener("change", (e) => {
  document.querySelectorAll("#lista-pruebas input").forEach((c) => { c.checked = e.target.checked; });
  sincronizarMarcar();
});

function pintarPrueba(id, veredicto, detalle, actual) {
  const fila = $(`#prueba-${id}`);
  if (!fila) return;
  const insignia = fila.querySelector(".insignia");
  const textos = { PASS: "PASS", FAIL: "FAIL", ERROR: "ERROR", OMITIDA: "OMITIDA", CORRIENDO: "EN CURSO", COLA: "EN COLA" };
  insignia.hidden = !veredicto;
  insignia.className = `insignia ${veredicto || ""}`;
  insignia.textContent = textos[veredicto] || "";
  const det = fila.querySelector(".prueba-detalle");
  det.hidden = !detalle;
  det.textContent = detalle || "";
  fila.dataset.veredicto = veredicto || "";
  fila.dataset.actual = String(!!actual);
}

function aplicarCorrida(c) {
  app.corrida = c;
  const hechas = Object.fromEntries(c.hechas.map((r) => [r.id, r]));
  for (const p of app.pruebas) {
    if (hechas[p.id]) pintarPrueba(p.id, hechas[p.id].veredicto, hechas[p.id].detalle, false);
    else if (c.actual === p.id) pintarPrueba(p.id, "CORRIENDO", "", true);
    else if (c.ids.includes(p.id)) pintarPrueba(p.id, "COLA", "", false);
    else pintarPrueba(p.id, null, "", false);
  }
  const actual = app.pruebas.find((p) => p.id === c.actual);
  $("#progreso").textContent = c.cancelando ? "Cancelando…"
    : `${c.hechas.length} de ${c.ids.length} listas${actual ? ` · ahora: ${actual.nombre}` : ""}`;
  $("#boton-ejecutar").hidden = true;
  $("#boton-cancelar").hidden = false;
  $("#boton-cancelar").disabled = !!c.cancelando;
  $("#pastilla-corrida").hidden = false;
  document.querySelectorAll("#lista-pruebas input, #marcar-todas, #sin-preguntas, .ajustes input").forEach((x) => { x.disabled = true; });
  refrescarControles();
}

function terminarCorrida(datos) {
  app.corrida = null;
  for (const r of datos.resultados) app.ultimos[r.id] = r;
  const cuenta = (v) => datos.resultados.filter((r) => r.veredicto === v).length;
  const malas = cuenta("FAIL") + cuenta("ERROR");
  $("#progreso").textContent = datos.resultados.length
    ? `${malas ? "Con problemas" : "Todo aprobado"}: ${cuenta("PASS")} PASS · ${cuenta("FAIL")} FAIL · ${cuenta("ERROR")} ERROR · ${cuenta("OMITIDA")} omitidas`
    : "Corrida cancelada antes de empezar.";
  for (const p of app.pruebas) {
    const r = datos.resultados.find((x) => x.id === p.id);
    pintarPrueba(p.id, r ? r.veredicto : null, r ? r.detalle : "", false);
  }
  $("#boton-ejecutar").hidden = false;
  $("#boton-cancelar").hidden = true;
  $("#pastilla-corrida").hidden = true;
  document.querySelectorAll("#lista-pruebas input, #marcar-todas, #sin-preguntas, .ajustes input").forEach((x) => { x.disabled = false; });
  ocultarPregunta();
  sincronizarMarcar();
  refrescarControles();
  cargarReportes();
  if (!datos.resultados.length) avisar("La corrida no llegó a ejecutar ninguna prueba.", "error");
  else avisar(malas ? `Corrida terminada con ${malas} prueba(s) con problemas.` : "Corrida terminada: todo aprobado.", malas ? "error" : "");
}

$("#boton-ejecutar").addEventListener("click", async (e) => {
  const ids = [...document.querySelectorAll("#lista-pruebas input:checked")].map((c) => c.value);
  const resistencia = Number($("#op-resistencia").value);
  const ciclos = Number($("#op-gripper").value);
  if (!(resistencia > 0) || !(ciclos >= 1)) {
    avisar("Revisa los minutos de resistencia y los ciclos del gripper.", "error");
    return;
  }
  try {
    aplicarCorrida(await orden("/api/pruebas/ejecutar", {
      ids, automatico: $("#sin-preguntas").checked,
      opciones: { resistencia_minutos: resistencia, gripper_ciclos: Math.round(ciclos) },
    }, e.currentTarget));
  } catch { /* el aviso ya se mostró */ }
});
$("#boton-cancelar").addEventListener("click", (e) => orden("/api/pruebas/cancelar", {}, e.currentTarget).catch(() => {}));

/* Preguntas al operador: una franja sobre la lista, no una ventana modal */
function mostrarPregunta(p) {
  app.pregunta = p;
  $("#pregunta-texto").textContent = p.texto;
  const acciones = $("#pregunta-acciones");
  const responder = async (valor, boton) => {
    try {
      await orden("/api/pruebas/responder", { valor }, boton);
    } catch { /* aviso mostrado */ }
  };
  if (p.tipo === "confirmar") {
    const si = el("button", { class: "boton primario", texto: "Sí" });
    const no = el("button", { class: "boton peligro", texto: "No" });
    si.addEventListener("click", () => responder(true, si));
    no.addEventListener("click", () => responder(false, no));
    acciones.replaceChildren(si, no);
  } else if (p.tipo === "numero") {
    const campo = el("input", { type: "number", min: 0, step: 0.5, "aria-label": "Respuesta en milímetros", placeholder: "mm" });
    const enviar = el("button", { class: "boton primario", texto: "Enviar" });
    const ir = () => responder(campo.value, enviar);
    enviar.addEventListener("click", ir);
    campo.addEventListener("keydown", (e) => { if (e.key === "Enter") ir(); });
    acciones.replaceChildren(campo, enviar);
  } else {
    const listo = el("button", { class: "boton primario", texto: "Listo, seguir" });
    listo.addEventListener("click", () => responder(true, listo));
    acciones.replaceChildren(listo);
  }
  $("#pregunta").hidden = false;
  mostrarPestana("pruebas");
  const primero = acciones.querySelector("input, button");
  if (primero) primero.focus();
}
function ocultarPregunta() {
  app.pregunta = null;
  $("#pregunta").hidden = true;
}

/* Reportes */
async function cargarReportes() {
  const lista = $("#lista-reportes");
  let reportes = [];
  try { reportes = await api("/api/reportes"); } catch { return; }
  if (!reportes.length) {
    lista.replaceChildren(el("li", { class: "vacio", texto: "Aún no hay corridas. Cuando ejecutes pruebas, cada una queda guardada aquí." }));
    return;
  }
  const fmt = new Intl.DateTimeFormat("es", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
  dibujarHistorial(reportes.slice(0, 14).reverse(), fmt);
  lista.replaceChildren(...reportes.slice(0, 30).map((r) => {
    const res = r.resumen || {};
    const enlace = (archivo, texto) => el("a", { href: `/reportes/${encodeURIComponent(r.nombre)}/${archivo}`, target: "_blank", rel: "noopener", texto });
    return el("li", { class: "reporte-item" }, [
      el("span", { class: "fecha", texto: r.fecha ? fmt.format(new Date(r.fecha)) : r.nombre }),
      el("span", { class: `insignia ${r.aprobado ? "PASS" : "FAIL"}`, texto: r.aprobado ? "APROBADO" : "CON FALLAS" }),
      el("span", { class: "cuenta", texto: `${res.PASS ?? 0} PASS · ${(res.FAIL ?? 0) + (res.ERROR ?? 0)} con problemas · ${r.conexion || ""}` }),
      el("span", { class: "enlaces" }, [enlace("reporte.md", "Reporte"), enlace("resultados.csv", "CSV"), enlace("protocolo.log", "Tráfico")]),
    ]);
  }));
}

function dibujarHistorial(corridas, fmt) {
  const svg = $("#historial");
  const W = 300, H = 110, abajo = 96, gap = 6;
  svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
  const maximo = Math.max(1, ...corridas.map((c) => Object.values(c.resumen || {}).reduce((a, b) => a + b, 0)));
  const anchoBarra = Math.min(26, (W - gap * (corridas.length - 1)) / Math.max(1, corridas.length));
  const colores = { PASS: "#1d7445", FAIL: "#b8261f", ERROR: "#d48a00", OMITIDA: "#b9c1bc" };
  const hijos = [el("svg:line", { x1: 0, x2: W, y1: abajo + 0.5, y2: abajo + 0.5, stroke: "#d6dbd7" })];
  corridas.forEach((c, i) => {
    const r = c.resumen || {};
    let yAcum = abajo;
    const x0 = i * (anchoBarra + gap);
    const titulo = `${c.fecha ? fmt.format(new Date(c.fecha)) : c.nombre}: ${r.PASS ?? 0} PASS, ${r.FAIL ?? 0} FAIL, ${r.ERROR ?? 0} ERROR, ${r.OMITIDA ?? 0} omitidas`;
    for (const v of ["PASS", "OMITIDA", "ERROR", "FAIL"]) {
      const n = r[v] || 0;
      if (!n) continue;
      const h = (n / maximo) * (abajo - 6);
      yAcum -= h;
      hijos.push(el("svg:rect", { x: x0, y: yAcum + 1, width: anchoBarra, height: Math.max(1, h - 2), rx: 3, fill: colores[v] }, [el("svg:title", { texto: titulo })]));
    }
  });
  svg.replaceChildren(...hijos);
  $("#historial-caja").hidden = corridas.length === 0;
}

/* ------------------------------------------------------------------ calibración */
let calEditada = false;
function construirCalibracion() {
  const cuerpo = $("#filas-calibracion");
  if (!app.lim) return;
  cuerpo.replaceChildren(...ARTS.map((art) => {
    const celda = (campo) => {
      const entrada = el("input", { type: "number", min: 0, max: 180, value: app.lim[art][campo], "data-art": art, "data-campo": campo,
        "aria-label": `${NOMBRES[art]} ${campo === "home" ? "home" : campo === "min" ? "mínimo" : "máximo"}` });
      const probar = el("button", { class: "boton", texto: "Probar", disabled: !libre() });
      probar.addEventListener("click", async () => {
        const v = Number(entrada.value);
        if (!(v >= 0 && v <= 180)) { $("#error-calibracion").textContent = "El ángulo debe estar entre 0 y 180°."; return; }
        try { await orden("/api/calibracion/probar", { articulacion: art, grados: v }, probar); } catch { /* aviso */ }
      });
      entrada.addEventListener("input", () => { calEditada = true; validarCalibracion(); });
      return el("td", { "data-etiqueta": { min: "Mínimo", home: "Home", max: "Máximo" }[campo] }, [el("div", { class: "celda-cal" }, [entrada, probar])]);
    };
    return el("tr", {}, [
      el("td", { texto: NOMBRES[art] }),
      celda("min"), celda("home"), celda("max"),
      el("td", { "data-etiqueta": "Ahora" }, [el("span", { class: "ahora", "data-art": art, texto: app.pos ? `${app.pos[art]}°` : "—" })]),
    ]);
  }));
  calEditada = false;
  validarCalibracion();
}

function leerCalibracion() {
  const datos = {};
  for (const art of ARTS) datos[art] = {};
  document.querySelectorAll("#filas-calibracion input").forEach((i) => { datos[i.dataset.art][i.dataset.campo] = Number(i.value); });
  return datos;
}

function validarCalibracion() {
  const datos = leerCalibracion();
  let error = "";
  document.querySelectorAll("#filas-calibracion input").forEach((i) => i.removeAttribute("aria-invalid"));
  for (const art of ARTS) {
    const { min, home, max } = datos[art];
    const marcar = (campo) => document.querySelector(`#filas-calibracion input[data-art="${art}"][data-campo="${campo}"]`).setAttribute("aria-invalid", "true");
    if (![min, home, max].every((v) => Number.isInteger(v) && v >= 0 && v <= 180)) {
      ["min", "home", "max"].forEach(marcar);
      error ||= `${NOMBRES[art]}: usa números enteros entre 0 y 180.`;
    } else if (min >= max) {
      marcar("min"); marcar("max");
      error ||= `${NOMBRES[art]}: el mínimo tiene que ser menor que el máximo.`;
    } else if (home < min || home > max) {
      marcar("home");
      error ||= `${NOMBRES[art]}: home tiene que quedar entre ${min}° y ${max}°.`;
    }
  }
  $("#error-calibracion").textContent = error;
  $("#boton-guardar-cal").disabled = !!error || !calEditada || !!app.corrida;
  $("#boton-descartar-cal").disabled = !calEditada;
  return !error;
}

$("#boton-guardar-cal").addEventListener("click", async (e) => {
  if (!validarCalibracion()) return;
  try {
    app.lim = await orden("/api/calibracion", { articulaciones: leerCalibracion() }, e.currentTarget);
    construirArticulaciones();
    construirCalibracion();
    dibujar();
    avisar("Calibración guardada en config/calibracion.json y enviada al robot.");
  } catch { /* aviso */ }
});
$("#boton-descartar-cal").addEventListener("click", construirCalibracion);

/* ------------------------------------------------------------------ consola */
function agregarLinea(t, dir, texto) {
  const reg = $("#registro");
  const abajo = reg.scrollHeight - reg.scrollTop - reg.clientHeight < 40;
  const tipo = dir === ">" ? "envio" : texto.startsWith("ERR") ? "error" : (texto.startsWith("EVT") || texto.startsWith("READY")) ? "evento" : "recibe";
  reg.append(el("div", { class: `linea-reg ${tipo}` }, [
    el("span", { class: "t", texto: t.toFixed(1) }),
    el("span", { class: "dir", texto: dir }),
    el("span", { class: "texto", texto }),
  ]));
  while (reg.children.length > 1500) reg.firstChild.remove();
  if (abajo) reg.scrollTop = reg.scrollHeight;
}

async function enviarComando(linea) {
  linea = linea.trim().toUpperCase();
  if (!linea) return;
  app.historial.push(linea);
  app.posHistorial = app.historial.length;
  try { await orden("/api/comando", { linea }); } catch { /* aviso */ }
}
$("#form-consola").addEventListener("submit", (e) => {
  e.preventDefault();
  const entrada = $("#entrada-consola");
  enviarComando(entrada.value);
  entrada.value = "";
});
$("#entrada-consola").addEventListener("keydown", (e) => {
  if (e.key !== "ArrowUp" && e.key !== "ArrowDown") return;
  e.preventDefault();
  app.posHistorial = Math.max(0, Math.min(app.historial.length, app.posHistorial + (e.key === "ArrowUp" ? -1 : 1)));
  e.target.value = app.historial[app.posHistorial] || "";
});
$("#atajos").addEventListener("click", (e) => { if (e.target.dataset.cmd) enviarComando(e.target.dataset.cmd); });

/* ------------------------------------------------------------------ eventos en vivo */
function escuchar() {
  const fuente = new EventSource("/api/eventos");
  fuente.onmessage = (m) => {
    const d = JSON.parse(m.data);
    switch (d.tipo) {
      case "conexion": aplicarResumen(d); break;
      case "estado": aplicarEstado(d); break;
      case "linea": agregarLinea(d.t, d.dir, d.texto); break;
      case "aviso": avisar(d.texto); break;
      case "pregunta": d.pregunta ? mostrarPregunta(d.pregunta) : ocultarPregunta(); break;
      case "corrida": aplicarCorrida(d); break;
      case "fin_corrida": terminarCorrida(d); break;
      case "calibracion":
        app.lim = d.articulaciones;
        construirArticulaciones();
        if (!calEditada) construirCalibracion();
        dibujar();
        break;
    }
  };
  fuente.onerror = () => {
    $("#enlace-texto").textContent = "Reconectando con el servidor…";
    delete $("#enlace").dataset.estado;
  };
}

async function iniciar() {
  dibujarGuias();
  construirLeyenda();
  iniciar3D();
  ponerModo(modoPreferido(), false);
  setInterval(muestrear, 100);
  try {
    app.pruebas = await api("/api/pruebas");
    construirPruebas();
  } catch (e) {
    avisar(e.message, "error");
  }
  cargarReportes();
  escuchar();
  mostrarPestana("control");
}
iniciar();
