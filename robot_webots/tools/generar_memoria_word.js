// Genera la memoria tecnica del Proyecto de Unidad I (EEZYbotARM) en Word.
const fs = require("fs");
const path = require("path");
const {
  Document, Packer, Paragraph, TextRun, HeadingLevel, AlignmentType, Table, TableRow, TableCell, WidthType,
  ShadingType, BorderStyle, ImageRun, Header, Footer, PageNumber, TableOfContents, LevelFormat, PageBreak,
  VerticalAlign, TabStopType,
} = require("docx");

const RAIZ = "D:/colegio_shddai/quinto_matema";
const RW = RAIZ + "/robot_webots";
const FIG = RW + "/analisis/figuras";
const DAT = RW + "/analisis/datos";
const SALIDA = RAIZ + "/Memoria_Tecnica_Proyecto_Unidad_I_EEZYbotARM.docx";

const AZUL = "1F3864";
const AZUL2 = "2E74B5";
const ANCHO = 9360; // 6.5 in de contenido (Letter con margenes de 1 in)

// ---------- utilidades ----------
function tam(ruta) {
  const b = fs.readFileSync(ruta);
  if (b[0] === 0x89) return { w: b.readUInt32BE(16), h: b.readUInt32BE(20), tipo: "png", b };
  let i = 2;
  while (i < b.length) {
    const m = b[i + 1];
    const len = b.readUInt16BE(i + 2);
    if (m >= 0xc0 && m <= 0xc3) return { h: b.readUInt16BE(i + 5), w: b.readUInt16BE(i + 7), tipo: "jpg", b };
    i += 2 + len;
  }
  throw new Error("tamano desconocido " + ruta);
}
let nFig = 0, nTab = 0;
const runs = (texto, base = {}) => {
  // **negrita** y _cursiva_ simples
  // la cursiva _..._ admite guiones bajos internos (rutas como eezybot_demo)
  const partes = texto.split(/(\*\*[^*]+\*\*|(?<!\w)_(?:[^_]|_(?=\w))+_(?!\w))/g).filter((s) => s && s.length);
  return partes.map((s) => {
    if (s.startsWith("**")) return new TextRun({ text: s.slice(2, -2), bold: true, ...base });
    if (s.startsWith("_") && s.endsWith("_") && s.length > 2) return new TextRun({ text: s.slice(1, -1), italics: true, ...base });
    return new TextRun({ text: s, ...base });
  });
};
// un parrafo que termina en ":" introduce lo siguiente (ecuacion, matriz o lista) y debe ir con ello
const P = (t, o = {}) => new Paragraph({ children: runs(t), spacing: { after: 120, line: 276 }, alignment: AlignmentType.JUSTIFIED,
  keepNext: /:\s*$/.test(t), ...o });
const H1 = (t) => new Paragraph({ heading: HeadingLevel.HEADING_1, children: [new TextRun(t)], pageBreakBefore: true });
const H1n = (t) => new Paragraph({ heading: HeadingLevel.HEADING_1, children: [new TextRun(t)] });
const H2 = (t) => new Paragraph({ heading: HeadingLevel.HEADING_2, children: [new TextRun(t)] });
const H3 = (t) => new Paragraph({ heading: HeadingLevel.HEADING_3, children: [new TextRun(t)] });
const B = (t, nivel = 0) => new Paragraph({ children: runs(t), numbering: { reference: "vinetas", level: nivel }, spacing: { after: 60 } });
const N = (t, ref = "numeros") => new Paragraph({ children: runs(t), numbering: { reference: ref, level: 0 }, spacing: { after: 60 } });
const EQ = (t, num) => new Paragraph({
  alignment: AlignmentType.LEFT, spacing: { before: 80, after: 120 }, keepLines: true,
  tabStops: [{ type: TabStopType.CENTER, position: ANCHO / 2 }, { type: TabStopType.RIGHT, position: ANCHO }],
  children: [new TextRun({ text: "\t" + t, font: "Cambria Math", size: 22 }), ...(num ? [new TextRun({ text: "\t(" + num + ")", size: 20 })] : [])],
});
const nota = (t) => new Paragraph({ children: runs(t, { size: 18, color: "555555" }), spacing: { after: 120 } });

function figura(ruta, ancho_in, pie) {
  const { w, h, tipo, b } = tam(ruta);
  const W = ancho_in * 96;
  nFig += 1;
  return [
    new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 120, after: 60 }, keepNext: true,
      children: [new ImageRun({ type: tipo, data: b, transformation: { width: W, height: (W * h) / w },
        altText: { title: "Figura " + nFig, description: pie, name: "fig" + nFig } })] }),
    new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 200 },
      children: [new TextRun({ text: "Figura " + nFig + ". ", bold: true, size: 18 }), ...runs(pie, { size: 18, italics: true })] }),
  ];
}

const borde = { style: BorderStyle.SINGLE, size: 4, color: "A6A6A6" };
const bordes = { top: borde, bottom: borde, left: borde, right: borde };
function tabla(filas, anchos, pie, opciones = {}) {
  const total = anchos.reduce((a, b) => a + b, 0);
  nTab += 1;
  const tr = filas.map((fila, i) => new TableRow({
    tableHeader: i === 0, cantSplit: true,
    children: fila.map((c, j) => new TableCell({
      borders: bordes, width: { size: anchos[j], type: WidthType.DXA }, verticalAlign: VerticalAlign.CENTER,
      shading: i === 0 ? { fill: "D5E3F0", type: ShadingType.CLEAR, color: "auto" }
        : (opciones.resaltar && opciones.resaltar(i, j) ? { fill: "FFF2CC", type: ShadingType.CLEAR, color: "auto" } : undefined),
      margins: { top: 50, bottom: 50, left: 90, right: 90 },
      children: [new Paragraph({ alignment: j === 0 && !opciones.centrar ? AlignmentType.LEFT : AlignmentType.CENTER,
        keepNext: i < filas.length - 1 && filas.length <= 16,   // la tabla no se parte entre paginas
        children: runs(String(c), { size: opciones.size || 18, bold: i === 0 }) })],
    })),
  }));
  return [
    new Paragraph({ keepNext: true, spacing: { before: 160, after: 80 }, alignment: AlignmentType.CENTER,
      children: [new TextRun({ text: "Tabla " + nTab + ". ", bold: true, size: 18 }), ...runs(pie, { size: 18, italics: true })] }),
    new Table({ width: { size: total, type: WidthType.DXA }, columnWidths: anchos, rows: tr }),
    new Paragraph({ spacing: { after: 120 }, children: [] }),
  ];
}
// matriz simbolica como tabla sin bordes laterales
function matriz(nombre, filas, anchoCol = 1650) {
  const sin = { style: BorderStyle.NONE, size: 0, color: "FFFFFF" };
  const lado = { style: BorderStyle.SINGLE, size: 8, color: "000000" };
  const n = filas[0].length;
  const anchos = [1300, ...Array(n).fill(anchoCol)];
  const rows = filas.map((f, i) => new TableRow({
    cantSplit: true,
    children: [
      new TableCell({ borders: { top: sin, bottom: sin, left: sin, right: sin }, width: { size: 1300, type: WidthType.DXA },
        verticalAlign: VerticalAlign.CENTER,
        children: [new Paragraph({ alignment: AlignmentType.RIGHT, keepNext: i < filas.length - 1, children: i === Math.floor(filas.length / 2) - (filas.length % 2 ? 0 : 1)
          ? [new TextRun({ text: nombre + " = ", font: "Cambria Math", size: 20 })] : [] })] }),
      ...f.map((c, j) => new TableCell({
        borders: { top: i === 0 && j >= 0 ? sin : sin, bottom: sin, left: j === 0 ? lado : sin, right: j === n - 1 ? lado : sin },
        width: { size: anchoCol, type: WidthType.DXA }, margins: { left: 60, right: 60 },
        children: [new Paragraph({ alignment: AlignmentType.CENTER, keepNext: i < filas.length - 1,
          children: [new TextRun({ text: c, font: "Cambria Math", size: 18 })] })],
      })),
    ],
  }));
  return [new Table({ width: { size: anchos.reduce((a, b) => a + b), type: WidthType.DXA }, columnWidths: anchos, rows, alignment: AlignmentType.CENTER }),
    new Paragraph({ spacing: { after: 120 }, children: [] })];
}
function codigo(texto) {
  return texto.replace(/\r/g, "").split("\n").map((l) => new Paragraph({
    spacing: { after: 0, line: 220 }, shading: { fill: "F2F2F2", type: ShadingType.CLEAR, color: "auto" },
    children: [new TextRun({ text: l.length ? l : " ", font: "Consolas", size: 15 })],
  }));
}
function extraer(ruta, nombres) {
  const lin = fs.readFileSync(ruta, "utf8").replace(/\r/g, "").split("\n");
  const out = [];
  for (const nm of nombres) {
    const i = lin.findIndex((l) => l.startsWith("def " + nm + "(") || l.startsWith("class " + nm));
    if (i < 0) throw new Error("no encontrado " + nm);
    let j = i + 1;
    while (j < lin.length && !(lin[j].length && !lin[j].startsWith(" ") && !lin[j].startsWith(")"))) j++;
    out.push(lin.slice(i, j).join("\n").trimEnd());
  }
  return out.join("\n\n\n");
}
const csv = (r) => fs.readFileSync(r, "utf8").trim().split(/\r?\n/).map((l) => l.split(","));

// ---------- datos ----------
const val = csv(DAT + "/validacion_webots.csv");
const tray = csv(DAT + "/trayectorias_resumen.csv");
const seg = fs.readFileSync(DAT + "/webots_seguimiento.txt", "utf8");
const errMax = parseFloat(seg.match(/error max \(grados\) = ([\d.]+)/)[1]);
const errP95 = parseFloat(seg.match(/error p95 \(grados\) = ([\d.]+)/)[1]);

// ---------- contenido ----------
const C = [];
// Portada
C.push(
  new Paragraph({ spacing: { before: 1200 }, alignment: AlignmentType.CENTER, children: [new TextRun({ text: "[NOMBRE DE LA INSTITUCIÓN]", size: 26, bold: true, color: AZUL })] }),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 600 }, children: [new TextRun({ text: "Curso de Robótica", size: 24, color: "404040" })] }),
  new Paragraph({ alignment: AlignmentType.CENTER, children: [new TextRun({ text: "PROYECTO DE UNIDAD I", size: 40, bold: true, color: AZUL })] }),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 120, after: 120 }, children: [new TextRun({ text: "Memoria técnica", size: 28, color: AZUL2 })] }),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 200, after: 120 }, children: [new TextRun({ text: "Diseño, modelado cinemático y simulación de un manipulador robótico de 4 GDL", size: 30, bold: true })] }),
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { after: 600 }, children: [new TextRun({ text: "Aplicación: Manipulador Pick & Place basado en el EEZYbotARM MK1", size: 26, italics: true, color: "404040" })] }),
);
{ const im = tam(FIG + "/onshape_ensamblaje.png"); C.push(new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 120, after: 120 },
  children: [new ImageRun({ type: im.tipo, data: im.b, transformation: { width: 300, height: 300 * im.h / im.w },
    altText: { title: "Portada", description: "Ensamblaje del EEZYbotARM en Onshape", name: "portada" } })] })); }
C.push(
  new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 400 }, children: [new TextRun({ text: "Integrante: Alex Flores", size: 24 })] }),
  new Paragraph({ alignment: AlignmentType.CENTER, children: [new TextRun({ text: "Docente: Reynaldo Alfonte", size: 24 })] }),
  new Paragraph({ alignment: AlignmentType.CENTER, children: [new TextRun({ text: "Octubre de 2026", size: 24 })] }),
);

// Indice
C.push(new Paragraph({ pageBreakBefore: true, children: [new TextRun({ text: "Índice", bold: true, size: 32, color: AZUL })], spacing: { after: 200 } }));
C.push(new TableOfContents("Índice", { hyperlink: true, headingStyleRange: "1-2" }));

// 1. Resumen
C.push(H1("1. Resumen"));
C.push(P("Este proyecto diseña, modela y simula un manipulador robótico de **4 grados de libertad** para una tarea de **Pick & Place**: recoger un objeto en una estación y dejarlo en otra. El robot elegido es el **EEZYbotARM MK1** (diseño abierto de daGHIZmo, licencia CC BY-NC), un brazo impreso en 3D movido por micro servos MG90S, con una base giratoria, un brazo de dos eslabones con mecanismo de paralelogramo y una pinza de dos dedos."));
C.push(P("A partir de los archivos STL del autor se armó el modelo en **Onshape** y se calcularon las posiciones exactas de las 18 piezas: los 14 pares de agujeros de articulación quedaron alineados con un error menor o igual a 0.01 mm. Con esa geometría se construyó el modelo **Denavit-Hartenberg**, la **cinemática directa** (validada contra la simulación con un error de 0.001 mm), una **cinemática inversa** geométrica con comprobación de límites, el **espacio de trabajo**, el **Jacobiano** analítico con el estudio de la singularidad de codo extendido, y la **generación de trayectorias** por interpolación cúbica, quíntica y trapezoidal."));
C.push(P("La simulación se hizo en **Webots R2025a** con física completa: gravedad, masas, fricción y contacto real entre los dedos y los objetos. El robot alterna dos tareas: llevar un cubo de 12 mm entre dos pedestales y el «bucle de rampa» original del autor, en el que suelta una pelota en un embudo y la recoge al final de la rampa. En la prueba automática de **10 ciclos seguidos, los 10 fueron correctos**. El controlador incluye además un modo de **prueba final** en el que se introduce cualquier posición objetivo: el sistema decide si es alcanzable, calcula los ángulos, verifica los límites y ejecuta una trayectoria quíntica hasta ella."));
C.push(P("**Palabras clave:** manipulador de 4 GDL, Denavit-Hartenberg, cinemática inversa, Jacobiano, singularidades, trayectorias, Webots, Onshape."));

// 2. Descripcion del problema
C.push(H1("2. Descripción del problema"));
C.push(H2("2.1 Problema o necesidad identificada"));
C.push(P("En laboratorios, talleres y pequeñas líneas de montaje hay que trasladar piezas pequeñas, de unos pocos gramos y entre 10 y 15 mm, de un punto a otro de forma repetitiva: de una bandeja a un puesto de inspección, de un alimentador a un dispositivo de prueba, etc. Hacerlo a mano es lento, cansado y poco repetible, y un robot industrial es demasiado caro y grande para esa escala."));
C.push(P("La necesidad es un **manipulador pequeño, barato y reproducible**, capaz de alcanzar posiciones dentro de un volumen de unos 20 cm de radio con precisión de milímetros, y cuyo comportamiento se pueda predecir con un modelo matemático antes de construirlo."));
C.push(H2("2.2 Contexto de aplicación"));
C.push(P("El contexto es una **celda de trabajo de escritorio** como la del documento original del autor: una tabla de 40 × 40 cm con el brazo en el centro, dos pedestales a 150 mm del eje de la base (estaciones A y B) y la rampa de prueba con pelota. Es un entorno educativo y de prototipado, en el que el mismo brazo puede servir después de base para el Proyecto de la Unidad II (dinámica, control y sensores)."));
C.push(H2("2.3 Tarea que realizará el robot"));
C.push(B("**Tarea 1, Pick & Place del cubo:** recoger un cubo de 12 mm y 8 g en el pedestal donde se encuentre (A o B) y dejarlo centrado en el otro."));
C.push(B("**Tarea 2, bucle de la rampa:** recoger la pelota de 12 mm al final del carril de la rampa (el «nido»), soltarla en el embudo, a 113 mm de altura, y esperar a que baje. Una compuerta movida por un servo SG90 la retiene al final del tramo recto y luego la deja rodar de vuelta al nido."));
C.push(P("Las dos tareas se alternan sin intervención humana. La Figura 1 muestra la celda y la secuencia de pasos."));
C.push(...figura(FIG + "/fig00_tarea.png", 6.4, "Representación gráfica de la tarea: celda de trabajo en planta (izquierda) y secuencia de operaciones (derecha)."));
C.push(H2("2.4 Entradas y resultados esperados"));
C.push(...tabla([
  ["Entradas", "Resultados esperados"],
  ["Posición (x, y, z) del objeto, leída por el supervisor de Webots (equivale a una cámara)", "Ángulos q1, q2, q3 que llevan el punto de agarre (TCP) a esa posición"],
  ["Posición de destino (pedestal, embudo o la que dé el docente)", "Indicación de si el punto es alcanzable y, si no, por qué"],
  ["Límites articulares y tiempos de cada tramo", "Trayectoria suave (posición, velocidad y aceleración) y su ejecución en la simulación"],
  ["Orden de abrir o cerrar la pinza (q4)", "Objeto sujeto durante el transporte y entregado a menos de 5 mm del centro del destino"],
], [4680, 4680], "Entradas y salidas del sistema."));
C.push(H2("2.5 Restricciones básicas de funcionamiento"));
C.push(B("Alcance horizontal del TCP entre **71 y 197 mm** del eje de la base y altura entre **15 y 172 mm** sobre la mesa (ver sección 11)."));
C.push(B("Giro de la base limitado a **±110°**: los cables de los servos y la rampa impiden dar la vuelta completa."));
C.push(B("La pinza siempre queda **horizontal**: el paralelogramo la mantiene así, de modo que la orientación no es una variable libre."));
C.push(B("Objetos de **12 mm de ancho** y unos pocos gramos: los dedos abren como máximo unos 30 mm y el servo de la pinza aprieta con unos 2 N."));
C.push(B("Servos MG90S con velocidad máxima de unos 4 rad/s y par máximo de unos 0.2 N·m."));

// 3. Objetivos
C.push(H1("3. Objetivos"));
C.push(H2("3.1 Objetivo general"));
C.push(P("Diseñar, modelar matemáticamente y simular un manipulador robótico de 4 GDL capaz de ejecutar una tarea de Pick & Place, justificando cada decisión de diseño con su modelo cinemático."));
C.push(H2("3.2 Objetivos específicos"));
[
  "Ensamblar el modelo CAD del manipulador en Onshape y extraer de él sus dimensiones reales.",
  "Determinar los grados de libertad del mecanismo, incluido el paralelogramo de cadena cerrada.",
  "Asignar los sistemas de referencia y obtener la tabla y las matrices de Denavit-Hartenberg.",
  "Desarrollar y validar la cinemática directa en distintas configuraciones.",
  "Desarrollar una cinemática inversa geométrica que respete los límites articulares.",
  "Determinar y representar gráficamente el espacio de trabajo.",
  "Obtener el Jacobiano y analizar al menos una singularidad y sus consecuencias.",
  "Generar trayectorias con interpolación cúbica, quíntica y trapezoidal, y compararlas.",
  "Implementar una simulación funcional en Webots en la que el robot ejecute la tarea y supere la prueba de una posición objetivo arbitraria.",
].forEach((t) => C.push(N(t, "objetivos")));

// 4. Aplicacion propuesta
C.push(H1("4. Descripción de la aplicación propuesta"));
C.push(P("La aplicación es un **manipulador Pick & Place de escritorio**. Se eligió el EEZYbotARM MK1 por tres razones:"));
C.push(N("**Es un diseño real y verificable:** existen los STL, las instrucciones de montaje y fotos del robot funcionando, así que el modelo matemático se puede contrastar con un mecanismo que existe.", "razones"));
C.push(N("**Su cinemática es instructiva:** usa dos paralelogramos para que la pinza se mantenga horizontal, un caso clásico de cadena cerrada que se modela como cadena serie equivalente.", "razones"));
C.push(N("**Es barato y reproducible:** se imprime con unos 100–130 g de PLA y usa 4 servos de bajo coste, así que se puede construir en la Unidad II.", "razones"));
C.push(P("Además del Pick & Place del cubo se implementó el **bucle de la rampa** que propone el autor: la pelota se deja caer en un embudo, recorre media vuelta de rampa y vuelve al final de un carril, donde el brazo la recoge otra vez. Este ciclo cerrado demuestra que el robot puede alcanzar puntos muy distintos del espacio de trabajo, desde 41 mm de altura en el nido hasta 135 mm sobre el embudo, y con giros de base de −45° a +101°."));
C.push(...figura(RW + "/capturas/2_transporte.jpg", 5.6, "Simulación en Webots: transporte del cubo entre los pedestales A y B, con la rampa al fondo."));

// 5. Diseno y arquitectura
C.push(H1("5. Diseño y arquitectura del manipulador"));
C.push(P("El diseño se hizo en **Onshape** (documentos _robot_1_ y _robot_2_). Se importaron los 17 STL del autor, en milímetros. Para colocar cada pieza se escribió un programa que detecta automáticamente los agujeros de cada pieza: busca superficies cilíndricas y ajusta circunferencias. Con esos agujeros se calcularon las posiciones de montaje y se aplicaron por la API de Onshape. El resultado se comprobó numéricamente: 14 articulaciones alineadas con un error de 0.01 mm o menos y ninguna interferencia real entre piezas."));
C.push(...figura(FIG + "/fig_piezas.png", 6.3, "Piezas principales del EEZYbotARM MK1 (STL originales del autor)."));
C.push(...figura(FIG + "/onshape_ensamblaje.png", 4.2, "Ensamblaje en Onshape: las 17 piezas del brazo colocadas en su posición de montaje."));
C.push(H2("5.1 Base"));
C.push(P("La **base fija (010)** es un cilindro de 95 × 88 × 31 mm con tres orejas para atornillarla a la mesa. Dentro va el servo de giro, con el eje vertical. Sobre ella gira el **plato (011)**, de 72 mm de diámetro, unido al horn del servo, y sobre el plato se fija la **torre (001)**. La torre tiene dos ventanas laterales donde se alojan los dos servos del brazo, sujetos con dos **placas (009)**, y una oreja trasera que es el punto fijo del paralelogramo."));
C.push(H2("5.2 Eslabones"));
C.push(...tabla([
  ["Pieza", "Función", "Medida entre ejes (mm)"],
  ["004 brazo principal", "Eslabón L1: hombro → codo", "80.0"],
  ["005 brazo horizontal", "Eslabón L2: codo → unión con la pinza (y 35 mm hacia atrás hasta la biela motriz)", "80.0 (+35.0)"],
  ["002 palanca motriz", "Brazo del servo del codo: mueve el 005 a través de una biela", "35.0"],
  ["003 biela (×3)", "Motriz (002–005), trasera (torre–triángulo) y delantera (triángulo–pinza)", "80.0"],
  ["006 triángulo", "Une los dos paralelogramos en el codo", "40.0 / 20.0 / 46.3"],
  ["012 soporte de pinza", "Efector final; lleva el servo de la pinza", "20.0 entre sus dos ejes"],
], [2500, 5060, 1800], "Eslabones del manipulador (medidas obtenidas de los agujeros de los STL)."));
C.push(H2("5.3 Articulaciones y tipo de cada una"));
C.push(...tabla([
  ["Articulación", "Tipo", "Actuación", "Eje"],
  ["q1 giro de la base", "Rotacional (R)", "Servo MG90S", "Vertical (z0)"],
  ["q2 hombro (004)", "Rotacional (R)", "Servo MG90S", "Horizontal"],
  ["q3 codo (005 respecto a 004)", "Rotacional (R)", "Servo MG90S, mediante palanca 002 y biela", "Horizontal, paralelo a q2"],
  ["q4 pinza", "Rotacional (R), dos dedos acoplados por engranajes", "Servo SG90/MG90S", "Vertical en el soporte"],
  ["8 articulaciones de las bielas y el triángulo", "Rotacional (R) pasiva", "Ninguna (paralelogramos)", "Horizontales"],
], [2900, 2200, 2460, 1800], "Articulaciones del manipulador."));
C.push(H2("5.4 Efector final"));
C.push(P("Es una **pinza de dos dedos** (piezas 013 y 014) que giran en pivotes separados 18.1 mm y están acoplados por los engranajes 015 y 016, de modo que se abren de forma simétrica con un solo servo. Se define como **punto de herramienta (TCP)** el centro entre las almohadillas de los dedos, a 37.1 mm por delante de los pivotes. La separación entre almohadillas depende del ángulo q4 de cada dedo:"));
C.push(EQ("w(q4) ≈ 2 · 37.1 · sin(q4) − 0.9   [mm]", 1));
C.push(P("Con la pinza cerrada (q4 = 0) la separación es nula, sujeta un objeto de 12 mm con q4 ≈ 10° y abre unos 30 mm con q4 = 25°. En la simulación, las superficies de contacto de los dedos se diseñaron para quedar **paralelas justo al sujetar 12 mm**. Así la fuerza de apriete es perpendicular al objeto y no lo empuja hacia fuera."));
C.push(H2("5.5 Dimensiones principales y límites articulares"));
C.push(...tabla([
  ["Parámetro", "Símbolo", "Valor"],
  ["Altura del eje del hombro sobre la mesa", "d1", "65.9 mm"],
  ["Longitud del brazo principal", "L1", "80.0 mm"],
  ["Longitud del brazo horizontal", "L2", "80.0 mm"],
  ["TCP respecto a la unión 005-pinza (adelante, abajo)", "(OFF_X, OFF_Z)", "(51.6, −19.6) mm"],
  ["Desfase lateral del TCP", "d4", "1.93 mm"],
  ["Masa total impresa (sin rampa)", "-", "≈ 100–130 g de PLA"],
], [5160, 1800, 2400], "Dimensiones principales (medidas en el ensamblaje de Onshape)."));
C.push(...tabla([
  ["Variable", "Mínimo", "Máximo", "Motivo"],
  ["q1 (base)", "−110°", "+110°", "Cables y posición de la rampa"],
  ["q2 (hombro)", "35°", "125°", "Choque del brazo 004 con la torre y con la mesa"],
  ["q3 (codo relativo)", "−160°", "−10°", "Los brazos no pueden plegarse sobre sí mismos ni alinearse (singularidad)"],
  ["β = q2 + q3 (ángulo absoluto del 005)", "−75°", "+35°", "Recorrido de la palanca 002 y de la biela motriz"],
  ["q4 (cada dedo)", "−3°", "+25°", "Apertura de la pinza"],
], [2700, 1100, 1100, 4460], "Límites articulares considerados (los mismos se aplican en el modelo y en el controlador)."));

// 6. GDL
C.push(H1("6. Determinación de los grados de libertad"));
C.push(P("El brazo tiene **cadenas cerradas** (los paralelogramos), así que no basta con contar motores. Se aplica el criterio de **Grübler–Kutzbach** al mecanismo plano del brazo, que se mueve en el plano vertical que contiene al brazo:"));
C.push(EQ("M = 3 (n − 1) − 2 j1 − j2", 2));
C.push(P("donde n es el número de eslabones (incluido el fijo), j1 el de pares de un grado de libertad y j2 el de pares de dos. En el plano del brazo, el eslabón fijo es la torre 001, que gira con la base pero no se mueve dentro del plano."));
C.push(B("**Eslabones (n = 9):** 001 (fijo), 004, 002, 003 motriz, 005, 006, 003 trasera, 003 delantera y 012."));
C.push(B("**Pares rotacionales (j1 = 11):** 001–004 y 001–002 en el hombro; 002–003m; 003m–005; 004–005 y 004–006 en el codo; 001–003t en la oreja; 003t–006; 006–003d; 003d–012; 005–012."));
C.push(EQ("M = 3 (9 − 1) − 2 · 11 − 0 = 24 − 22 = 2", 3));
C.push(P("El mecanismo plano tiene **2 GDL**, que son los dos servos del hombro y del codo. Los paralelogramos no añaden movilidad: solo imponen que la pinza quede horizontal. Sumando el giro de la base y la pinza, cuyos dedos están acoplados por engranajes y cuentan como 1 GDL:"));
C.push(EQ("GDL total = 1 (base) + 2 (brazo plano) + 1 (pinza) = 4", 4));
C.push(P("Por tanto el manipulador tiene **4 GDL**: 3 de posicionamiento (q1, q2, q3), que llevan el TCP a cualquier punto (x, y, z) del espacio de trabajo, y 1 del efector (q4). La orientación de la pinza la fija el mecanismo y no es una variable libre: siempre queda horizontal y apuntando en dirección radial."));

// 7. Sistemas de referencia
C.push(H1("7. Sistemas de referencia"));
C.push(P("Se usa la convención **Denavit-Hartenberg estándar**. Para modelar el paralelogramo como cadena serie equivalente, se añade una cuarta articulación **pasiva** que siempre gira lo contrario de q2 + q3:"));
C.push(B("**{0} Base:** origen en el centro de la base, sobre la mesa. z0 vertical hacia arriba (eje de q1) y x0 hacia delante, apuntando al centro de la celda."));
C.push(B("**{1} Hombro:** origen en el eje del hombro, a d1 = 65.9 mm. z1 es el eje del hombro (horizontal) y x1 la dirección radial del brazo. Se obtiene girando q1 alrededor de z0 y luego α1 = 90° alrededor de x1."));
C.push(B("**{2} Codo:** origen en el eje del codo. x2 va a lo largo del brazo principal (L1) y z2 es paralelo a z1."));
C.push(B("**{3} Unión con la pinza:** origen en el eje 005-012. x3 va a lo largo del brazo horizontal (L2)."));
C.push(B("**{4} TCP:** origen en el punto de agarre. x4 va de la unión al TCP, con una inclinación fija φ4 = −20.8° respecto a la horizontal. z4 es paralelo a z3, desplazado d4 = 1.93 mm lateralmente."));
C.push(...figura(FIG + "/fig01_sistemas_referencia.png", 6.4, "Sistemas de referencia en la postura inicial del ensamblaje (q = 0°, 72°, −77°). Izquierda: plano del brazo; derecha: triedros en 3D (x rojo, y verde, z azul)."));
C.push(P("Las transformaciones que relacionan los marcos son las matrices homogéneas ⁱ⁻¹Aᵢ de la sección 8. La matriz total ⁰T₄ = ⁰A₁ ¹A₂ ²A₃ ³A₄ da la posición y la orientación del TCP en la base. Para pasar a la orientación física de la pinza basta un giro fijo de −φ4 alrededor de z4."));

// 8. DH
C.push(H1("8. Parámetros Denavit-Hartenberg"));
C.push(H2("8.1 Identificación de parámetros"));
C.push(B("**θᵢ:** ángulo entre xᵢ₋₁ y xᵢ medido alrededor de zᵢ₋₁. Es la variable de cada articulación rotacional."));
C.push(B("**dᵢ:** distancia entre xᵢ₋₁ y xᵢ medida a lo largo de zᵢ₋₁."));
C.push(B("**aᵢ:** distancia entre zᵢ₋₁ y zᵢ medida a lo largo de xᵢ (longitud del eslabón)."));
C.push(B("**αᵢ:** ángulo entre zᵢ₋₁ y zᵢ medido alrededor de xᵢ (torsión del eslabón)."));
C.push(H2("8.2 Tabla DH"));
C.push(...tabla([
  ["i", "θᵢ", "dᵢ (mm)", "aᵢ (mm)", "αᵢ", "Tipo"],
  ["1", "q1", "65.9", "0", "90°", "R (servo de base)"],
  ["2", "q2", "0", "80.0", "0°", "R (servo del hombro)"],
  ["3", "q3", "0", "80.0", "0°", "R (servo del codo)"],
  ["4", "−(q2 + q3) + φ4,  φ4 = −20.81°", "1.93", "55.19", "0°", "R pasiva (paralelogramo)"],
], [600, 2900, 1150, 1150, 900, 2660], "Tabla de parámetros Denavit-Hartenberg del EEZYbotARM.", { centrar: true }));
C.push(P("La cuarta fila no es un motor: representa la pinza, que el paralelogramo mantiene horizontal. Como θ2 + θ3 + θ4 = φ4 es constante, la orientación del TCP solo depende de q1. Los valores a4 = 55.19 mm y φ4 = −20.81° salen del desplazamiento del TCP respecto a la unión con la pinza (51.6 mm hacia delante y 19.6 mm hacia abajo)."));
C.push(...tabla([
  ["i", "θᵢ (°)", "dᵢ (mm)", "aᵢ (mm)", "αᵢ (°)"],
  ...fs.readFileSync(DAT + "/tabla_dh_home.csv", "utf8").trim().split(/\r?\n/).slice(1).map((l) => l.split(",")),
], [1000, 2000, 2000, 2000, 2360], "Valores numéricos de la tabla DH en la postura inicial del ensamblaje.", { centrar: true }));
C.push(H2("8.3 Matrices de transformación individuales"));
C.push(P("Cada fila de la tabla define una matriz homogénea:"));
C.push(...matriz("ⁱ⁻¹Aᵢ", [["cθᵢ", "−sθᵢ cαᵢ", "sθᵢ sαᵢ", "aᵢ cθᵢ"], ["sθᵢ", "cθᵢ cαᵢ", "−cθᵢ sαᵢ", "aᵢ sθᵢ"], ["0", "sαᵢ", "cαᵢ", "dᵢ"], ["0", "0", "0", "1"]]));
C.push(P("Sustituyendo cada fila (c = cos, s = sen, cᵢⱼ = cos(qᵢ + qⱼ)):"));
C.push(...matriz("⁰A₁", [["c1", "0", "s1", "0"], ["s1", "0", "−c1", "0"], ["0", "1", "0", "d1"], ["0", "0", "0", "1"]]));
C.push(...matriz("¹A₂", [["c2", "−s2", "0", "L1 c2"], ["s2", "c2", "0", "L1 s2"], ["0", "0", "1", "0"], ["0", "0", "0", "1"]]));
C.push(...matriz("²A₃", [["c3", "−s3", "0", "L2 c3"], ["s3", "c3", "0", "L2 s3"], ["0", "0", "1", "0"], ["0", "0", "0", "1"]]));
C.push(...matriz("³A₄", [["c4", "−s4", "0", "a4 c4"], ["s4", "c4", "0", "a4 s4"], ["0", "0", "1", "d4"], ["0", "0", "0", "1"]]));
C.push(H2("8.4 Matriz de transformación total"));
C.push(P("Al multiplicar las cuatro matrices, y como θ2 + θ3 + θ4 = φ4, la matriz total queda en forma cerrada:"));
C.push(...matriz("⁰T₄", [["c1 cφ4", "−c1 sφ4", "s1", "x"], ["s1 cφ4", "−s1 sφ4", "−c1", "y"], ["sφ4", "cφ4", "0", "z"], ["0", "0", "0", "1"]], 1700));
C.push(P("con la posición del TCP:"));
C.push(EQ("r = L1 c2 + L2 c23 + a4 cφ4", 5));
C.push(EQ("x = r c1 + d4 s1,     y = r s1 − d4 c1", 6));
C.push(EQ("z = d1 + L1 s2 + L2 s23 + a4 sφ4", 7));
C.push(P("En la postura inicial (q1 = 0°, q2 = 72°, q3 = −77.006°) el cálculo numérico da:"));
C.push(...matriz("⁰T₄", [["0.9348", "0.3552", "0", "0.1560"], ["0", "0", "−1", "−0.0019"], ["−0.3552", "0.9348", "0", "0.1154"], ["0", "0", "0", "1"]], 1500));
C.push(P("Es decir, el TCP está en (156.0, −1.9, 115.4) mm, exactamente el punto medio entre los dedos medido en el ensamblaje de Onshape. Todos los parámetros de la tabla corresponden con la geometría del diseño."));

// 9. Cinematica directa
C.push(H1("9. Cinemática directa"));
C.push(P("La cinemática directa calcula la posición y la orientación del efector final a partir de las variables articulares: (q1, q2, q3) → (x, y, z), con las ecuaciones (5)–(7), y la orientación con la matriz ⁰T₄. Está implementada de dos formas en _analisis/modelo.py_: multiplicando las matrices DH (función _directa_) y con la fórmula cerrada (función _tcp_cerrada_)."));
C.push(H2("9.1 Comprobación interna"));
C.push(P("Sobre 2000 configuraciones aleatorias dentro de los límites, las dos formas coinciden con un error máximo de **5.6 × 10⁻¹⁷ m** (redondeo numérico). Esto confirma que la tabla DH y la fórmula cerrada describen el mismo robot."));
C.push(H2("9.2 Validación con la simulación"));
C.push(P("El robot de Webots es un árbol de 11 cuerpos rígidos con sus articulaciones, construido de forma independiente a partir de las posiciones de Onshape. Se llevó el brazo a 10 configuraciones distintas y se midió con el supervisor la posición real del punto de agarre, para compararla con la predicción del modelo:"));
C.push(...tabla([
  ["q1 (°)", "q2 (°)", "q3 (°)", "TCP modelo (mm)", "TCP Webots (mm)", "Error (mm)"],
  ...val.slice(1).map((f) => [f[0], f[1], f[2], `(${(+f[4]).toFixed(1)}, ${(+f[5]).toFixed(1)}, ${(+f[6]).toFixed(1)})`,
    `(${(+f[7]).toFixed(1)}, ${(+f[8]).toFixed(1)}, ${(+f[9]).toFixed(1)})`, (+f[10]).toFixed(3)]),
], [900, 900, 900, 2600, 2600, 1460], "Validación de la cinemática directa: modelo DH frente a posición medida en Webots.", { centrar: true }));
C.push(P("El error máximo es **0.001 mm** en todas las configuraciones, que cubren giros de base de −90° a +100°, el brazo casi vertical y la postura de agarre más baja. La Figura 6 muestra seis de estas configuraciones."));
C.push(...figura(FIG + "/fig02_configuraciones.png", 6.4, "Configuraciones del manipulador calculadas con la cinemática directa (vista en el plano del brazo)."));

// 10. Cinematica inversa
C.push(H1("10. Cinemática inversa"));
C.push(P("La cinemática inversa resuelve el problema contrario: dada una posición (x, y, z) del TCP, encontrar (q1, q2, q3). Se usa una **solución geométrica**, que aprovecha que la pinza siempre está horizontal y reduce el problema a un brazo plano de dos eslabones."));
C.push(H2("10.1 Desarrollo"));
C.push(P("**Paso 1, giro de la base.** El TCP está desplazado d4 del plano del brazo, así que la distancia radial en ese plano es:"));
C.push(EQ("r = √(x² + y² − d4²),     q1 = atan2(y, x) − atan2(−d4, r)", 8));
C.push(P("**Paso 2, punto de muñeca.** Se resta el desplazamiento constante de la pinza para obtener la posición de la unión 005-pinza, relativa al hombro:"));
C.push(EQ("u = r − a4 cφ4,     v = z − d1 − a4 sφ4,     D = √(u² + v²)", 9));
C.push(P("**Paso 3, codo.** Por el teorema del coseno en el triángulo hombro–codo–muñeca:"));
C.push(EQ("cos q3 = (D² − L1² − L2²) / (2 L1 L2),     q3 = atan2(−√(1 − cos² q3), cos q3)", 10));
C.push(P("Se toma el signo negativo (**codo arriba**), que es la única rama físicamente posible en el EEZYbotARM: el brazo principal queda por encima de la línea hombro–muñeca."));
C.push(P("**Paso 4, hombro.**"));
C.push(EQ("q2 = atan2(v, u) − atan2(L2 sin q3, L1 + L2 cos q3)", 11));
C.push(P("**Paso 5, comprobaciones.** El punto se declara **no alcanzable** si: (a) D > L1 + L2, que queda fuera del alcance; (b) D < |L1 − L2|, demasiado cerca del hombro; (c) el giro q1 supera ±110°; o (d) la solución viola algún límite de la Tabla 5, comprobando q2, q3 y β = q2 + q3."));
C.push(H2("10.2 Ejemplo numérico"));
C.push(P("Para el objetivo **(150, 60, 90) mm**: r = 161.54 mm y q1 = 22.49°; u = 109.95 mm, v = 43.71 mm y D = 118.32 mm; cos q3 = 0.0937, de donde q3 = −84.62°; y q2 = 63.98°. Todos los valores están dentro de los límites y β = −20.64°. Al aplicar la cinemática directa a esta solución se obtiene de nuevo (150.0, 60.0, 90.0) mm."));
C.push(H2("10.3 Validación"));
C.push(P("En las 1956 configuraciones aleatorias con solución, aplicar la cinemática directa y después la inversa recupera los ángulos originales con un error de **1.2 × 10⁻¹⁰ rad**. La Tabla 9 muestra la solución para los puntos de la tarea; todos respetan los límites."));
C.push(...tabla([
  ["Punto de la tarea", "TCP (mm)", "q1 (°)", "q2 (°)", "q3 (°)", "β (°)", "¿Límites OK?"],
  ["Recoger en A", "(144.4, 37.0, 50.0)", "15.1", "54.6", "−104.9", "−50.3", "Sí"],
  ["Entregar en B", "(104.7, −107.4, 52.0)", "−45.0", "54.3", "−103.5", "−49.2", "Sí"],
  ["Nido de la rampa", "(−18.8, 106.4, 41.5)", "101.0", "64.4", "−138.6", "−74.2", "Sí (cerca de β mín.)"],
  ["Sobre el embudo", "(73.3, 164.0, 135.0)", "66.5", "47.9", "−26.3", "21.6", "Sí"],
], [1800, 2000, 900, 900, 1000, 900, 1860], "Cinemática inversa de los puntos de la tarea.", { centrar: true }));

// 11. Espacio de trabajo
C.push(H1("11. Espacio de trabajo"));
C.push(P("El espacio de trabajo se obtuvo recorriendo una rejilla de q2 y β dentro de sus límites, descartando los puntos con q3 fuera de [−160°, −10°], y calculando el TCP de cada combinación con la cinemática directa. Como q1 solo gira el plano, el volumen total es esa sección barrida entre −110° y +110°."));
C.push(...figura(FIG + "/fig03_espacio_trabajo.png", 6.5, "Espacio de trabajo: sección en el plano del brazo (izquierda) y vista en planta (derecha)."));
C.push(...figura(FIG + "/fig04_espacio_trabajo_3d.png", 4.6, "Espacio de trabajo en 3D (nube de puntos alcanzables, coloreada por altura)."));
C.push(H2("11.1 Regiones alcanzables y no alcanzables"));
C.push(B("**Alcanzable:** la región azul de la Figura 7, con r entre **71 y 197 mm** y z entre **15 y 172 mm**. Incluye todos los puntos de la tarea: pedestales, nido y embudo."));
C.push(B("**No alcanzable por longitud:** todo lo que queda fuera del círculo gris de radio L1 + L2 = 160 mm centrado en el punto de muñeca."));
C.push(B("**No alcanzable por límites:** la parte del círculo gris que no es azul. Por ejemplo, la zona cercana al eje de la base (r < 71 mm) o los puntos muy bajos y cercanos, que obligarían a plegar el codo más de 160°."));
C.push(B("**No alcanzable por el giro de la base:** el sector trasero, de 140° (|q1| > 110°)."));
C.push(H2("11.2 Límites y restricciones"));
C.push(P("La forma de la sección se explica por cuatro restricciones. El **arco exterior** es el brazo casi extendido (q3 → −10°). El **borde inferior** lo marca β = −75°, que es lo más que puede bajar el brazo horizontal. El **borde superior** lo marca q2 = 125°. La **concavidad interior** es el límite de plegado q3 = −160°. La mesa (z = 0) no restringe nada, porque el punto más bajo alcanzable está a 15 mm. Por eso los objetos se colocan sobre pedestales de 44 mm: así el agarre queda en una zona con buena manipulabilidad (sección 12)."));

// 12. Jacobiano
C.push(H1("12. Jacobiano y singularidades"));
C.push(H2("12.1 Jacobiano"));
C.push(P("El Jacobiano de posición relaciona las velocidades articulares con la velocidad lineal del TCP, ṗ = J(q) q̇. Derivando las ecuaciones (5)–(7):"));
C.push(...matriz("J(q)", [["−r s1 + d4 c1", "−c1 (L1 s2 + L2 s23)", "−c1 L2 s23"], ["r c1 + d4 s1", "−s1 (L1 s2 + L2 s23)", "−s1 L2 s23"], ["0", "L1 c2 + L2 c23", "L2 c23"]], 2500));
C.push(P("Se implementó en forma analítica (_jacobiano_) y se comprobó con derivadas numéricas por diferencias centrales: la diferencia máxima es de 4 × 10⁻¹¹. Su determinante tiene una forma muy simple:"));
C.push(EQ("det J = − L1 L2 · sin(q3) · r", 12));
C.push(P("En la postura inicial vale det J = 9.73 × 10⁻⁴ m³ y el número de condición es 3.6, es decir, el robot está bien condicionado. Para mover el TCP a 20 mm/s hacia delante hacen falta q̇2 = −14.6 °/s y q̇3 = 19.2 °/s."));
C.push(H2("12.2 Configuraciones singulares"));
C.push(P("Según la ecuación (12), el Jacobiano pierde rango en dos casos:"));
C.push(B("**sin(q3) = 0, brazos alineados.** Con q3 = 0 el codo está totalmente extendido, y con q3 = ±180° totalmente plegado. El TCP no puede moverse en la dirección de la línea hombro–muñeca: es la **frontera exterior** del espacio de trabajo."));
C.push(B("**r = 0, TCP sobre el eje de la base.** El giro q1 no mueve el TCP. En este robot **nunca ocurre**, porque r ≥ 71 mm en todo el espacio de trabajo."));
C.push(P("Por eso se limitó q3 a [−160°, −10°]: el robot nunca entra en una singularidad, pero sí puede acercarse a la de codo extendido."));
C.push(...figura(FIG + "/fig05_jacobiano_singularidad.png", 6.5, "Izquierda: manipulabilidad |det J| en la sección del espacio de trabajo. Derecha: velocidades articulares necesarias para mover el TCP a 20 mm/s cuando el codo se acerca a la singularidad."));
C.push(H2("12.3 Consecuencias sobre el movimiento"));
C.push(...tabla([
  ["Configuración (q2 = 30°)", "q3", "det J (m³)", "Número de condición", "q̇2 (°/s)", "q̇3 (°/s)"],
  ["Codo a 90°", "−90°", "1.03 × 10⁻³", "3.3", "−7.2", "19.6"],
  ["Codo abierto", "−30°", "6.43 × 10⁻⁴", "10.9", "−28.6", "53.5"],
  ["Casi extendido (límite)", "−12°", "2.62 × 10⁻⁴", "26.3", "−65.5", "125.2"],
  ["Extendido (singular)", "0°", "0", "∞", "∞", "∞"],
], [2600, 900, 1500, 1500, 1430, 1430], "Efecto de acercarse a la singularidad de codo extendido (TCP a 20 mm/s hacia delante).", { centrar: true, resaltar: (i) => i === 3 }));
C.push(P("Al acercarse a q3 = 0, las velocidades articulares necesarias para una misma velocidad cartesiana **crecen sin límite**: con q3 = −12° ya hacen falta 125 °/s en el codo, 6.4 veces más que con el codo a 90°. Hay tres consecuencias prácticas:"));
C.push(N("Cerca del borde exterior el robot se vuelve lento: los servos MG90S saturan a unos 230 °/s.", "consec"));
C.push(N("Un pequeño error en los ángulos produce un error grande en la dirección radial, así que se pierde precisión.", "consec"));
C.push(N("La cinemática inversa se vuelve sensible: una pequeña variación del objetivo cambia mucho q2 y q3.", "consec"));
C.push(P("Por eso las estaciones de la tarea se colocaron a 150 mm del eje, donde la manipulabilidad es alta (zona clara de la Figura 9), y no en el borde de 197 mm."));

// 13. Trayectorias
C.push(H1("13. Generación de trayectoria"));
C.push(H2("13.1 Puntos de la trayectoria"));
C.push(P("La tarea de Pick & Place se planificó como una secuencia: **punto inicial → puntos intermedios → punto objetivo → posición final**. En cada punto el robot se detiene, es decir, con velocidad nula:"));
C.push(...tabla([
  ["#", "Punto", "TCP (mm)", "Duración del tramo hasta el siguiente (s)"],
  ["0", "Inicial (reposo)", "(120.0, −1.9, 100.0)", "1.0"],
  ["1", "Sobre A (aproximación)", "(144.4, 37.0, 90.0)", "0.8"],
  ["2", "Agarre en A (intermedio)", "(144.4, 37.0, 50.0)", "0.8"],
  ["3", "Sobre A (salida)", "(144.4, 37.0, 95.0)", "1.6"],
  ["4", "Sobre B (aproximación)", "(104.7, −107.4, 95.0)", "0.8"],
  ["5", "Entrega en B (objetivo)", "(104.7, −107.4, 52.0)", "0.8"],
  ["6", "Sobre B (salida)", "(104.7, −107.4, 90.0)", "1.2"],
  ["7", "Final (reposo)", "(120.0, −1.9, 100.0)", "-"],
], [600, 3000, 2800, 2960], "Puntos de paso de la trayectoria de Pick & Place.", { centrar: true }));
C.push(H2("13.2 Métodos de interpolación"));
C.push(P("En cada tramo se interpola en el **espacio articular**: q(t) = q₀ + (q_f − q₀) · s(t), con s(0) = 0 y s(T) = 1. Se implementaron tres perfiles s(t), con τ = t/T:"));
C.push(P("**Interpolación cúbica.** Posición y velocidad nulas en los extremos:"));
C.push(EQ("s(τ) = 3τ² − 2τ³,     ṡ = 6(τ − τ²)/T,     s̈ = (6 − 12τ)/T²", 13));
C.push(P("**Interpolación quíntica.** Posición, velocidad y aceleración nulas en los extremos:"));
C.push(EQ("s(τ) = 10τ³ − 15τ⁴ + 6τ⁵,     ṡ = 30(τ² − 2τ³ + τ⁴)/T,     s̈ = 60(τ − 3τ² + 2τ³)/T²", 14));
C.push(P("**Perfil trapezoidal de velocidad.** Aceleración constante durante un 25 % del tiempo, velocidad de crucero v_max = 1/(0.75 T) y frenado simétrico."));
C.push(...figura(FIG + "/fig06_perfiles_comparacion.png", 6.5, "Comparación de los tres perfiles para un tramo de 2 s: posición, velocidad y aceleración normalizadas."));
C.push(H2("13.3 Gráficas de la trayectoria de la tarea"));
C.push(...figura(FIG + "/fig07_trayectoria_articular.png", 6.5, "Posición, velocidad y aceleración articulares de la tarea completa (quíntica, línea continua; cúbica, discontinua)."));
C.push(...figura(FIG + "/fig08_trayectoria_cartesiana.png", 6.5, "Trayectoria seguida por el efector final (izquierda) y su rapidez (derecha)."));
C.push(H2("13.4 Comparación de métodos"));
const T = (i) => tray[i];
C.push(...tabla([
  ["Perfil", "v máx q1 / q2 / q3 (°/s)", "a máx q1 / q2 / q3 (°/s²)", "Aceleración al arrancar (°/s²)", "Duración (s)"],
  ["Cúbico", `${T(1)[1]} / ${T(1)[2]} / ${T(1)[3]}`, `${T(1)[4]} / ${T(1)[5]} / ${T(1)[6]}`, T(1)[7], T(1)[8]],
  ["Quíntico", `${T(2)[1]} / ${T(2)[2]} / ${T(2)[3]}`, `${T(2)[4]} / ${T(2)[5]} / ${T(2)[6]}`, T(2)[7], T(2)[8]],
], [1500, 2300, 2300, 1900, 1360], "Comparación cuantitativa entre interpolación cúbica y quíntica para la misma tarea.", { centrar: true }));
C.push(P("Las dos llegan a los mismos puntos en el mismo tiempo, pero se comportan distinto:"));
C.push(B("**La cúbica** necesita menos velocidad pico, un 25 % menos (56 frente a 70 °/s en la base), pero la aceleración **salta** de golpe al empezar y al terminar cada tramo: hasta 138 °/s² en t = 0. Ese salto supone un _jerk_ infinito, que en un servo real produce vibraciones y golpes en los engranajes."));
C.push(B("**La quíntica** arranca y para con **aceleración nula**, así que el movimiento es suave y sin golpes. A cambio necesita un 25 % más de velocidad pico, una diferencia aceptable porque sigue muy por debajo del límite del servo (unos 230 °/s)."));
C.push(B("**La trapezoidal** es la de menor velocidad pico para un tiempo dado, pero tiene discontinuidades de aceleración en cuatro instantes por tramo."));
C.push(P("**Decisión:** en la simulación se usa la **cúbica** para los movimientos cartesianos de la demo. Se aplica en coordenadas cilíndricas (giro, alcance, altura), lo que da tramos casi rectos al bajar y subir sobre los objetos. La **quíntica** en el espacio articular se usa en la prueba final y en la validación, porque genera el movimiento más suave entre dos posturas cualesquiera."));

// 14. Implementacion computacional
C.push(H1("14. Implementación computacional"));
C.push(P("Todo el trabajo es reproducible a partir de los archivos del proyecto. La cadena de herramientas es esta:"));
C.push(N("**Onshape:** ensamblaje del robot. Las posiciones de las piezas se calcularon en Python y se aplicaron con la API REST de Onshape.", "cadena"));
C.push(N("**tools/poses_onshape.json:** matrices de posición de las 17 piezas, extraídas del ensamblaje.", "cadena"));
C.push(N("**tools/generar_mundo.py:** construye el mundo de Webots a partir de esas poses (cuerpos, articulaciones, masas, contactos, rampa y compuerta) y escribe las constantes cinemáticas (kinematica.py).", "cadena"));
C.push(N("**analisis/modelo.py:** modelo matemático (DH, cinemática directa e inversa, Jacobiano, límites y trayectorias).", "cadena"));
C.push(N("**analisis/generar_figuras.py:** espacio de trabajo, manipulabilidad, trayectorias y gráficas de los datos de Webots.", "cadena"));
C.push(N("**controllers/eezybot_demo/eezybot_demo.py:** controlador de Webots con la demo, el modo manual, la prueba final, la validación y el registro de datos.", "cadena"));
C.push(...tabla([
  ["Archivo", "Contenido principal"],
  ["analisis/modelo.py", "tabla_dh, matriz_dh, directa, inversa, jacobiano, det_jacobiano, cubica, quintica, trapezoidal"],
  ["analisis/generar_figuras.py", "Figuras 5 a 12, 18 y 19, y tablas CSV de resultados"],
  ["controllers/eezybot_demo/eezybot_demo.py", "ik, aplicar (acoplamiento del paralelogramo), Brazo.ir (cúbica), Brazo.ir_articular (quíntica), prueba_final, validar"],
  ["controllers/eezybot_demo/objetivo.txt", "Posición objetivo de la prueba final (x y z en mm)"],
  ["tools/probar.ps1", "Prueba automática sin ventana (N ciclos de la tarea)"],
  ["worlds/eezybotarm.wbt", "Mundo de Webots: robot, pedestales, cubo, rampa, compuerta y pelota"],
], [3800, 5560], "Organización del código."));
C.push(H2("14.1 Versión en MATLAB"));
C.push(P("El mismo modelo está implementado en **MATLAB** en la carpeta _robot_webots/matlab_. Funciona también en GNU Octave y no necesita toolboxes. Cada función está en su propio archivo:"));
C.push(...tabla([
  ["Archivo", "Función"],
  ["eezy_parametros.m", "Geometría (d1, L1, L2, a4, φ4, d4) y límites articulares"],
  ["eezy_dh.m / eezy_matriz_dh.m", "Tabla DH y matriz homogénea de cada eslabón"],
  ["eezy_directa.m / eezy_directa_cerrada.m", "Cinemática directa (producto de matrices DH y fórmula cerrada)"],
  ["eezy_inversa.m / eezy_limites.m", "Cinemática inversa geométrica, comprobación de límites y motivo cuando no se alcanza"],
  ["eezy_jacobiano.m", "Jacobiano analítico 3×3, determinante y manipulabilidad"],
  ["eezy_perfil.m / eezy_trayectoria.m", "Perfiles cúbico, quíntico y trapezoidal; trayectoria por puntos"],
  ["eezy_dibujar.m", "Dibujo y animación 3D del brazo"],
  ["main_eezybot.m", "Script principal: tabla DH, matrices, validación con los datos de Webots, cinemática inversa, espacio de trabajo, Jacobiano, trayectorias y animación"],
  ["prueba_final.m", "Desafío del docente: pide (x, y, z), comprueba si es alcanzable, calcula la cinemática inversa, verifica límites y anima una trayectoria quíntica"],
], [3600, 5760], "Archivos del modelo en MATLAB."));
C.push(P("Para usarlo se abre MATLAB en esa carpeta y se ejecuta _main_eezybot_. Las figuras se guardan en _matlab/figuras_. La prueba final se ejecuta con _prueba_final_."));
C.push(H2("14.2 Modelo del robot en Webots"));
C.push(P("En Webots no se pueden cerrar los paralelogramos de forma estable, así que el robot se modeló como un **árbol de 11 cuerpos** con su articulación cada uno. Los cuatro motores reales son base, hombro, palanca y pinza. Las articulaciones de las bielas y del triángulo se mueven con la misma ley que imponen los paralelogramos (función _aplicar_):"));
C.push(EQ("Δcodo = Δβ − Δα,     Δtriángulo = −Δα,     Δmuñeca = −Δβ", 15));
C.push(EQ("Δbiela trasera = Δα,     Δbiela motriz = Δα − Δβ,     Δbiela delantera = Δβ", 16));
C.push(P("Así el movimiento es **cinemáticamente exacto**: cada biela queda paralela a su eslabón, como en el robot real, y la pinza siempre horizontal. Cada cuerpo tiene su masa y su centro de masas, calculados a partir de las mallas. Los motores tienen la velocidad máxima de un MG90S, unos 4 rad/s, y ganancia proporcional P = 60."));

// 15. Simulacion y pruebas
C.push(H1("15. Simulación y pruebas"));
C.push(P("La simulación se ejecuta en **Webots R2025a** (archivo _worlds/eezybotarm.wbt_) con un paso de integración de 4 ms. Las Figuras 13 a 17 muestran las dos tareas."));
C.push(...figura(RW + "/capturas/1_agarre.jpg", 4.2, "Tarea 1: agarre del cubo en el pedestal A."));
C.push(...figura(RW + "/capturas/3_entrega.jpg", 4.2, "Tarea 1: entrega del cubo en el pedestal B."));
C.push(...figura(RW + "/capturas/4_pelota_agarre.jpg", 4.2, "Tarea 2: agarre de la pelota en el nido, al final del carril de la rampa."));
C.push(...figura(RW + "/capturas/5_pelota_embudo.jpg", 4.2, "Tarea 2: la pelota se suelta sobre el embudo (z = 113 mm)."));
C.push(...figura(RW + "/capturas/6_pelota_compuerta.jpg", 4.2, "Tarea 2: el brazo vuelve al reposo mientras la pelota baja hasta la compuerta."));
C.push(H2("15.1 Prueba de funcionamiento continuo"));
C.push(P("Con _tools/probar.ps1 -ciclos 10_ la simulación se ejecuta sin ventana y comprueba cada ciclo: que el objeto se levante más de 30 mm y que quede a menos de 10 mm (cubo) o 6 mm (pelota) de su destino."));
C.push(...tabla([
  ["Tarea", "Ciclos", "Correctos", "Elevación del objeto", "Error de entrega"],
  ["Cubo A ↔ B", "5", "5", "44–45 mm", "0.1–3.4 mm"],
  ["Pelota: nido → embudo → nido", "5", "5", "90–92 mm", "0.7 mm"],
  ["Total", "10", "10 (100 %)", "-", "-"],
], [3000, 1100, 1500, 1880, 1880], "Resultado de la prueba de 10 ciclos consecutivos.", { centrar: true }));
C.push(H2("15.2 Seguimiento de la trayectoria"));
C.push(P(`Durante la demo completa (${(22.8).toFixed(1)} s) se registraron cada 4 ms los ángulos de referencia, los ángulos medidos por los sensores de posición y la posición real del TCP. El error de seguimiento máximo es de **${errMax.toFixed(2)}°**, y el 95 % del tiempo está por debajo de **${errP95.toFixed(2)}°**. Es el retraso propio de un servo con control proporcional, y desaparece cuando el robot se detiene.`));
C.push(...figura(FIG + "/fig09_webots_registro.png", 6.5, "Ángulos de referencia y medidos en Webots durante la demo completa, y error de seguimiento."));
C.push(...figura(FIG + "/fig10_webots_tcp_3d.png", 4.4, "Trayectoria del TCP medida en Webots durante un ciclo de cubo y uno de pelota."));
C.push(H2("15.3 Prueba o desafío final"));
C.push(P("Para demostrar que el modelo matemático funciona de verdad y no es una animación preparada, el controlador incluye un **modo de prueba final**. El docente escribe una posición cualquiera en _controllers/eezybot_demo/objetivo.txt_ y pulsa **T** en Webots. El sistema hace estos pasos:"));
C.push(N("Determina si la posición es alcanzable: giro de la base, alcance de los eslabones y límites articulares. Si no lo es, explica por qué.", "desafio"));
C.push(N("Calcula la configuración articular con la cinemática inversa geométrica.", "desafio"));
C.push(N("Verifica que se respeten los límites de q1, q2, q3 y β.", "desafio"));
C.push(N("Genera una trayectoria quíntica en el espacio articular, con una duración proporcional al mayor giro necesario.", "desafio"));
C.push(N("La ejecuta en la simulación y mide el TCP real para dar el error final.", "desafio"));
C.push(...tabla([
  ["Objetivo (mm)", "Resultado", "q1, q2, q3 (°)", "Error medido"],
  ["(150, 60, 90)", "Alcanzable", "22.49, 63.98, −84.62", "0.00 mm"],
  ["(120, −80, 40)", "Alcanzable", "−32.92, 50.64, −109.07", "0.00 mm"],
  ["(250, 0, 100)", "No alcanzable: necesita 205.5 mm de alcance y el brazo llega a 160 mm", "-", "-"],
  ["(−100, −100, 80)", "No alcanzable: la base tendría que girar −134.2° (límite ±110°)", "-", "-"],
  ["(60, 0, 200)", "No alcanzable: la solución viola los límites articulares", "-", "-"],
], [1700, 4000, 2160, 1500], "Resultados del modo de prueba final con cinco posiciones objetivo.", { centrar: true }));

// 16. Analisis de resultados
C.push(H1("16. Análisis de resultados"));
C.push(B("**Correspondencia entre diseño y modelo.** Los parámetros DH salen directamente de los agujeros de las piezas de Onshape, y la cinemática directa coincide con el robot simulado con un error de 0.001 mm. El modelo describe el mecanismo real, no uno idealizado."));
C.push(B("**Grados de libertad.** El análisis de Grübler confirma que los paralelogramos no añaden movilidad: el robot tiene 3 GDL de posicionamiento y 1 de pinza. La contrapartida es que no se puede elegir la orientación de la pinza, pero para un Pick & Place con objetos simétricos no hace falta."));
C.push(B("**Cinemática inversa.** La solución geométrica es exacta (error de 10⁻¹⁰ rad) y muy rápida, así que se puede calcular en cada paso de control (4 ms). El modo de prueba final distingue tres motivos distintos por los que un punto puede no ser alcanzable."));
C.push(B("**Espacio de trabajo.** Es un sector anular de 71–197 mm de radio y 220° de giro. El mayor límite práctico es β ≥ −75°, que impide bajar mucho la pinza cerca de la base. Por eso los objetos se sitúan sobre pedestales."));
C.push(B("**Singularidades.** La única singularidad alcanzable en teoría (codo extendido) queda fuera por el límite q3 ≤ −10°. Aun así, cerca del borde exterior las velocidades necesarias se multiplican por 6, y por eso las estaciones se ubicaron en la zona de alta manipulabilidad."));
C.push(B("**Trayectorias.** La quíntica es más suave que la cúbica, porque elimina los saltos de aceleración, a cambio de un 25 % más de velocidad pico. El seguimiento en Webots tiene un error de 1.4° como máximo, y en reposo el error es nulo."));
C.push(B("**Simulación.** El 100 % de los 10 ciclos fueron correctos. Durante las pruebas se detectaron y corrigieron tres problemas físicos reales. (1) Los dedos abiertos formaban una cuña que expulsaba el objeto; se resolvió con superficies de contacto paralelas al agarrar. (2) Los pequeños errores se acumulaban de un ciclo a otro; se resolvió localizando el objeto antes de cada agarre. (3) La pelota «dormida» del motor físico no reaccionaba al abrir la compuerta."));

// 17. Conclusiones
C.push(H1("17. Conclusiones"));
[
  "Se diseñó y ensambló en Onshape un manipulador de 4 GDL (EEZYbotARM MK1) con sus dimensiones reales, y se verificó que todas las articulaciones quedan alineadas y sin interferencias.",
  "El criterio de Grübler–Kutzbach demuestra que el mecanismo con paralelogramos tiene 2 GDL en el plano; con la base y la pinza suma 4 GDL, de los cuales 3 posicionan el TCP.",
  "El modelo Denavit-Hartenberg, con una articulación pasiva que representa el paralelogramo, describe el robot con exactitud: la cinemática directa coincide con la simulación con un error de 0.001 mm.",
  "La cinemática inversa geométrica resuelve cualquier punto alcanzable, comprueba los límites e informa del motivo cuando un punto no se puede alcanzar.",
  "El espacio de trabajo es un sector anular de 71 a 197 mm de radio, de 15 a 172 mm de altura y con 220° de giro de base.",
  "El Jacobiano tiene determinante −L1·L2·sin(q3)·r: el robot es singular con el codo extendido o plegado, configuraciones que se evitan con el límite de q3. Al acercarse a ellas, las velocidades articulares crecen rápidamente.",
  "La interpolación quíntica produce movimientos más suaves que la cúbica, porque la aceleración es continua y nula en los extremos.",
  "La simulación en Webots ejecuta la tarea completa con física real, con un 100 % de ciclos correctos, y supera la prueba de una posición objetivo arbitraria. El proyecto queda listo como base para la Unidad II: dinámica (las masas ya están en el modelo), control de los servos y sensores.",
].forEach((t) => C.push(N(t, "conclusiones")));

// 18. Referencias
C.push(H1("18. Referencias bibliográficas"));
[
  "Craig, J. J. (2018). _Introduction to Robotics: Mechanics and Control_ (4.ª ed.). Pearson.",
  "Spong, M. W., Hutchinson, S. y Vidyasagar, M. (2020). _Robot Modeling and Control_ (2.ª ed.). Wiley.",
  "Siciliano, B., Sciavicco, L., Villani, L. y Oriolo, G. (2009). _Robotics: Modelling, Planning and Control_. Springer.",
  "Barrientos, A., Peñín, L. F., Balaguer, C. y Aracil, R. (2007). _Fundamentos de Robótica_ (2.ª ed.). McGraw-Hill.",
  "Mohd Zaman, M. H. et al. (2021). Kinematic Analysis for Trajectory Planning of Open-Source 4-DoF Robot Arm. ResearchGate (referencia indicada en el enunciado).",
  "Fadlalla, A. et al. Kinematics Modeling of a 4-DOF Robotic Arm. ResearchGate (referencia indicada en el enunciado).",
  "Lens, T. y von Stryk, O. Dynamic Modeling of the 4 DoF BioRob Series Elastic Robot Arm for Simulation and Control. ResearchGate (referencia indicada en el enunciado).",
  "daGHIZmo (2015). EEZYbotARM. Thingiverse, thing:1015238. https://www.thingiverse.com/thing:1015238",
  "theGHIZmo (2015). EEZYbotARM: 19 Steps. Instructables. https://www.instructables.com/EEZYbotARM/",
  "Cyberbotics (2025). Webots R2025a Reference Manual. https://cyberbotics.com/doc/reference/",
  "PTC (2026). Onshape REST API Documentation. https://onshape-public.github.io/docs/",
].forEach((t) => C.push(N(t, "referencias")));

// 19. Anexos
C.push(H1("19. Anexos y código fuente"));
C.push(H2("Anexo A. Matriz de cumplimiento de los requisitos del enunciado"));
C.push(...tabla([
  ["Requisito del enunciado", "Dónde se cumple"],
  ["6.1 Definición del problema y diagrama de la tarea", "Sección 2 y Figura 1"],
  ["6.2 Diseño del manipulador (base, eslabones, articulaciones, efector, GDL, dimensiones, límites)", "Secciones 5 y 6; Tablas 2 a 5"],
  ["6.3 Sistemas de referencia", "Sección 7 y Figura 5"],
  ["6.4 Modelo DH (parámetros, tabla, matrices individuales y total)", "Sección 8"],
  ["6.5 Cinemática directa y validación en varias configuraciones", "Sección 9, Tabla 8 y Figura 6"],
  ["6.6 Cinemática inversa y respeto de límites", "Sección 10, Tabla 9"],
  ["6.7 Espacio de trabajo (regiones, límites, restricciones, gráfico)", "Sección 11, Figuras 7 y 8"],
  ["6.8 Jacobiano y al menos una singularidad", "Sección 12, Figura 9, Tabla 10"],
  ["6.9 Trayectoria (inicial → intermedios → objetivo → final), método y gráficas", "Sección 13, Figuras 10 a 12, Tablas 11 y 12 (cúbica, quíntica y trapezoidal)"],
  ["6.10 Simulación funcional", "Sección 15 (Webots R2025a)"],
  ["7. Prueba o desafío final", "Sección 15.3 (modo T en Webots, Tabla 16) y prueba_final.m en MATLAB"],
  ["Producto 2. Modelo computacional", "Sección 14; Anexos B, C y E (Python y MATLAB)"],
  ["Producto 3. Modelo del manipulador", "Onshape (robot_1, robot_2) y modelo de Webots"],
  ["Producto 5. Evidencias gráficas", "Figuras 7 a 19"],
], [5400, 3960], "Correspondencia entre los requisitos del enunciado y esta memoria."));
C.push(H2("Anexo B. Modelo cinemático (analisis/modelo.py)"));
C.push(...codigo(fs.readFileSync(RW + "/analisis/modelo.py", "utf8").trim()));
C.push(H2("Anexo C. Extractos del controlador de Webots"));
C.push(P("Funciones principales de _controllers/eezybot_demo/eezybot_demo.py_: cinemática inversa en el controlador, acoplamiento de los paralelogramos, trayectoria quíntica y prueba final."));
C.push(...codigo(extraer(RW + "/controllers/eezybot_demo/eezybot_demo.py", ["ik", "aplicar", "quintica", "prueba_final"])));
C.push(H2("Anexo D. Cómo ejecutar el proyecto"));
C.push(N("MATLAB: abrir la carpeta _robot_webots/matlab_ y ejecutar _main_eezybot_ (análisis completo) o _prueba_final_ (desafío del docente).", "ejecutar"));
C.push(N("Abrir Webots R2025a → File → Open World → _robot_webots/worlds/eezybotarm.wbt_ y pulsar ▶. La demo arranca sola.", "ejecutar"));
C.push(N("Teclas: **M** cambia entre modo automático y manual; las flechas y **W/S** mueven el TCP; **O/C** abren y cierran la pinza; **P** acciona la compuerta; **H** lleva el brazo al reposo; **T** ejecuta la prueba final.", "ejecutar"));
C.push(N("Prueba final: editar la última línea de _controllers/eezybot_demo/objetivo.txt_ (por ejemplo 150 60 90), guardar y pulsar **T**. La consola de Webots muestra el resultado.", "ejecutar"));
C.push(N("Gráficas: _python analisis/generar_figuras.py_ regenera todas las figuras de esta memoria.", "ejecutar"));
C.push(N("Prueba automática: _powershell -ExecutionPolicy Bypass -File tools\\probar.ps1 -ciclos 10_.", "ejecutar"));

C.push(H2("Anexo E. Código MATLAB (extractos)"));
C.push(P("Funciones principales de la carpeta _robot_webots/matlab_. El resto de archivos se describe en la Tabla 14."));
for (const f of ["eezy_parametros.m", "eezy_directa.m", "eezy_inversa.m", "eezy_jacobiano.m", "eezy_perfil.m"]) {
  C.push(H3(f));
  C.push(...codigo(fs.readFileSync(RW + "/matlab/" + f, "utf8").trim()));
}

// ---------- documento ----------
const listaNum = (ref) => ({ reference: ref, levels: [{ level: 0, format: LevelFormat.DECIMAL, text: "%1.", alignment: AlignmentType.LEFT,
  style: { paragraph: { indent: { left: 540, hanging: 360 } } } }] });
const doc = new Document({
  creator: "Alex Flores",
  title: "Memoria técnica - Proyecto de Unidad I - EEZYbotARM",
  description: "Diseño, modelado cinemático y simulación de un manipulador robótico de 4 GDL",
  styles: {
    default: { document: { run: { font: "Calibri", size: 22 } } },
    paragraphStyles: [
      { id: "Heading1", name: "Heading 1", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { size: 32, bold: true, color: AZUL, font: "Calibri" }, paragraph: { spacing: { before: 120, after: 200 }, outlineLevel: 0 } },
      { id: "Heading2", name: "Heading 2", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { size: 26, bold: true, color: AZUL2, font: "Calibri" }, paragraph: { spacing: { before: 240, after: 120 }, outlineLevel: 1, keepNext: true } },
      { id: "Heading3", name: "Heading 3", basedOn: "Normal", next: "Normal", quickFormat: true,
        run: { size: 23, bold: true, color: "404040", font: "Calibri" }, paragraph: { spacing: { before: 160, after: 80 }, outlineLevel: 2, keepNext: true } },
    ],
  },
  numbering: {
    config: [
      { reference: "vinetas", levels: [
        { level: 0, format: LevelFormat.BULLET, text: "•", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 540, hanging: 300 } } } },
        { level: 1, format: LevelFormat.BULLET, text: "–", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 1080, hanging: 300 } } } }] },
      ...["numeros", "objetivos", "razones", "consec", "cadena", "desafio", "conclusiones", "referencias", "ejecutar"].map(listaNum),
    ],
  },
  features: { updateFields: true },
  sections: [{
    properties: { page: { size: { width: 12240, height: 15840 }, margin: { top: 1440, right: 1440, bottom: 1440, left: 1440 } }, titlePage: true },
    headers: { default: new Header({ children: [new Paragraph({ alignment: AlignmentType.RIGHT,
      border: { bottom: { style: BorderStyle.SINGLE, size: 4, color: "A6A6A6", space: 4 } },
      children: [new TextRun({ text: "Proyecto de Unidad I · Manipulador de 4 GDL (EEZYbotARM)", size: 16, color: "808080" })] })] }) },
    footers: { default: new Footer({ children: [new Paragraph({ alignment: AlignmentType.CENTER,
      children: [new TextRun({ text: "Página ", size: 16, color: "808080" }), new TextRun({ children: [PageNumber.CURRENT], size: 16, color: "808080" }),
        new TextRun({ text: " de ", size: 16, color: "808080" }), new TextRun({ children: [PageNumber.TOTAL_PAGES], size: 16, color: "808080" })] })] }) },
    children: C,
  }],
});
Packer.toBuffer(doc).then((buf) => { fs.writeFileSync(SALIDA, buf); console.log("escrito", SALIDA, buf.length, "bytes;", nFig, "figuras;", nTab, "tablas"); });
