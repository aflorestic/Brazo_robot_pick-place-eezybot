// Genera Informe_Lab_Dinamica_EEZYbot.docx a partir de dinamica/resultados/.
// Uso: cd dinamica/informe && node generar_informe.js
const fs = require("fs");
const path = require("path");
const {
  Document, Packer, Paragraph, TextRun, Table, TableRow, TableCell, ImageRun, HeadingLevel,
  AlignmentType, WidthType, ShadingType, BorderStyle, PageBreak, LevelFormat, Header, PageNumber,
} = require("docx");

const RES = path.join(__dirname, "..", "resultados");
// Formato APA 7: Times New Roman 12, texto negro, interlineado doble, márgenes de 2,54 cm,
// sangría de 1,27 cm en la primera línea, alineado a la izquierda, tablas sin color.
const FUENTE = "Times New Roman";
const NEGRO = "000000";
const DOBLE = 480;
const SANGRIA = 720;

// ---------- datos ----------
function csv(rel) {
  const txt = fs.readFileSync(path.join(RES, rel), "utf8").trim().split(/\r?\n/);
  const partir = (l) => {
    const out = []; let cur = "", q = false;
    for (const ch of l) {
      if (ch === '"') q = !q; else if (ch === "," && !q) { out.push(cur); cur = ""; } else cur += ch;
    }
    out.push(cur); return out;
  };
  const enc = partir(txt[0]);
  return txt.slice(1).map((l) => { const v = partir(l); const o = {}; enc.forEach((k, i) => (o[k] = v[i])); return o; });
}
const n = (x, d = 1) => Number(x).toFixed(d).replace(".", ",");
const mNm = (x) => n(Number(x) * 1000, 1);
const t1 = csv("sesion1/tabla1_resumen.csv");
const t1p = csv("sesion1/tabla1_piezas.csv");
const t2 = csv("sesion1/tabla2_torque_gravitacional.csv");
const t3 = csv("sesion2/tabla3_trayectoria.csv");
const t4 = csv("sesion2/tabla4_simulacion.csv");
const ver = csv("sesion2/verificacion_modelo.csv");
const t5 = csv("sesion3_simulada/tabla5_calibracion.csv");
const t6 = csv("sesion3_simulada/tabla6_error.csv");
const params = JSON.parse(fs.readFileSync(path.join(__dirname, "..", "datos", "parametros.json"), "utf8"));
const masaTotal = t1p.reduce((s, r) => s + Number(r.masa_kg), 0);

// ---------- ayudas de formato ----------
function runs(texto, opc = {}) {
  // **negrita**, *cursiva*; los `códigos` se escriben como texto normal (APA: misma fuente)
  texto = texto.replace(/`/g, "");
  const partes = []; const re = /(\*\*[^*]+\*\*|\*[^*]+\*)/g; let i = 0, m;
  const tr = (t, extra = {}) => new TextRun({ text: t, size: opc.size, italics: opc.italics, bold: opc.bold, ...extra });
  while ((m = re.exec(texto))) {
    if (m.index > i) partes.push(tr(texto.slice(i, m.index)));
    const s = m[0];
    partes.push(s.startsWith("**") ? tr(s.slice(2, -2), { bold: true }) : tr(s.slice(1, -1), { italics: !opc.italics }));
    i = m.index + s.length;
  }
  if (i < texto.length) partes.push(tr(texto.slice(i)));
  return partes;
}
// Párrafo APA: doble espacio, sin espacio extra entre párrafos, sangría de primera línea
const p = (texto, opc = {}) => new Paragraph({
  spacing: { before: 0, after: 0, line: opc.linea || DOBLE },
  indent: opc.centro || opc.sinSangria ? undefined : { firstLine: SANGRIA },
  alignment: opc.centro ? AlignmentType.CENTER : AlignmentType.LEFT,
  keepNext: opc.keepNext, children: runs(texto, opc),
});
const h1 = (t) => new Paragraph({ heading: HeadingLevel.HEADING_1, children: [new TextRun(t)] });
const h2 = (t) => new Paragraph({ heading: HeadingLevel.HEADING_2, children: [new TextRun(t)] });
const h3 = (t) => new Paragraph({ heading: HeadingLevel.HEADING_3, children: [new TextRun(t)] });
const vineta = (t) => new Paragraph({ numbering: { reference: "vinetas", level: 0 }, spacing: { before: 0, after: 0, line: DOBLE }, children: runs(t) });
const num = (t, ref = "numeros") => new Paragraph({ numbering: { reference: ref, level: 0 }, spacing: { before: 0, after: 0, line: DOBLE }, children: runs(t) });
const formula = (t) => new Paragraph({ alignment: AlignmentType.CENTER, spacing: { line: DOBLE }, children: [new TextRun({ text: t, italics: true })] });
const salto = () => new Paragraph({ children: [new PageBreak()] });
const vacio = () => new Paragraph({ spacing: { line: DOBLE }, children: [] });

// Tabla y figura al estilo APA: número en negrita, título en cursiva, nota debajo
const rotulo = (tipo, numero, titulo) => [
  new Paragraph({ spacing: { before: 240, after: 0, line: DOBLE }, keepNext: true, children: [new TextRun({ text: `${tipo} ${numero}`, bold: true })] }),
  new Paragraph({ spacing: { before: 0, after: 0, line: DOBLE }, keepNext: true, children: [new TextRun({ text: titulo, italics: true })] }),
];
const nota = (texto) => new Paragraph({ spacing: { before: 0, after: 240, line: DOBLE }, children: [new TextRun({ text: "Nota. ", italics: true }), ...runs(texto)] });

const ANCHO = 9026; // A4 con márgenes de 2,54 cm
const linea = { style: BorderStyle.SINGLE, size: 8, color: NEGRO };
const nada = { style: BorderStyle.NONE, size: 0, color: "FFFFFF" };
function tabla(enc, filas, anchos, opc = {}) {
  const total = anchos.reduce((a, b) => a + b, 0);
  const w = anchos.map((a) => Math.round((a / total) * ANCHO));
  w[w.length - 1] += ANCHO - w.reduce((a, b) => a + b, 0);
  const ultima = filas.length - 1;
  // APA: solo líneas horizontales (arriba, bajo el encabezado y al final), sin color ni líneas verticales
  const celda = (txt, i, cab, k) => new TableCell({
    width: { size: w[i], type: WidthType.DXA },
    borders: { top: cab ? linea : nada, bottom: cab || k === ultima ? linea : nada, left: nada, right: nada },
    margins: { top: 40, bottom: 40, left: 80, right: 80 },
    children: [new Paragraph({ spacing: { line: 240 }, alignment: i === 0 && !opc.centrarPrimera ? AlignmentType.LEFT : AlignmentType.CENTER,
      children: [new TextRun({ text: String(txt), size: 20 })] })],
  });
  return new Table({
    width: { size: ANCHO, type: WidthType.DXA }, columnWidths: w,
    borders: { top: nada, bottom: nada, left: nada, right: nada, insideHorizontal: nada, insideVertical: nada },
    rows: [new TableRow({ tableHeader: true, children: enc.map((t, i) => celda(t, i, true, -1)) }),
      ...filas.map((f, k) => new TableRow({ cantSplit: true, children: f.map((t, i) => celda(t, i, false, k)) }))],
  });
}
function imagen(rel, ancho_cm) {
  const ruta = path.join(RES, rel);
  const buf = fs.readFileSync(ruta);
  const wpx = buf.readUInt32BE(16), hpx = buf.readUInt32BE(20);
  const ancho = ancho_cm * 37.8;
  return new Paragraph({ alignment: AlignmentType.CENTER, keepNext: true, spacing: { before: 0, after: 0 },
    children: [new ImageRun({ type: "png", data: buf, transformation: { width: ancho, height: (ancho * hpx) / wpx } })] });
}
const figura = (numero, titulo, rel, ancho_cm, textoNota) =>
  [...rotulo("Figura", numero, titulo), imagen(rel, ancho_cm), ...(textoNota ? [nota(textoNota)] : [vacio()])];

// ---------- contenido ----------
const R = require("./referencias.json");
// Citas APA 7 (autor, año). cita() = parentética; citaIn() = para usar dentro de un paréntesis.
const citaIn = (clave) => { const r = R.find((x) => x.clave === clave); if (!r) throw new Error("sin referencia " + clave); return r.cita; };
const cita = (clave) => `(${citaIn(clave)})`;
// Cita narrativa: "Romero (2018)"
const citaN = (clave) => { const c = citaIn(clave); const k = c.lastIndexOf(", "); return `${c.slice(0, k)} (${c.slice(k + 2)})`; };
const hijos = [];
const add = (...x) => hijos.push(...x);

// Portada APA 7 (trabajo de estudiante): título en negrita en la mitad superior, luego autores,
// institución, curso, docente y fecha, todo centrado y a doble espacio.
const centrado = (t, opc = {}) => new Paragraph({ alignment: AlignmentType.CENTER, spacing: { before: 0, after: 0, line: DOBLE }, children: [new TextRun({ text: t, bold: opc.bold })] });
const TITULO = "Dinámica del manipulador EEZYbotARM MK1 de cuatro grados de libertad: modelado, simulación y validación experimental";
const g2 = (c, a) => t2.find((r) => r.carga_g === c && r.articulacion === a);
add(
  vacio(), vacio(), vacio(),
  centrado(TITULO, { bold: true }),
  vacio(),
  centrado("Breyan Huisa Condori (2021-119085), Samuel Aquima Ibañez (2022-119042),"),
  centrado("Diana Espinoza Yufra (2022-119019), Sebastian Flores Ccalli (2022-119069)"),
  centrado("y Alex Javier Flores Ticona (2022-119072)"),
  vacio(),
  centrado("Universidad Nacional Jorge Basadre Grohmann"),
  centrado("Robótica (10.º ciclo), Lab 01: Dinámica de manipuladores"),
  centrado("Código de la estación: KIT 1"),
  centrado("Docente: Reynaldo Alfonte Zapana"),
  centrado("2 de septiembre de 2026"),
  salto(),
);

// Resumen (un solo párrafo sin sangría, máximo 250 palabras) y palabras clave
add(
  h1("Resumen"),
  p(`Se modeló la dinámica del brazo EEZYbotARM MK1 ${cita("thingiverse")}, un manipulador impreso en 3D de cuatro grados de libertad (base, brazo, antebrazo y pinza) accionado por servos TowerPro SG90. Las masas, los centros de masa y los tensores de inercia de las piezas móviles se calcularon a partir de sus archivos STL con el método de integrales de superficie de Eberly (2009); la masa móvil estimada es ${n(masaTotal * 1000, 1)} g. El modelo M(q)q̈ + C(q, q̇)q̇ + G(q) = τ se construyó con Jacobianos exactos que respetan los tres paralelogramos del mecanismo y se verificó numéricamente: M(q) es simétrica y definida positiva, τ = G(q) en reposo, Ṁ − 2C es antisimétrica y la energía total se conserva en caída libre. El torque gravitacional máximo fue de ${mNm(g2("0", "2").max_abs_Nm)} mN·m en el brazo sin carga y de ${mNm(g2("20", "2").max_abs_Nm)} mN·m con 20 g en la pinza, como máximo el ${n(g2("20", "2").uso_porcentaje, 0)} % del torque de parada del SG90. En las trayectorias quínticas simuladas (T = 3 s y 1,5 s), el torque del brazo y del antebrazo está dominado por la gravedad; la componente inercial solo predomina en la base, cuyo eje vertical no soporta gravedad. Se dejó listo un firmware multieje para Arduino UNO con una base de tiempo común de 20 ms y programas en Python para calibrar dos potenciómetros y calcular el error de seguimiento; la calibración y el error de seguimiento de la Sesión 3 se estimaron por simulación (RMSE de 1,6° a 4,2°) y quedan pendientes de validación con el brazo real.`, { sinSangria: true }),
  new Paragraph({ spacing: { line: DOBLE }, indent: { firstLine: SANGRIA }, children: [new TextRun({ text: "Palabras clave: ", italics: true }), new TextRun("dinámica de manipuladores, Euler-Lagrange, trayectoria quíntica, servomotor SG90, EEZYbotARM")] }),
  salto(),
  centrado(TITULO, { bold: true }),
);

// 2. Robot y supuestos
add(
  h1("El manipulador y las decisiones de modelado"),
  h2("Coordenadas generalizadas"),
  p("El EEZYbotARM no es una cadena abierta: tres paralelogramos (bielas 003a, 003b, 003c y el triángulo 006) mantienen la pinza siempre horizontal. Por eso se eligieron como coordenadas generalizadas los ángulos que fijan directamente los cuatro servos:"),
  vineta("**q1**: giro de la base alrededor del eje vertical."),
  vineta("**q2 = α**: ángulo del brazo principal 004 respecto a la horizontal (servo del brazo)."),
  vineta("**q3 = β**: ángulo absoluto del brazo horizontal 005. El servo del antebrazo gira la palanca 002 y el paralelogramo 002-003a-005 copia ese giro en el brazo 005, de modo que dβ es igual al giro del servo y el torque en q3 es exactamente el que entrega ese servo."),
  vineta("**q4**: giro de cada dedo de la pinza (eje vertical; los engranajes 015/016 hacen girar los dedos en sentidos opuestos)."),
  p(`La tabla D-H de la práctica anterior usa q3 = β − α (ángulo relativo). Ambas descripciones son equivalentes: el programa convierte entre ellas y se comprobó que la posición de la pinza calculada con el modelo de cuerpos coincide con la fórmula D-H con un error menor a 10⁻⁷ m en 200 configuraciones al azar.`),
  p(`**Justificación.** Con coordenadas independientes, cada pieza del mecanismo cerrado (incluidas las bielas) tiene una posición y orientación que dependen solo de q, y el ángulo de cada pieza es una combinación lineal de α y β. Así las ecuaciones (1) a (4) de la guía se aplican sin multiplicadores de Lagrange, que es el tratamiento de los brazos con paralelogramo en Spong et al. (2020). Además, los torques resultantes son directamente comparables con los de los servos.`),
  h2("Supuestos"),
  vineta(`**Masas por CAD.** Masa = volumen del STL × densidad del PLA (${n(params.pla.densidad_g_cm3, 2)} g/cm³; ${citaIn("pla")}) × fracción de relleno. Se usaron los rellenos que recomienda ${citaN("romero")} para este brazo: 90 % en la torre que sostiene los dos servos, 95 % en las piezas pequeñas (bielas, palanca, triángulo, placas y pinza) y 65 % (punto medio del rango de 60 % a 70 %) en las piezas grandes (brazos 004 y 005 y plato 011). Una pieza impresa tiene además paredes macizas ${cita("relleno")}, por lo que estas masas son una cota inferior. **Al pesar las piezas con balanza** (archivo parametros.json), el programa escala la masa y la inercia de cada una.`),
  vineta("**Densidad uniforme.** Centro de masa e inercia se calculan como si el material estuviera repartido uniformemente; con relleno parcial el error es pequeño frente al de la masa."),
  vineta(`**Servos.** SG90 de ${n(params.servo.masa_g, 1)} g ${cita("sg90")}, modelados como cajas macizas. Los del brazo y antebrazo van en la torre (solo aportan inercia al giro de la base); el del gripper viaja con la pinza. Tornillos, cables y bocinas no se incluyeron.`),
  vineta("**Transmisión 1:1** en todas las articulaciones (los servos mueven las piezas directamente o por paralelogramos y engranajes iguales)."),
  vineta("**Cuerpos rígidos, sin fricción ni holguras.** El modelo da el torque ideal que pide el mecanismo; fricción, holguras y flexión de las piezas impresas se discuten en el cuestionario."),
  vineta("**Carga útil** puntual en el punto de agarre de la pinza: 0 g y 20 g."),
);

// 3. Sesión 1
const r1 = t1.map((r) => [r.articulacion + " " + r.nombre, n(Number(r.masa_movil_kg) * 1000, 1) + " g",
  `(${n(r.cx_m * 1000, 1)}; ${n(r.cy_m * 1000, 1)}; ${n(r.cz_m * 1000, 1)})`, Number(r.inercia_eje_Mii_kgm2).toExponential(2).replace(".", ","), r.motor_transmision]);
add(
  h1("Sesión 1: caracterización y torques gravitacionales"),
  h2("Actividad 1: inventario físico (Tabla 1)"),
  p(`Las mallas STL de las piezas se ubicaron en el ensamblaje de Onshape (postura de reposo q = (0°, 72°, −5°, 0°)). El volumen de cada malla coincide con el del CAD (por ejemplo, 13,06 cm³ para el brazo 004). El volumen, el centro de masa y el tensor de inercia de cada malla cerrada se obtuvieron con el método de integrales de superficie de Eberly (2009), que aplica el teorema de la divergencia a cada triángulo. La Tabla 1 resume, por articulación, la masa que pone en movimiento su servo, el centro de masa de ese conjunto en el sistema de la base (metros convertidos a mm, eje z vertical) y la inercia que ve su eje (elemento M_ii de la matriz de inercia en reposo, que incluye todo lo que arrastra). El detalle pieza por pieza, con los seis componentes del tensor, está en la Tabla A1 del Apéndice A.`),
  p(`**Hardware del Kit 1.** El brazo del equipo está impreso en PLA y usa cuatro micro servos TowerPro SG90 de 9 g con engranajes de plástico, que se identifican en las propias piezas (Figura 1). Siguiendo la guía de armado de ${citaN("romero")}, el ensamblaje lleva tornillos M3 (siete de 12 mm, ocho de 20 mm, uno de 25 mm y uno de 38 mm, además de algunos de 15 mm) y 17 tuercas M3, cuya masa no se incluyó en el modelo. Los servos se alimentan con una fuente externa de 5 V y 2 A y sus señales van a los pines digitales 2 (gripper), 3 (brazo), 4 (antebrazo) y 5 (base) del Arduino, la misma asignación del firmware del laboratorio. Al montar las bocinas, el servo del brazo se fija en 90°, el del antebrazo en 180°, el de la base en 90° y el del gripper en 0° con la pinza cerrada; estas posiciones son el origen de los ángulos de servo que usa el firmware.`),
  ...figura(1, "Piezas impresas del brazo del Kit 1 antes del ensamblaje", "fotos/piezas_kit1.png", 16, "Fotografías del equipo. En (a) se lee la etiqueta «Micro Servo 9g SG90» del servo del gripper."),
  ...rotulo("Tabla", 1, "Caracterización por articulación"),
  tabla(["Art.", "Masa móvil", "Centro de masa (mm)", "Inercia del eje M_ii (kg·m²)", "Motor / transmisión"], r1, [14, 12, 22, 18, 34]),
  nota("Masas estimadas a partir del CAD; deben reemplazarse por las medidas con balanza. Centro de masa en el sistema de la base, postura de reposo. M_ii es el elemento diagonal de la matriz de inercia en reposo."),
  p(`La masa de la base incluye todo el brazo (${n(masaTotal * 1000, 1)} g): su servo gira la torre con los dos servos de los brazos. Las mediciones a realizar son la masa de cada pieza (balanza, resolución 0,1 g recomendada) y las longitudes de los eslabones (calibrador, ±0,05 mm); los límites articulares son los de la práctica anterior: q1 ∈ [−110°, 110°], α ∈ [35°, 125°], β ∈ [−75°, 35°], β − α ∈ [−160°, −10°], q4 ∈ [−3°, 25°].`),
  h2("Actividad 2: gravedad en el robot completo (Tabla 2)"),
  p("Se eligieron tres configuraciones seguras, dentro de los límites:"),
  vineta(`**A** (reposo): q = (0°, 72°, −5°, 0°). **B** (extendido): q = (45°, 40°, 0°, 0°), máximo alcance horizontal. **C** (recogido y elevado): q = (−45°, 110°, 20°, 10°).`),
  ...figura(2, "Vista lateral del brazo en las configuraciones A, B y C", "sesion1/configuraciones_ABC.png", 16, "Naranja: brazo 004; verde: palanca 002 y brazo 005; gris: bielas y pinza; puntos: centros de masa de cada pieza; estrella: punto de agarre."),
  p("Para cada configuración se calcularon las posiciones de los centros de masa con las transformaciones homogéneas de cada pieza, sus Jacobianos lineales J_vi y el vector G(q) = −Σ J_viᵀ m_i g (ecuación 3). El signo positivo indica que el servo debe empujar en el sentido de subir el brazo."),
);
const t2fila = (c, art) => { const r = t2.find((x) => x.carga_g === c && x.articulacion === art); return r; };
const filas2 = [];
for (const art of ["1", "2", "3", "4"]) {
  const a = t2fila("0", art), b = t2fila("20", art);
  const f = (v) => (Math.abs(Number(v)) < 1e-9 ? "0,0" : mNm(v));
  filas2.push([art + " " + a.nombre, f(a.A_Nm), f(a.B_Nm), f(a.C_Nm), f(b.A_Nm), f(b.B_Nm), f(b.C_Nm)]);
}
const tp = Number(t2[0].torque_parada_SG90_Nm);
add(
  ...rotulo("Tabla", 2, "Torque gravitacional calculado en las configuraciones A, B y C"),
  tabla(["Articulación", "A, 0 g", "B, 0 g", "C, 0 g", "A, 20 g", "B, 20 g", "C, 20 g"], filas2, [22, 13, 13, 13, 13, 13, 13]),
  nota("Valores en mN·m (1 mN·m = 0,001 N·m), sin carga útil (0 g) y con 20 g en la pinza. El signo positivo indica que el servo empuja en el sentido de subir el brazo."),
  p(`**Contraste con el actuador.** El torque de parada del SG90 es ${n(params.servo.torque_parada_kgfcm, 1)} kgf·cm (tensión de operación ${n(params.servo.tension_v, 1)} V) ${cita("sg90")}, es decir ${n(tp, 3)} N·m (${n(tp * 1000, 0)} mN·m). El mayor torque gravitacional en todo el espacio permitido es el del brazo con la pinza adelante (configuración B): ${mNm(t2fila("0", "2").max_abs_Nm)} mN·m sin carga (${n(t2fila("0", "2").uso_porcentaje, 0)} % del torque de parada, factor de seguridad ${n(t2fila("0", "2").factor_seguridad, 1)}) y ${mNm(t2fila("20", "2").max_abs_Nm)} mN·m con 20 g (${n(t2fila("20", "2").uso_porcentaje, 0)} %, factor ${n(t2fila("20", "2").factor_seguridad, 1)}). Como la transmisión es 1:1, el torque del servo es el de la articulación. El torque de parada es el máximo absoluto con el eje bloqueado; para trabajar de forma continua conviene no pasar de un tercio a la mitad de ese valor, así que con 20 g el brazo queda dentro de un margen razonable, pero cargas mayores a unos 50 g ya no lo estarían.`),
  ...figura(3, "Torque gravitacional de brazo y antebrazo en las configuraciones A, B y C", "sesion1/torque_gravitacional_configuraciones.png", 14, "Barras sin carga y con 20 g en la pinza. La línea discontinua marca el torque de parada del SG90."),
  ...figura(4, "Torque gravitacional en todo el espacio articular permitido", "sesion1/mapa_torque_gravitacional.png", 16, "Base y pinza no influyen. El torque del brazo depende solo de α y el del antebrazo solo de β, efecto del paralelogramo."),
  h2("Actividad 3: discusión"),
  p(`**¿Qué articulación soporta mayor torque?** El brazo (q2) en las posturas extendidas, porque sostiene el brazo 004 y además, a través del paralelogramo, una parte del peso de todo lo que cuelga del codo. En reposo (A) el antebrazo soporta más (${mNm(t2fila("0", "3").A_Nm)} frente a ${mNm(t2fila("0", "2").A_Nm)} mN·m): con α = 72° el brazo 004 está casi vertical y su brazo de palanca horizontal es corto, mientras que el brazo 005, la pinza y el servo del gripper quedan horizontales y lejos del eje.`),
  p("**¿Qué ocurre al extender el brazo?** El torque gravitacional es masa × g × distancia horizontal al eje. Al bajar α el brazo 004 se inclina hacia delante y su torque crece como cos α (Figura 4, izquierda); al llevar β a la horizontal el torque del antebrazo es máximo (cos β = 1). En B, con el brazo extendido, el torque del brazo es 2,5 veces el de A."),
  p(`**¿Cómo afecta la carga útil?** La carga se suma como masa puntual en la pinza: aumenta los dos torques en proporción a su distancia horizontal a cada eje. 20 g casi duplican el torque del antebrazo (+${n((t2fila("20", "3").A_Nm / t2fila("0", "3").A_Nm - 1) * 100, 0)} % en A), porque la pinza está a unos 160 mm del eje, y aumentan el del brazo en un ${n((t2fila("20", "2").B_Nm / t2fila("0", "2").B_Nm - 1) * 100, 0)} % en B.`),
  p("**Limitaciones de la estructura impresa en 3D.** Los torques son bajos, pero se transmiten por agujeros de PLA de 3 mm y por la unión de la bocina del servo con la pieza: el desgaste y la holgura en esos puntos y la flexión de las bielas delgadas (5 mm de espesor) agregan error de posición, sobre todo con carga. Además, el PLA se ablanda a unos 55-60 °C y los servos que trabajan cerca de su límite se calientan."),
  p("**Gravedad nula en base y pinza.** Ambos ejes son verticales: la gravedad no produce trabajo al girarlos (su columna en G(q) es cero). Solo la inercia y la fricción exigen torque en esas articulaciones."),
);

// 4. Sesión 2
const filas3 = t3.filter((r) => r.duracion_s === "3").map((r) => {
  const rap = t3.find((x) => x.articulacion === r.articulacion && x.duracion_s === "1.5");
  return [r.articulacion + " " + r.nombre, n(r.q0_grados, 0), n(r.qf_grados, 0), `${n(r.duracion_s, 1)} (lenta) / ${n(rap.duracion_s, 1)} (rápida)`];
});
add(
  h1("Sesión 2: modelo dinámico y simulación"),
  h2("Actividad 4: modelo computacional"),
  p("El modelo (archivo dinamica/modelo.py) representa cada pieza móvil y cada servo como un sólido con su masa, centro de masa y tensor de inercia. Para cada uno calcula:"),
  vineta("**J_vi y J_ωi** exactos: cada pieza cuelga de una cadena de bisagras (eje y punto actuales) cuyos ángulos son combinaciones lineales de q; la columna k de J_v es la suma de (eje × (c − punto)) por el coeficiente de q_k, y la de J_ω la suma de los ejes."),
  vineta("**M(q)** con la ecuación (2), **G(q)** con la ecuación (3)."),
  vineta("**Términos de Coriolis y centrífugos** con los símbolos de Christoffel (ecuación 4), derivando M numéricamente por diferencias centrales (h = 10⁻⁶ rad)."),
  p(`Se usó la dinámica inversa por Euler-Lagrange descrita por Spong et al. (2020); la guía permite herramientas computacionales. Las comprobaciones pedidas y otras adicionales, sobre 50 configuraciones al azar dentro de los límites, se resumen en la Tabla A2 del Apéndice A; todas se cumplieron.`),
  p(`La antisimetría de Ṁ − 2C es una propiedad que debe cumplir todo modelo de Euler-Lagrange correcto ${cita("spong")}; que se cumpla confirma que M y C son coherentes. La simulación de caída libre (τ = 0) desde la postura A, integrada con Runge-Kutta de 4.º orden, conserva la energía total a 10⁻¹⁰ J mientras libera ${n(Number(ver[5].valor) * 1000, 1)} mJ de energía potencial: el modelo completo (M, C y G juntos) es consistente.`),
  h2("Actividad 5: planificación de trayectorias (Tabla 3)"),
  p("Se definió un movimiento de una postura baja a la izquierda a una postura alta a la derecha, abriendo la pinza, con duración común T para que los cuatro ejes empiecen y terminen juntos. La trayectoria quíntica (ecuaciones 5 a 7) arranca y termina con velocidad y aceleración nulas, lo que evita golpes en los servos."),
  ...rotulo("Tabla", 3, "Parámetros de trayectoria"),
  tabla(["Art.", "q0 (grados)", "qf (grados)", "Duración (s)"], filas3, [25, 20, 20, 35]),
  nota("Ángulos en las coordenadas del modelo (q3 = β, ángulo absoluto del brazo 005). La misma duración T se aplica a las cuatro articulaciones."),
  p(`**Verificación de límites.** Posición: se comprobó en cada instante que q1, α, β, β − α y q4 queden dentro de sus límites. Velocidad: el pico de la quíntica es 1,875·Δq/T; el mayor (base, T = 1,5 s) es 112,5 °/s, muy por debajo de los 600 °/s sin carga del SG90 (0,1 s/60°; ${citaIn("sg90")}). Aceleración: el pico es 5,77·Δq/T², 231 °/s² en la base, que exige solo ${mNm(t4.find((r) => r.duracion_s === "1.5" && r.carga_g === "0" && r.articulacion === "1").tau_max_Nm)} mN·m.`),
  h2("Actividad 6: dinámica inversa (Tabla 4)"),
  p("Se evaluó τ(t) = M(q)q̈ + C(q,q̇)q̇ + G(q) cada 20 ms para las dos duraciones y las dos cargas. Las Figuras 5 y 6 muestran las cuatro gráficas pedidas por articulación para los casos extremos; las otras dos combinaciones están en dinamica/resultados/sesion2/."),
);
const filas4 = t4.map((r) => [`${n(r.duracion_s, 1)} s, ${r.carga_g} g`, r.articulacion + " " + r.nombre, n(r.qd_max_grados_s, 1), n(r.qdd_max_grados_s2, 1), mNm(r.tau_max_Nm), mNm(r.parte_dinamica_max_Nm)]);
add(
  ...rotulo("Tabla", 4, "Resultados de simulación"),
  tabla(["Condición", "Art.", "|q̇|máx (°/s)", "|q̈|máx (°/s²)", "|τ|máx", "Inercial"], filas4, [18, 20, 15, 16, 15, 16]),
  nota("|τ|máx e «Inercial» en mN·m. «Inercial» es el máximo de |τ − G(q)|, es decir, la parte del torque debida a M(q)q̈ + C(q, q̇)q̇."),
  ...figura(5, "Posición, velocidad, aceleración y torque de las cuatro articulaciones con T = 3 s y sin carga", "sesion2/graficas_T3s_carga0g.png", 16, "La línea punteada del torque corresponde solo a la gravedad, G(q)."),
  ...figura(6, "Posición, velocidad, aceleración y torque con T = 1,5 s y 20 g en la pinza", "sesion2/graficas_T1.5s_carga20g.png", 16, "Mismas convenciones que en la Figura 5."),
  p("**Lectura de los resultados.** En brazo y antebrazo la curva de torque sigue casi exactamente a G(q): la parte inercial es como máximo 2,2 mN·m frente a 26-34 mN·m de gravedad, porque las masas son de decenas de gramos y las aceleraciones moderadas. Al reducir T a la mitad, velocidades y aceleraciones se multiplican por 2 y por 4, y la parte inercial crece 4 veces (ver cuestionario). La base no tiene torque gravitacional, así que su torque es puramente inercial y tiene la forma de la aceleración. El torque de la pinza es despreciable (centésimas de mN·m): en la práctica lo dominará la fricción de los engranajes."),
  ...figura(7, "Torque máximo por articulación en las cuatro condiciones simuladas", "sesion2/torque_maximo_por_condicion.png", 13),
);

// 5. Sesión 3
add(
  h1("Sesión 3: ejecución y medición experimental"),
  p("**Aviso: los resultados de esta sección son simulados.** Al cierre del informe el brazo del Kit 1 no estaba ensamblado, por lo que la calibración (Tabla 5) y el error de seguimiento (Tabla 6) se estimaron con un modelo del servo y del potenciómetro descrito más abajo. El procedimiento, el firmware y los programas de medición están listos; los valores deben reemplazarse por las mediciones del brazo real, que se procesan con los mismos programas."),
  h2("Actividad 7: instrumentación y calibración"),
  p("**Articulaciones instrumentadas:** brazo (q2, sensor A en A0) y antebrazo (q3, sensor B en A1). Se eligieron porque sus dos ejes están en el hombro, accesibles a ambos lados de la torre, y porque son las que soportan la gravedad: son las que más interesan para el error de seguimiento y para el PID posterior."),
  vineta(`**Conexión:** cada potenciómetro como divisor de tensión: extremos a 5 V y GND del Arduino, cursor a A0 o A1. La tensión queda entre 0 y 5 V, el rango del convertidor de 10 bits del UNO (0 a 1023) ${cita("analogread")}.`),
  vineta("**Acople mecánico:** el eje del potenciómetro, alineado con el eje de la articulación, unido con un acople flexible o una pieza impresa con algo de juego radial, de modo que no frene el movimiento ni haga de tope. Verificar antes que todo el recorrido articular quepa en el recorrido útil del potenciómetro (típicamente 270°)."),
  vineta(`**Alimentación:** servos con fuente externa de 5 V y 2 A o más, tierra común con el Arduino y un capacitor de 470-1000 µF; nunca desde el pin 5 V del Arduino ${cita("arduino_servo_power")}.`),
  p("**Procedimiento** (programa `python -m dinamica calibrar`): el programa mueve el servo a la posición pedida, el operador mide el ángulo real con transportador y el programa promedia 20 lecturas del ADC. Con los dos extremos aplica la ecuación de la guía q = q_mín + (ADC − ADC_mín)/(ADC_máx − ADC_mín)·(q_máx − q_mín); con al menos tres puntos intermedios calcula el error de la recta. Con los mismos datos ajusta, por mínimos cuadrados, la relación entre grados de servo y ángulo real, necesaria para expresar las referencias en el mismo sistema que las mediciones."),
  ...rotulo("Tabla", 5, "Calibración de sensores (resultados simulados)"),
  tabla(["Sensor", "Ángulo conocido (°)", "ADC", "Ángulo estimado (°)", "Error (°)"],
    t5.map((r) => [r.sensor, n(r.angulo_conocido_grados, 0), n(r.adc, 1), n(r.angulo_estimado_grados, 2), n(Math.abs(r.error_grados) < 0.005 ? 0 : r.error_grados, 2)]), [12, 22, 18, 24, 24]),
  nota("Valores simulados, no medidos. Sensor A: potenciómetro del brazo (A0); sensor B: potenciómetro del antebrazo (A1). Los ángulos extremos de cada sensor definen la recta de calibración (error nulo por construcción); los tres intermedios muestran el error por no linealidad y por la lectura del transportador. ADC promedio de 20 lecturas."),
  p("**Incertidumbre:** un paso del ADC equivale a 270°/1023 ≈ 0,26° para un potenciómetro de 270°; se suman la lectura del transportador (±0,5° a ±1°), la no linealidad del potenciómetro (del orden de ±1 % a ±2 % del recorrido en potenciómetros de carbón) y el ruido de la alimentación de 5 V, que en el divisor afecta por igual a la referencia y a la señal."),
  h2("Actividad 8: trayectoria coordinada del brazo completo"),
  p("El firmware firmware/lab_dinamica/lab_dinamica.ino (compilado para Arduino UNO: 26 % de la memoria de programa, 21 % de la RAM) cumple los requisitos de la guía:"),
  vineta(`Controla los **cuatro servos** a la vez con una trayectoria quíntica calculada en el propio Arduino a partir de q0, qf y T (comando TRAY), con la librería Servo y pulsos de 500 a 2400 µs ${cita("servo_lib")}.`),
  vineta("En **cada tic de 20 ms** escribe los cuatro servos y lee A0 y A1, con el mismo instante millis() como base de tiempo común, y envía una línea D,tiempo_ms,ref1,ref2,ref3,ref4,adc0,adc1. A 115 200 baudios cada línea tarda unos 4 ms, dentro del tic."),
  vineta(`**Referenciación:** antes de cada ensayo lleva el brazo despacio (30 °/s) a q0 y espera 1 s. Con servos no hace falta buscar un origen: tienen control de posición interno ${cita("servo_interno")}; en motores paso a paso sin encoder sí habría que hacerlo.`),
  vineta("**Seguridad:** límites por servo (iguales a los del banco de pruebas), rechazo de trayectorias con velocidad pico mayor a 400 °/s y parada inmediata (suelta los servos) al recibir cualquier carácter; el programa de la PC pide confirmación antes de mover el brazo real."),
  p("Orden de ensayos: (1) lenta sin carga, T = 3 s; (2) rápida sin carga, T = 1,5 s; (3) y (4) iguales con 20 g, solo si (1) y (2) fueron normales (sin zumbidos, saltos ni calentamiento). Cada condición se repite tres veces para reportar la dispersión. Comando: `python -m dinamica capturar --duracion 3 --carga 0 --ensayo 1`. El programa guarda el CSV con el formato de la guía (tiempo_ms,ref1,ref2,ref3,ref4,medida2,medida3, en grados de articulación) y otro con los datos crudos."),
  h2("Actividad 9: error y análisis experimental"),
  p("El programa `python -m dinamica analizar` grafica referencia y medición superpuestas y el error e[k] = q_ref[k] − q_med[k] de ambas articulaciones, y calcula RMSE y error máximo (ecuación 8); con varios ensayos por condición reporta media ± desviación estándar."),
  h3("Resultados simulados"),
  p(`Para estimar los resultados se simuló cada ensayo con la misma trayectoria y el mismo periodo de muestreo de 20 ms. El servo SG90 se representó con: un retraso de primer orden de 60 ms y una velocidad máxima de 600 °/s, coherentes con su velocidad nominal de 0,1 s/60°; una zona muerta de 10 µs de pulso, que equivale a unos 0,95° ${cita("sg90")}; y una caída estática por gravedad igual a G(q)/k, con G(q) del modelo de la Sesión 2 y k igual al torque de parada dividido entre 10° de error, porque el control interno del servo es esencialmente proporcional ${cita("servo_interno")}. El potenciómetro se representó con 270° de recorrido, no linealidad de ±1,5 %, convertidor de 10 bits ${cita("analogread")} y ruido de ±0,6 unidades. Los 10° de error a torque pleno, la constante de tiempo y la no linealidad son supuestos del equipo, no datos de fábrica.`),
  ...rotulo("Tabla", 6, "Resultados de error de seguimiento (resultados simulados)"),
  tabla(["Condición", "RMSE A", "RMSE B", "Máx. A", "Máx. B"],
    [["3", "0", "Lenta, sin carga"], ["1.5", "0", "Rápida, sin carga"], ["3", "20", "Lenta, con carga*"], ["1.5", "20", "Rápida, con carga*"]].map(([T, g, nombre]) => {
      const r = t6.find((x) => x.duracion_s === T && x.carga_g === g);
      const f = (m, d) => `${n(m, 2)} ± ${n(d, 2)}`;
      return [nombre, f(r.RMSE_A, r.desv_RMSE_A), f(r.RMSE_B, r.desv_RMSE_B), f(r.max_A, r.desv_max_A), f(r.max_B, r.desv_max_B)];
    }), [32, 17, 17, 17, 17]),
  nota("Valores simulados, no medidos; errores en grados, media ± desviación estándar de tres ensayos por condición. Lenta: T = 3 s; rápida: T = 1,5 s; carga: 20 g en la pinza. A: brazo (q2); B: antebrazo (q3). Las repeticiones simuladas solo difieren en el ruido del sensor, por eso la dispersión es casi nula; en el brazo real será mayor. *Con el brazo real, solo si la evaluación previa de seguridad lo permite."),
  ...figura(8, "Referencia, medición y error simulados para T = 1,5 s y 20 g en la pinza", "sesion3_simulada/error_T1.5s_carga20g_ensayo1.png", 16, "Resultado simulado, no medido. Arriba: referencia (negro) y ángulo medido por el potenciómetro; abajo: error e = q_ref − q_med."),
  p(`**Análisis de los resultados simulados.** El error de seguimiento crece al acortar la duración: el RMSE del antebrazo pasa de ${n(t6.find((x) => x.duracion_s === "3" && x.carga_g === "0").RMSE_B, 1)}° con T = 3 s a ${n(t6.find((x) => x.duracion_s === "1.5" && x.carga_g === "0").RMSE_B, 1)}° con T = 1,5 s, porque el retraso del servo produce un error proporcional a la velocidad, que se duplica. La carga aumenta sobre todo el error del antebrazo (máximo de ${n(t6.find((x) => x.duracion_s === "1.5" && x.carga_g === "20").max_B, 1)}° con T = 1,5 s y 20 g), porque es la articulación cuyo torque gravitacional más crece con la carga; al final del movimiento queda un error estático de unos 2,5°, que solo se corregiría con realimentación externa. El brazo casi no tiene error final porque en α = 100° el torque gravitacional es pequeño. Estas tendencias son las que deben comprobarse con el brazo real.`),
);

// 6. Cuestionario
const tb = (c, art) => t4.find((r) => r.duracion_s === c.T && r.carga_g === c.g && r.articulacion === art);
add(
  h1("Cuestionario de análisis"),
  num(`**¿Qué articulación requiere mayor torque gravitacional y por qué?** El brazo (q2), con ${mNm(t2fila("0", "2").max_abs_Nm)} mN·m sin carga en la postura extendida B, porque sostiene el brazo 004 inclinado hacia delante y, por el paralelogramo, parte del peso de lo que cuelga del codo. El antebrazo le sigue (hasta ${mNm(t2fila("0", "3").max_abs_Nm)} mN·m) y es el más sensible a la carga, porque la pinza queda a unos 16 cm de su eje. Base y pinza giran sobre ejes verticales y tienen torque gravitacional nulo.`),
  num(`**¿Cómo cambia el torque máximo cuando disminuye la duración?** Las velocidades escalan con 1/T y las aceleraciones con 1/T²; por eso la parte inercial (M q̈) crece 4 veces al pasar de 3 s a 1,5 s (base: de ${mNm(tb({ T: "3", g: "0" }, "1").tau_max_Nm)} a ${mNm(tb({ T: "1.5", g: "0" }, "1").tau_max_Nm)} mN·m). Los términos de Coriolis crecen igual (cuadráticos en q̇). En brazo y antebrazo el torque total casi no cambia (${mNm(tb({ T: "3", g: "0" }, "2").tau_max_Nm)} frente a ${mNm(tb({ T: "1.5", g: "0" }, "2").tau_max_Nm)} mN·m en el brazo) porque domina la gravedad, que no depende de T. Para que la inercia igualara a la gravedad, T tendría que bajar a unos 0,5 s.`),
  num("**¿Qué efecto tiene la carga útil?** En el modelo agrega una masa puntual en la pinza: aumenta G(q) y los términos de M(q) asociados a la pinza (más en la base y el antebrazo). Con 20 g el torque gravitacional del antebrazo casi se duplica. En el movimiento real, más torque estático implica más error de posición, porque el control interno del servo es esencialmente proporcional: necesita un error para producir torque. Se espera que el brazo «caiga» unos grados por debajo de la referencia y que el error crezca con la carga (comprobar en la Tabla 6)."),
  num(`**Diferencias entre servomotores y motores paso a paso.** El servo tiene lazo cerrado interno con un potenciómetro y recibe una referencia de posición por ancho de pulso ${cita("servo_interno")}: corrige solo, pero su posición real no se conoce desde fuera y tiene zona muerta, retardo y error estático con carga. El paso a paso, con driver STEP/DIR, avanza en lazo abierto pasos fijos; es repetible mientras no pierda pasos, pero si la carga supera su torque pierde pasos sin aviso, y tras encenderse no conoce su posición, por eso necesita una rutina de referencia. Este brazo usa solo servos.`),
  num("**Fricción, flexibilidad y holguras de las piezas impresas.** La fricción en los pasadores y engranajes agrega un torque que el modelo no tiene; produce zona muerta y que el brazo se detenga antes de la referencia. Las holguras (agujeros de PLA, unión bocina-pieza) dejan un juego de algunos grados que aparece como error cuando cambia el signo del torque. La flexión de las bielas y del brazo 005 hace que, con carga, la pinza baje aunque los servos estén en su posición. Ninguno de estos efectos lo ven las consignas; solo los potenciómetros acoplados en la salida los detectan, en las dos articulaciones medidas."),
  num("**¿Por qué las consignas no demuestran que una articulación alcanzó su posición?** La consigna es lo que se le pidió al servo, no lo que hizo: entre ambas están el retardo y la zona muerta del control interno, la saturación de torque, la fricción, las holguras y la flexión. Además el Arduino no recibe ninguna información del servo. Solo una medición independiente en la salida (aquí, los potenciómetros) permite conocer la posición real. Para las otras dos articulaciones solo hay referencias."),
  num(`**Incertidumbres de los potenciómetros y su calibración.** Resolución del ADC (≈ 0,26° por paso con 270° de recorrido; ${citaIn("analogread")}); no linealidad del potenciómetro; error al leer el ángulo de referencia con transportador (±0,5° a ±1°), que se propaga a toda la recta; desalineación o juego del acople, que hace que el potenciómetro no mida exactamente el eje; ruido eléctrico y variaciones de los 5 V; y el hecho de que la calibración con dos puntos supone linealidad, que los puntos intermedios permiten cuantificar.`),
  num("**¿Por qué hace falta realimentación de posición para un PID externo?** El PID calcula su acción con el error e(t) = q_d(t) − q_m(t); sin q_m no hay error que corregir y el controlador sería lazo abierto. Las referencias del Arduino no sirven como medición (pregunta 6). En servos convencionales el PID externo corregiría la referencia que se le envía al servo usando el potenciómetro externo, por encima del lazo interno."),
  num("**Información útil para el siguiente laboratorio.** La calibración de los potenciómetros (para medir q_m); la magnitud y forma del error de seguimiento (retardo, error estático por gravedad, efecto de la carga y de la velocidad), que orientan qué acción se necesita: integral para el error estático, derivativa para el sobrepaso; el periodo de muestreo de 20 ms y el ruido de la medición, que limitan la ganancia derivativa; el torque gravitacional G(q), que puede usarse como compensación prealimentada; y los márgenes de torque y velocidad de los servos."),
);

// 7. Conclusiones
add(
  h1("Conclusiones"),
  vineta(`Se obtuvo un modelo dinámico de los 4 GDL que respeta la cadena cerrada del EEZYbotARM y que pasó todas las comprobaciones numéricas: M(q) simétrica y definida positiva, τ = G en reposo, Ṁ − 2C antisimétrica y conservación de la energía.`),
  vineta(`Con las masas estimadas (${n(masaTotal * 1000, 0)} g de masa móvil) los SG90 trabajan con holgura: como máximo ${n(t2fila("20", "2").uso_porcentaje, 0)} % de su torque de parada con 20 g de carga. La articulación crítica es el brazo extendido; el antebrazo es el más sensible a la carga.`),
  vineta("El paralelogramo desacopla la gravedad: el torque del brazo depende solo de α y el del antebrazo solo de β."),
  vineta("En las trayectorias simuladas el torque de brazo y antebrazo es casi todo gravitacional; acortar T aumenta 4 veces la parte inercial, que solo domina en la base."),
  vineta(`La Sesión 3 se presenta con resultados simulados: el RMSE estimado va de ${n(t6.find((x) => x.duracion_s === "3" && x.carga_g === "0").RMSE_A, 1)}° (brazo, lenta, sin carga) a ${n(t6.find((x) => x.duracion_s === "1.5" && x.carga_g === "20").RMSE_B, 1)}° (antebrazo, rápida, con carga). El firmware multieje y los programas de calibración, captura y análisis están listos; falta ejecutar el laboratorio con el brazo armado para reemplazar estos valores por mediciones, pesar las piezas y grabar el video de ejecución.`),
);

// Referencias
add(
  salto(),
  h1("Referencias"),
  ...[...R].sort((a, b) => a.apa.localeCompare(b.apa, "es")).map((r) => new Paragraph({ spacing: { before: 0, after: 0, line: DOBLE }, indent: { left: SANGRIA, hanging: SANGRIA }, children: runs(r.apa) })),
);

// Apéndices
const filasA1 = t1p.map((r) => [r.articulacion, `${r.pieza} ${r.descripcion}`, n(r.masa_kg * 1000, 2), `${n(r.cx_m * 1000, 1)}; ${n(r.cy_m * 1000, 1)}; ${n(r.cz_m * 1000, 1)}`,
  [r.Ixx_kgm2, r.Iyy_kgm2, r.Izz_kgm2].map((v) => n(v * 1e6, 2)).join("; "), [r.Ixy_kgm2, r.Ixz_kgm2, r.Iyz_kgm2].map((v) => n(v * 1e6, 2)).join("; ")]);
add(
  salto(),
  h1("Apéndice A"),
  h1("Propiedades de masa pieza por pieza"),
  p("Postura de reposo, ejes del sistema de la base. Inercias en el centro de masa, en g·cm²·10 = 10⁻⁶ kg·m²."),
  ...rotulo("Tabla", "A1", "Masa, centro de masa y tensor de inercia de cada pieza"),
  tabla(["Art.", "Pieza", "Masa (g)", "CM (mm)", "Ixx; Iyy; Izz", "Ixy; Ixz; Iyz"], filasA1, [7, 28, 11, 20, 17, 17]),
  nota("Inercias en 10⁻⁶ kg·m², calculadas en el centro de masa de cada pieza con los ejes del sistema de la base. CM = centro de masa."),
  ...rotulo("Tabla", "A2", "Comprobaciones numéricas del modelo dinámico"),
  tabla(["Comprobación", "Resultado", "Esperado"], ver.map((r) => [r.prueba, Number(r.valor).toExponential(2).replace(".", ","), r.esperado]), [60, 20, 20]),
  nota("Evaluadas en configuraciones al azar dentro de los límites articulares; la caída libre parte de la postura A y se integra con Runge-Kutta de cuarto orden."),
  salto(),
  h1("Apéndice B"),
  h1("Archivos y comandos"),
  ...rotulo("Tabla", "B1", "Archivos y comandos del proyecto"),
  tabla(["Archivo o comando", "Para qué"], [
    ["dinamica/datos/parametros.json", "Densidad, relleno, masas medidas, servos, configuraciones, trayectoria, límites"],
    ["dinamica/modelo.py, piezas.py", "Modelo de cuerpos, Jacobianos, M, C, G, dinámica inversa"],
    ["python -m dinamica sesion1", "Tablas 1 y 2, Figuras 2 a 4"],
    ["python -m dinamica sesion2", "Verificación, Tablas 3 y 4, Figuras 5 a 7"],
    ["firmware/lab_dinamica/lab_dinamica.ino", "Firmware multieje para Arduino UNO"],
    ["python -m dinamica calibrar", "Actividad 7, Tabla 5"],
    ["python -m dinamica capturar --duracion 3 --carga 0", "Actividad 8, CSV de la guía"],
    ["python -m dinamica analizar", "Actividad 9, Tabla 6 y gráficas de error"],
    ["python -m dinamica simular3", "Sesión 3 simulada: Tablas 5 y 6, Figura 8"],
  ], [45, 55]),
  nota("Los comandos se ejecutan desde la carpeta del proyecto con el entorno de Python del banco (.venv)."),
);

const estiloTitulo = (id, nombre, nivel, extra) => ({
  id, name: nombre, basedOn: "Normal", next: "Normal", quickFormat: true,
  run: { font: FUENTE, size: 24, bold: true, color: NEGRO, ...extra.run },
  paragraph: { spacing: { before: 0, after: 0, line: DOBLE }, keepNext: true, keepLines: true, outlineLevel: nivel, ...extra.paragraph },
});
const doc = new Document({
  creator: "Equipo", title: "Dinámica del EEZYbotARM MK1",
  styles: {
    default: { document: { run: { font: FUENTE, size: 24, color: NEGRO }, paragraph: { spacing: { line: DOBLE } } } },
    paragraphStyles: [
      // Niveles APA 7: 1 centrado negrita; 2 a la izquierda negrita; 3 a la izquierda negrita cursiva
      estiloTitulo("Heading1", "Heading 1", 0, { paragraph: { alignment: AlignmentType.CENTER } }),
      estiloTitulo("Heading2", "Heading 2", 1, {}),
      estiloTitulo("Heading3", "Heading 3", 2, { run: { italics: true } }),
      estiloTitulo("Heading4", "Heading 4", 3, { paragraph: { indent: { firstLine: SANGRIA } } }),
      estiloTitulo("Heading5", "Heading 5", 4, { run: { italics: true }, paragraph: { indent: { firstLine: SANGRIA } } }),
      estiloTitulo("Heading6", "Heading 6", 5, {}),
      { id: "Caption", name: "caption", basedOn: "Normal", run: { font: FUENTE, size: 24, color: NEGRO, italics: false } },
    ],
    characterStyles: [{ id: "Hyperlink", name: "Hyperlink", run: { color: NEGRO, underline: {} } }],
  },
  numbering: { config: [
    { reference: "vinetas", levels: [{ level: 0, format: LevelFormat.BULLET, text: "•", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 1080, hanging: 360 } } } }] },
    { reference: "numeros", levels: [{ level: 0, format: LevelFormat.DECIMAL, text: "%1.", alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 1080, hanging: 360 } } } }] },
  ] },
  sections: [{
    properties: { page: { size: { width: 11906, height: 16838 }, margin: { top: 1440, bottom: 1440, left: 1440, right: 1440, header: 720 } } },
    // APA 7: número de página arriba a la derecha desde la portada
    headers: { default: new Header({ children: [new Paragraph({ alignment: AlignmentType.RIGHT, children: [new TextRun({ children: [PageNumber.CURRENT] })] })] }) },
    children: hijos,
  }],
});
Packer.toBuffer(doc).then((b) => {
  const salida = path.join(__dirname, "Informe_Lab_Dinamica_EEZYbot.docx");
  fs.writeFileSync(salida, b);
  console.log("Escrito", salida);
});
