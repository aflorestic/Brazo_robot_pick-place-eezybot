FeatureScript 3112;
import(path : "onshape/std/common.fs", version : "3112.0");

// Base EEZYbot reconstruida (mismo anillo Ø70/Ø62, brida y agujeros que EBA_01.00.010)
// con soporte para servo MG996R. Origen = centro del anillo, Z = 0 en la cama.

const B_ANCHO = { (millimeter) : [5, 19.7, 100] } as LengthBoundSpec;
const B_LARGO = { (millimeter) : [5, 40.7, 100] } as LengthBoundSpec;
const B_EJE = { (millimeter) : [0, 10.0, 100] } as LengthBoundSpec;
const B_OREJAS = { (millimeter) : [5, 54.0, 100] } as LengthBoundSpec;
const B_HOREJA = { (millimeter) : [1, 26.6, 100] } as LengthBoundSpec;
const B_SOBRE = { (millimeter) : [1, 16.3, 100] } as LengthBoundSpec;
const B_HOLG = { (millimeter) : [0, 0.3, 5] } as LengthBoundSpec;
const B_AGL = { (millimeter) : [0, 49.5, 100] } as LengthBoundSpec;
const B_AGA = { (millimeter) : [0, 10.0, 50] } as LengthBoundSpec;
const B_LIBRE = { (millimeter) : [0, 2.5, 50] } as LengthBoundSpec;
const B_RIEL = { (millimeter) : [1, 4.0, 20] } as LengthBoundSpec;
const B_PILOTO = { (millimeter) : [0.5, 2.6, 10] } as LengthBoundSpec;

annotation { "Feature Type Name" : "Base MG996R" }
export const baseMG996R = defineFeature(function(context is Context, id is Id, definition is map)
    precondition
    {
        annotation { "Name" : "Servo: ancho del cuerpo" }
        isLength(definition.servoAncho, B_ANCHO);
        annotation { "Name" : "Servo: largo del cuerpo" }
        isLength(definition.servoLargo, B_LARGO);
        annotation { "Name" : "Servo: eje al extremo cercano" }
        isLength(definition.ejeExtremo, B_EJE);
        annotation { "Name" : "Servo: largo total con orejas" }
        isLength(definition.largoOrejas, B_OREJAS);
        annotation { "Name" : "Servo: base a cara inferior de oreja" }
        isLength(definition.alturaOreja, B_HOREJA);
        annotation { "Name" : "Servo: cara inferior de oreja a punta del eje" }
        isLength(definition.sobreOreja, B_SOBRE);
        annotation { "Name" : "Agujeros oreja: distancia a lo largo" }
        isLength(definition.agujLargo, B_AGL);
        annotation { "Name" : "Agujeros oreja: distancia a lo ancho" }
        isLength(definition.agujAncho, B_AGA);
        annotation { "Name" : "Holgura por lado" }
        isLength(definition.holgura, B_HOLG);
        annotation { "Name" : "Espacio bajo el servo" }
        isLength(definition.libre, B_LIBRE);
        annotation { "Name" : "Grosor de rieles" }
        isLength(definition.riel, B_RIEL);
        annotation { "Name" : "Diametro agujero piloto tornillo" }
        isLength(definition.piloto, B_PILOTO);
        annotation { "Name" : "Canal para cable" , "Default" : true }
        definition.canal is boolean;
        annotation { "Name" : "Mostrar servo de referencia (no imprimir)", "Default" : false }
        definition.mostrarServo is boolean;
    }
    {
        const mm = millimeter;
        // ---------- medidas fijas del modelo original ----------
        const R_EXT = 35 * mm;
        const R_INT = 31 * mm;
        const T_BRIDA = 4 * mm;
        const R_FILETE = 4 * mm;
        const R_AGUJ = 42 * mm;
        const D_AGUJ = 4.5 * mm;
        const LOBULOS = [-90, 30, 150];
        // radio del contorno de la brida vs desviacion angular al eje del lobulo (0..60 deg, paso 2)
        const PERFIL = [50, 50, 50, 49.99, 49.93, 49.77, 49.53, 49.19, 48.76, 48.24, 47.63, 46.92, 46.11, 45.21, 44.19,
                        43.05, 41.86, 40.78, 39.81, 38.92, 38.17, 37.56, 37.01, 36.52, 36.09, 35.75, 35.51, 35.32, 35.17, 35.06, 35.0];

        // ---------- medidas derivadas ----------
        const c = definition.holgura;
        const HS = definition.libre + definition.alturaOreja;          // altura del soporte (apoyo de orejas)
        const H = HS + definition.sobreOreja;                          // altura del anillo (punta del eje a ras)
        const gx = definition.servoAncho / 2 + c;                      // media luz entre rieles
        const rx = gx + definition.riel;                               // cara exterior del riel
        const yCuerpoN = -definition.ejeExtremo - c;                   // extremo cercano del cuerpo
        const yCuerpoF = definition.servoLargo - definition.ejeExtremo + c;
        const ext = (definition.largoOrejas - definition.servoLargo) / 2;
        const yOrejaN = yCuerpoN - ext;
        const yOrejaF = yCuerpoF + ext;
        const yRefuerzo = yOrejaF + 3 * mm;                            // fin del refuerzo exterior
        const yCentro = definition.servoLargo / 2 - definition.ejeExtremo;

        // ---------- 1. brida ----------
        var pts = [];
        for (var a = 0; a < 360; a += 2)
        {
            var best = 180;
            for (var L in LOBULOS)
            {
                var d = abs(((a - L) % 360 + 540) % 360 - 180);
                if (d < best)
                    best = d;
            }
            var r = best >= 60 ? 35 : PERFIL[floor(best / 2)];
            pts = append(pts, vector(r * cos(a * degree), r * sin(a * degree)) * mm);
        }
        for (var s = 0; s < 2; s += 1)
        {
            const sid = s == 0 ? "skBrida" : "skPrisma";
            const sk = newSketchOnPlane(context, id + sid, { "sketchPlane" : plane(vector(0, 0, s == 0 ? 0 : 4) * mm, vector(0, 0, 1)) });
            for (var i = 0; i < size(pts); i += 1)
            {
                skLineSegment(sk, "l" ~ i, { "start" : pts[i], "end" : pts[(i + 1) % size(pts)] });
            }
            skSolve(sk);
        }
        opExtrude(context, id + "brida", { "entities" : qSketchRegion(id + "skBrida"), "direction" : vector(0, 0, 1),
                    "endBound" : BoundingType.BLIND, "endDepth" : T_BRIDA });
        // prisma de la brida para recortar el filete (z 4..8)
        opExtrude(context, id + "prismaFilete", { "entities" : qSketchRegion(id + "skPrisma"), "direction" : vector(0, 0, 1),
                    "endBound" : BoundingType.BLIND, "endDepth" : R_FILETE });

        // ---------- 2. anillo ----------
        fCylinder(context, id + "anilloExt", { "bottomCenter" : vector(0, 0, 0) * mm, "topCenter" : vector(0, 0, 0) * mm + vector(0, 0, 1) * H, "radius" : R_EXT });

        // ---------- 3. filete brida-anillo (revolucion) ----------
        const plXZ = plane(vector(0, 0, 0) * mm, vector(0, -1, 0), vector(1, 0, 0));
        const skF = newSketchOnPlane(context, id + "skFilete", { "sketchPlane" : plXZ });
        const z0 = T_BRIDA;
        skLineSegment(skF, "a", { "start" : vector(R_EXT - 1 * mm, z0), "end" : vector(R_EXT + R_FILETE, z0) });
        skArc(skF, "b", { "start" : vector(R_EXT + R_FILETE, z0),
                    "mid" : vector(R_EXT + R_FILETE - R_FILETE * cos(45 * degree), z0 + R_FILETE - R_FILETE * sin(45 * degree)),
                    "end" : vector(R_EXT, z0 + R_FILETE) });
        skLineSegment(skF, "c", { "start" : vector(R_EXT, z0 + R_FILETE), "end" : vector(R_EXT - 1 * mm, z0 + R_FILETE) });
        skLineSegment(skF, "d", { "start" : vector(R_EXT - 1 * mm, z0 + R_FILETE), "end" : vector(R_EXT - 1 * mm, z0) });
        skSolve(skF);
        opRevolve(context, id + "filete", {
                    "entities" : qSketchRegion(id + "skFilete"),
                    "axis" : line(vector(0, 0, 0) * mm, vector(0, 0, 1)),
                    "angleForward" : 2 * PI * radian });
        opBoolean(context, id + "recorteFilete", {
                    "tools" : qUnion([qCreatedBy(id + "filete", EntityType.BODY), qCreatedBy(id + "prismaFilete", EntityType.BODY)]),
                    "keepTools" : false,
                    "operationType" : BooleanOperationType.INTERSECTION });

        // ---------- 4. soporte del servo (rieles + refuerzo) ----------
        fCuboid(context, id + "sopInt", { "corner1" : vector(-rx, -R_INT - 2 * mm, 0 * mm), "corner2" : vector(rx, 0 * mm, HS) });
        fCylinder(context, id + "limSop", { "bottomCenter" : vector(0, 0, -1) * mm, "topCenter" : vector(0, 0, 0) * mm + vector(0, 0, 1) * (HS + 1 * mm), "radius" : R_INT + 2 * mm });
        opBoolean(context, id + "recSop", {
                    "tools" : qUnion([qCreatedBy(id + "sopInt", EntityType.BODY), qCreatedBy(id + "limSop", EntityType.BODY)]),
                    "operationType" : BooleanOperationType.INTERSECTION });
        fCuboid(context, id + "sopRef", { "corner1" : vector(-rx, -1 * mm, 0 * mm), "corner2" : vector(rx, yRefuerzo, HS) });

        // ---------- unir todo ----------
        opBoolean(context, id + "union", {
                    "tools" : qBodyType(qCreatedBy(id, EntityType.BODY), BodyType.SOLID),
                    "operationType" : BooleanOperationType.UNION });
        const cuerpo = qUnion(evaluateQuery(context, qBodyType(qCreatedBy(id, EntityType.BODY), BodyType.SOLID)));

        // ---------- cortes ----------
        var herramientas = [];
        // hueco interior del anillo (deja rieles y refuerzo)
        fCylinder(context, id + "huecoA", { "bottomCenter" : vector(0, 0, -1) * mm, "topCenter" : vector(0, 0, 0) * mm + vector(0, 0, 1) * (H + 1 * mm), "radius" : R_INT });
        fCuboid(context, id + "rielIzq", { "corner1" : vector(-rx, -60 * mm, -2 * mm), "corner2" : vector(rx, 60 * mm, HS) });
        opBoolean(context, id + "huecoMenosSop", {
                    "tools" : qCreatedBy(id + "rielIzq", EntityType.BODY),
                    "targets" : qCreatedBy(id + "huecoA", EntityType.BODY),
                    "operationType" : BooleanOperationType.SUBTRACTION });
        herramientas = append(herramientas, qCreatedBy(id + "huecoA", EntityType.BODY));

        // bolsillo del cuerpo del servo (atraviesa todo)
        fCuboid(context, id + "bolsillo", { "corner1" : vector(-gx, yCuerpoN, -1 * mm), "corner2" : vector(gx, yCuerpoF, H + 1 * mm) });
        herramientas = append(herramientas, qCreatedBy(id + "bolsillo", EntityType.BODY));
        // ventana entre rieles del lado cercano (ahorro de material, igual que el original)
        const yRepisaN = yOrejaN - 4 * mm;
        fCuboid(context, id + "ventanaN", { "corner1" : vector(-gx, -R_INT - 3 * mm, -1 * mm), "corner2" : vector(gx, yRepisaN, HS + 1 * mm) });
        fCylinder(context, id + "limVentana", { "bottomCenter" : vector(0, 0, -2) * mm, "topCenter" : vector(0, 0, 0) * mm + vector(0, 0, 1) * (HS + 2 * mm), "radius" : R_INT });
        opBoolean(context, id + "recVentana", {
                    "tools" : qUnion([qCreatedBy(id + "ventanaN", EntityType.BODY), qCreatedBy(id + "limVentana", EntityType.BODY)]),
                    "operationType" : BooleanOperationType.INTERSECTION });
        herramientas = append(herramientas, qCreatedBy(id + "ventanaN", EntityType.BODY));
        // paso del cable bajo la repisa cercana
        fCuboid(context, id + "pasoCable", { "corner1" : vector(-3, yRepisaN / mm - 1, -1) * mm, "corner2" : vector(3 * mm, yCuerpoN + 1 * mm, HS - 8 * mm) });
        herramientas = append(herramientas, qCreatedBy(id + "pasoCable", EntityType.BODY));
        // envolvente de orejas por encima del apoyo: abre la ranura en la pared
        fCuboid(context, id + "ranura", { "corner1" : vector(-gx, yOrejaN, HS), "corner2" : vector(gx, R_EXT + 15 * mm, H + 1 * mm) });
        herramientas = append(herramientas, qCreatedBy(id + "ranura", EntityType.BODY));
        // agujeros de la brida
        for (var k = 0; k < 3; k += 1)
        {
            const ang = LOBULOS[k] * degree;
            const p = vector(cos(ang), sin(ang), 0) * R_AGUJ;
            fCylinder(context, id + ("agujBrida" ~ k), { "bottomCenter" : p - vector(0, 0, 1) * mm, "topCenter" : p + vector(0, 0, 1) * (T_BRIDA + R_FILETE + 1 * mm), "radius" : D_AGUJ / 2 });
            herramientas = append(herramientas, qCreatedBy(id + ("agujBrida" ~ k), EntityType.BODY));
        }
        // agujeros piloto de las orejas
        const ys = [yCentro - definition.agujLargo / 2, yCentro + definition.agujLargo / 2];
        const xs = [-definition.agujAncho / 2, definition.agujAncho / 2];
        for (var i = 0; i < 2; i += 1)
        {
            for (var j = 0; j < 2; j += 1)
            {
                const p = vector(xs[j], ys[i], HS);
                fCylinder(context, id + ("piloto" ~ i ~ j), { "bottomCenter" : p - vector(0, 0, 7) * mm, "topCenter" : p + vector(0, 0, 1) * mm, "radius" : definition.piloto / 2 });
                herramientas = append(herramientas, qCreatedBy(id + ("piloto" ~ i ~ j), EntityType.BODY));
            }
        }
        // chaflan interior superior 1 mm
        const skC = newSketchOnPlane(context, id + "skChaflan", { "sketchPlane" : plXZ });
        skPolyline(skC, "p", { "points" : [vector(R_INT - 1 * mm, H - 1 * mm), vector(R_INT, H - 1 * mm), vector(R_INT + 1.5 * mm, H + 0.5 * mm),
                        vector(R_INT - 1 * mm, H + 0.5 * mm), vector(R_INT - 1 * mm, H - 1 * mm)] });
        skSolve(skC);
        opRevolve(context, id + "chaflan", {
                    "entities" : qSketchRegion(id + "skChaflan"),
                    "axis" : line(vector(0, 0, 0) * mm, vector(0, 0, 1)),
                    "angleForward" : 2 * PI * radian });
        herramientas = append(herramientas, qCreatedBy(id + "chaflan", EntityType.BODY));
        // canal de cable bajo la pared (direccion -30 grados, entre lobulos)
        if (definition.canal)
        {
            const cs = newSketchOnPlane(context, id + "skCanal", { "sketchPlane" : plane(vector(0, 0, -1) * mm, vector(0, 0, 1), vector(cos(-30 * degree), sin(-30 * degree), 0)) });
            skRectangle(cs, "r", { "firstCorner" : vector(26, -4) * mm, "secondCorner" : vector(45, 4) * mm });
            skSolve(cs);
            opExtrude(context, id + "canal", { "entities" : qSketchRegion(id + "skCanal"), "direction" : vector(0, 0, 1), "endBound" : BoundingType.BLIND, "endDepth" : 5 * mm });
            herramientas = append(herramientas, qCreatedBy(id + "canal", EntityType.BODY));
        }

        opBoolean(context, id + "cortes", {
                    "tools" : qSubtraction(qBodyType(qCreatedBy(id, EntityType.BODY), BodyType.SOLID), cuerpo),
                    "targets" : cuerpo,
                    "operationType" : BooleanOperationType.SUBTRACTION });

        opDeleteBodies(context, id + "limpiar", { "entities" : qSubtraction(qCreatedBy(id, EntityType.BODY), qBodyType(qCreatedBy(id, EntityType.BODY), BodyType.SOLID)) });
        var info = "";
        if (definition.mostrarServo)
        {
            // servo MG996R simplificado: cuerpo, orejas y eje (posicion de montaje real, sin holgura)
            const zBase = definition.libre;
            const zPunta = H;
            const zTapa = zPunta - 4.5 * mm;
            const hx = definition.servoAncho / 2;
            const yN = -definition.ejeExtremo;
            const yF = definition.servoLargo - definition.ejeExtremo;
            const yC = (yN + yF) / 2;
            fCuboid(context, id + "svCuerpo", { "corner1" : vector(-hx, yN, zBase), "corner2" : vector(hx, yF, zTapa) });
            fCuboid(context, id + "svOrejas", { "corner1" : vector(-hx, yC - definition.largoOrejas / 2, HS), "corner2" : vector(hx, yC + definition.largoOrejas / 2, HS + 2.5 * mm) });
            fCylinder(context, id + "svBoss", { "bottomCenter" : vector(0 * mm, 0 * mm, zTapa - 0.1 * mm), "topCenter" : vector(0 * mm, 0 * mm, zTapa + 1.5 * mm), "radius" : 6.5 * mm });
            fCylinder(context, id + "svEje", { "bottomCenter" : vector(0 * mm, 0 * mm, zTapa), "topCenter" : vector(0 * mm, 0 * mm, zPunta), "radius" : 2.9 * mm });
            const piezas = qUnion([qCreatedBy(id + "svCuerpo", EntityType.BODY), qCreatedBy(id + "svOrejas", EntityType.BODY),
                        qCreatedBy(id + "svBoss", EntityType.BODY), qCreatedBy(id + "svEje", EntityType.BODY)]);
            opBoolean(context, id + "svUnion", { "tools" : piezas, "operationType" : BooleanOperationType.UNION });
            const servo = qUnion(evaluateQuery(context, qSubtraction(qBodyType(qCreatedBy(id, EntityType.BODY), BodyType.SOLID), cuerpo)));
            setProperty(context, { "entities" : servo, "propertyType" : PropertyType.NAME, "value" : "SERVO MG996R (referencia - NO imprimir)" });
            setProperty(context, { "entities" : servo, "propertyType" : PropertyType.APPEARANCE, "value" : color(0.15, 0.35, 0.95, 0.85) });
            setProperty(context, { "entities" : cuerpo, "propertyType" : PropertyType.NAME, "value" : "Base MG996R (imprimir)" });
            var choques = 0;
            for (var cl in evCollision(context, { "tools" : servo, "targets" : cuerpo }))
            {
                const t = toString(cl["type"]);
                if (t != "NONE" && indexOf(t, "ABUT") < 0)
                    choques += 1;
            }
            info = ", choques servo-base = " ~ choques;
        }
        reportFeatureInfo(context, id, "Altura anillo = " ~ toString(roundToPrecision(H / mm, 2)) ~ " mm, apoyo orejas = " ~ toString(roundToPrecision(HS / mm, 2)) ~ " mm" ~ info);
    });
