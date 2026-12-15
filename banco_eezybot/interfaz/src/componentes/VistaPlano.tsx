import * as React from "react";

import { alcance, libre, seguir, useBanco, type Art, type Pose } from "@/banco";

// Esquema lateral sobre la plancha de corte (unidades del SVG, no milímetros).
const HOMBRO = { x: 230, y: 292 };
const L1 = 138;
const L2 = 150;
const ANTEBRAZO_HORIZONTAL = 175; // ángulo del servo con el antebrazo paralelo a la mesa
const SENTIDO_BRAZO = -1;           // copias de las de tres/brazo.ts: 1 o -1 según hacia dónde gire cada servo
const SENTIDO_ANTEBRAZO = 1;
const DIAL = { x: 540, y: 92, r: 54 };
const AMARILLO = "var(--mesa-guia)";
const rad = (g: number) => (g * Math.PI) / 180;

function cinematica(p: Pose) {
  const t1 = rad(SENTIDO_BRAZO * (p.BRAZO - 90) + 90);
  const codo = { x: HOMBRO.x + L1 * Math.cos(t1), y: HOMBRO.y - L1 * Math.sin(t1) };
  const t2 = rad(SENTIDO_ANTEBRAZO * (p.ANTEBRAZO - ANTEBRAZO_HORIZONTAL));
  const punta = { x: codo.x + L2 * Math.cos(t2), y: codo.y - L2 * Math.sin(t2) };
  return { codo, punta, t1, t2 };
}

function arco(cx: number, cy: number, r: number, desde: number, hasta: number) {
  const [a, b] = desde <= hasta ? [desde, hasta] : [hasta, desde];
  const p = (g: number) => `${(cx + r * Math.cos(rad(g))).toFixed(1)} ${(cy - r * Math.sin(rad(g))).toFixed(1)}`;
  return `M ${p(a)} A ${r} ${r} 0 ${b - a > 180 ? 1 : 0} 0 ${p(b)}`;
}

function Brazo({ p, abre, fantasma }: { p: Pose; abre: number; fantasma?: boolean }) {
  const { codo, punta, t2 } = cinematica(p);
  const apertura = abre * 26 + 9;
  const mordaza = (signo: number) => {
    const a = t2 + rad(signo * apertura);
    return `M ${punta.x} ${punta.y} L ${punta.x + 38 * Math.cos(a)} ${punta.y - 38 * Math.sin(a)}`;
  };
  const pieza = fantasma ? AMARILLO : "#f3f5f2";
  return (
    <g opacity={fantasma ? 0.6 : 1} pointerEvents={fantasma ? "none" : undefined}>
      {!fantasma && <>
        <rect x={HOMBRO.x - 62} y={HOMBRO.y + 40} width={124} height={30} rx={5} fill="var(--pieza-base)" stroke="var(--pieza-trazo)" strokeWidth={2} />
        <rect x={HOMBRO.x - 26} y={HOMBRO.y + 8} width={52} height={34} rx={4} fill="var(--pieza-base)" stroke="var(--pieza-trazo)" strokeWidth={2} />
        <line x1={HOMBRO.x} y1={HOMBRO.y} x2={codo.x} y2={codo.y} stroke="var(--pieza-trazo)" strokeWidth={26} strokeLinecap="round" />
        <line x1={codo.x} y1={codo.y} x2={punta.x} y2={punta.y} stroke="var(--pieza-trazo)" strokeWidth={20} strokeLinecap="round" />
        <path d={`${mordaza(1)} ${mordaza(-1)}`} stroke="var(--pieza-trazo)" strokeWidth={11} strokeLinecap="round" fill="none" />
      </>}
      <line x1={HOMBRO.x} y1={HOMBRO.y} x2={codo.x} y2={codo.y} stroke={pieza} strokeWidth={fantasma ? 4 : 22} strokeLinecap="round" strokeDasharray={fantasma ? "2 9" : undefined} />
      <line x1={codo.x} y1={codo.y} x2={punta.x} y2={punta.y} stroke={pieza} strokeWidth={fantasma ? 4 : 16} strokeLinecap="round" strokeDasharray={fantasma ? "2 9" : undefined} />
      <path d={`${mordaza(1)} ${mordaza(-1)}`} stroke={pieza} strokeWidth={7} strokeLinecap="round" fill="none" />
      {!fantasma && <circle cx={HOMBRO.x} cy={HOMBRO.y} r={15} fill="var(--pieza-eje)" stroke="#f3f5f2" strokeWidth={3} />}
    </g>
  );
}

/** Vista de perfil (la "Plano" original): arrastra los círculos blancos o el dial de la base. */
export function VistaPlano() {
  const svg = React.useRef<SVGSVGElement>(null);
  const pos = useBanco((e) => e.estado?.posiciones);
  const objetivo = useBanco((e) => e.objetivo);
  const resumen = useBanco((e) => e.resumen);
  const puede = useBanco((e) => libre(e));
  const [activo, setActivo] = React.useState<Art | null>(null);
  if (!pos || !resumen) return null;

  const lim = resumen.articulaciones;
  const meta = { ...pos, ...objetivo } as Pose;
  const hayFantasma = (Object.keys(meta) as Art[]).some((a) => meta[a] !== pos[a]);
  const abre = (g: number) => (g - lim.GRIPPER.min) / Math.max(1, lim.GRIPPER.max - lim.GRIPPER.min);
  const sujetar = (art: Art, v: number) => {
    const { min, max } = alcance(resumen, meta, art);
    return Math.max(min, Math.min(max, Math.round(v)));
  };
  const { codo, punta, t1, t2 } = cinematica(pos);
  const t1g = (t1 * 180) / Math.PI;
  const t2g = (t2 * 180) / Math.PI;

  const aSvg = (e: React.PointerEvent) => {
    const s = svg.current!;
    const pt = s.createSVGPoint();
    pt.x = e.clientX; pt.y = e.clientY;
    return pt.matrixTransform(s.getScreenCTM()!.inverse());
  };
  const angulo = (art: Art, q: DOMPoint) => {
    if (art === "BRAZO") return 90 + SENTIDO_BRAZO * ((Math.atan2(HOMBRO.y - q.y, q.x - HOMBRO.x) * 180) / Math.PI - 90);
    if (art === "ANTEBRAZO") return ANTEBRAZO_HORIZONTAL + SENTIDO_ANTEBRAZO * (Math.atan2(codo.y - q.y, q.x - codo.x) * 180) / Math.PI;
    let a = (Math.atan2(DIAL.y - q.y, q.x - DIAL.x) * 180) / Math.PI;
    if (a < -90) a += 360; // debajo del dial: seguir el lado más cercano
    return a;
  };
  const asa = (art: Art, x: number, y: number, r: number, nombre: string) => (
    <circle
      cx={x} cy={y} r={r} tabIndex={puede ? 0 : -1} role="slider" aria-label={`${nombre}: arrastra o usa las flechas`}
      aria-valuenow={pos[art]} fill="#fff" stroke={AMARILLO} strokeWidth={activo === art ? 4 : 0}
      className="cursor-grab transition-[stroke-width] hover:[stroke-width:4] focus-visible:[stroke-width:5] focus-visible:outline-none"
      onPointerDown={(e) => { if (!puede) return; setActivo(art); svg.current?.setPointerCapture(e.pointerId); e.preventDefault(); }}
      onKeyDown={(e) => {
        const d = { ArrowUp: 2, ArrowRight: 2, ArrowDown: -2, ArrowLeft: -2 }[e.key];
        if (!d || !puede) return;
        e.preventDefault();
        seguir({ [art]: sujetar(art, (objetivo[art] ?? pos[art]) + (e.shiftKey ? d * 5 : d)) });
      }}
    />
  );

  return (
    <svg
      ref={svg} viewBox="0 0 640 440" className="block size-full touch-none select-none" role="img" aria-label="Vista lateral del brazo"
      onPointerMove={(e) => {
        if (!activo) return;
        const v = sujetar(activo, angulo(activo, aSvg(e)));
        if (v !== (objetivo[activo] ?? pos[activo])) seguir({ [activo]: v });
      }}
      onPointerUp={() => setActivo(null)}
      onPointerCancel={() => setActivo(null)}
    >
      <defs>
        <pattern id="plano-fino" width="20" height="20" patternUnits="userSpaceOnUse">
          <path d="M20 0H0V20" fill="none" stroke="var(--mesa-linea)" strokeOpacity={0.45} />
        </pattern>
        <pattern id="plano-grueso" width="100" height="100" patternUnits="userSpaceOnUse" x="30" y="-8">
          <rect width="100" height="100" fill="url(#plano-fino)" />
          <path d="M100 0H0V100" fill="none" stroke="var(--mesa-linea)" strokeWidth={1.2} />
        </pattern>
      </defs>
      <rect width="640" height="440" fill="var(--mesa)" />
      <rect width="640" height="440" fill="url(#plano-grueso)" />

      {/* Transportador: guías de ángulo desde el hombro, como las de una plancha de corte */}
      <g stroke={AMARILLO} opacity={0.45} strokeDasharray="3 5">
        {[30, 60, 90, 120, 150].map((a) => (
          <line key={a} x1={HOMBRO.x} y1={HOMBRO.y} x2={HOMBRO.x + 200 * Math.cos(rad(a))} y2={HOMBRO.y - 200 * Math.sin(rad(a))} />
        ))}
        <line x1={20} y1={HOMBRO.y + 70} x2={620} y2={HOMBRO.y + 70} />
      </g>
      <g fill={AMARILLO} opacity={0.8} fontSize={11} fontWeight={600} textAnchor="middle">
        {[30, 60, 90, 120, 150].map((a) => (
          <text key={a} x={HOMBRO.x + 218 * Math.cos(rad(a))} y={HOMBRO.y - 218 * Math.sin(rad(a)) + 4}>{a}°</text>
        ))}
      </g>

      {hayFantasma && <Brazo p={meta} abre={abre(meta.GRIPPER)} fantasma />}
      <Brazo p={pos} abre={abre(pos.GRIPPER)} />
      {asa("BRAZO", codo.x, codo.y, 13, "Brazo")}
      {asa("ANTEBRAZO", punta.x, punta.y, 11, "Antebrazo")}

      {/* Ángulos */}
      <g fill="none" stroke={AMARILLO} strokeWidth={1.6} pointerEvents="none">
        <path d={arco(HOMBRO.x, HOMBRO.y, 48, 0, t1g)} />
        <line x1={codo.x} y1={codo.y} x2={codo.x + 48} y2={codo.y} strokeDasharray="3 4" strokeWidth={1.4} />
        <path d={arco(codo.x, codo.y, 36, 0, t2g)} />
      </g>
      <g fill={AMARILLO} fontSize={13} fontWeight={650} stroke="var(--mesa)" strokeWidth={4} paintOrder="stroke" pointerEvents="none">
        <text x={HOMBRO.x + 58} y={HOMBRO.y - 10}>Brazo {pos.BRAZO}°</text>
        <text x={codo.x + 14} y={codo.y + (t2g > 0 ? 26 : -20)}>Antebrazo {pos.ANTEBRAZO}°</text>
      </g>

      {/* Base vista desde arriba: también se arrastra */}
      <g transform={`translate(${DIAL.x} ${DIAL.y})`}>
        <path
          d={`M ${-DIAL.r - 10} 0 A ${DIAL.r + 10} ${DIAL.r + 10} 0 0 1 ${DIAL.r + 10} 0 Z`} fill="var(--mesa-sombra)" stroke="var(--mesa-linea)" strokeWidth={1.5}
          className={puede ? "cursor-grab" : undefined} role="slider" aria-label="Base vista desde arriba" aria-valuenow={pos.BASE}
          onPointerDown={(e) => { if (!puede) return; setActivo("BASE"); svg.current?.setPointerCapture(e.pointerId); e.preventDefault(); }}
        />
        {[0, 45, 90, 135, 180].map((a) => (
          <line key={a} x1={(DIAL.r - 2) * Math.cos(rad(a))} y1={-(DIAL.r - 2) * Math.sin(rad(a))}
            x2={(DIAL.r + 8) * Math.cos(rad(a))} y2={-(DIAL.r + 8) * Math.sin(rad(a))} stroke="var(--mesa-linea)" strokeWidth={1.5} pointerEvents="none" />
        ))}
        {meta.BASE !== pos.BASE && (
          <line x1={0} y1={0} x2={(DIAL.r - 6) * Math.cos(rad(meta.BASE))} y2={-(DIAL.r - 6) * Math.sin(rad(meta.BASE))} stroke={AMARILLO} strokeWidth={2} strokeDasharray="3 4" pointerEvents="none" />
        )}
        <line x1={0} y1={0} x2={(DIAL.r - 8) * Math.cos(rad(pos.BASE))} y2={-(DIAL.r - 8) * Math.sin(rad(pos.BASE))} stroke="var(--pieza-aguja)" strokeWidth={5} strokeLinecap="round" pointerEvents="none" />
        <circle r={6} fill={AMARILLO} pointerEvents="none" />
        <g fontSize={10.5} fontWeight={600} fill="var(--mesa-texto)" fillOpacity={0.75} pointerEvents="none">
          <text x={DIAL.r + 12} y={14}>0°</text>
          <text x={-DIAL.r - 30} y={14}>180°</text>
          <text x={-36} y={32} fill="var(--mesa-texto)" fontWeight={700}>Base {pos.BASE}°</text>
          <text x={-36} y={47}>vista superior</text>
        </g>
      </g>
    </svg>
  );
}
