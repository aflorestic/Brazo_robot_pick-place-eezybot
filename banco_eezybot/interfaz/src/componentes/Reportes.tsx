import * as React from "react";

import { api, useBanco } from "@/banco";
import { Insignia } from "@/componentes/comunes";

export interface ResumenReporte {
  nombre: string; fecha: string | null; aprobado: boolean | null; conexion: string | null;
  resumen: Partial<Record<"PASS" | "FAIL" | "ERROR" | "OMITIDA", number>> | null;
}

/** Reportes guardados; se vuelven a pedir cada vez que termina una corrida. */
export function useReportes() {
  const version = useBanco((e) => e.versionReportes);
  const [reportes, setReportes] = React.useState<ResumenReporte[]>([]);
  React.useEffect(() => {
    api<ResumenReporte[]>("/api/reportes").then(setReportes).catch(() => {});
  }, [version]);
  return reportes;
}

export const fechaCorta = new Intl.DateTimeFormat("es", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });

const COLORES = { PASS: "var(--ok)", OMITIDA: "var(--border)", ERROR: "var(--alerta)", FAIL: "var(--falla)" } as const;

/** Barras apiladas con el resultado de cada corrida (la más reciente a la derecha). */
export function Historial({ reportes }: { reportes: ResumenReporte[] }) {
  const corridas = reportes.slice(0, 16).reverse();
  if (!corridas.length) return <p className="px-6 pb-5 text-[14px] text-muted-foreground">Aún no hay corridas.</p>;
  const W = 320, abajo = 100, gap = 6;
  const maximo = Math.max(1, ...corridas.map((c) => Object.values(c.resumen ?? {}).reduce((a, b) => a + (b ?? 0), 0)));
  const ancho = Math.min(26, (W - gap * (corridas.length - 1)) / corridas.length);
  return (
    <div className="grid gap-3 px-6 pb-5">
      <svg viewBox={`0 0 ${W} 112`} className="h-28 w-full overflow-visible" role="img" aria-label="Resultados de las últimas corridas">
        <line x1={0} x2={W} y1={abajo + 0.5} y2={abajo + 0.5} stroke="var(--border)" />
        {corridas.map((c, i) => {
          let y = abajo;
          const r = c.resumen ?? {};
          const titulo = `${c.fecha ? fechaCorta.format(new Date(c.fecha)) : c.nombre}: ${r.PASS ?? 0} PASS, ${r.FAIL ?? 0} FAIL, ${r.ERROR ?? 0} ERROR, ${r.OMITIDA ?? 0} omitidas`;
          return (
            <g key={c.nombre}>
              {(["PASS", "OMITIDA", "ERROR", "FAIL"] as const).map((v) => {
                const n = r[v] ?? 0;
                if (!n) return null;
                const h = (n / maximo) * (abajo - 6);
                y -= h;
                return <rect key={v} x={i * (ancho + gap)} y={y + 1} width={ancho} height={Math.max(1, h - 2)} rx={3} fill={COLORES[v]}><title>{titulo}</title></rect>;
              })}
            </g>
          );
        })}
      </svg>
      <div className="flex flex-wrap gap-3 text-[11.5px] text-muted-foreground">
        {(["PASS", "FAIL", "ERROR", "OMITIDA"] as const).map((v) => (
          <span key={v} className="inline-flex items-center gap-1.5"><i className="size-2.5 rounded-sm" style={{ background: COLORES[v] }} />{v === "OMITIDA" ? "Omitida" : v}</span>
        ))}
      </div>
    </div>
  );
}

export function ListaReportes({ reportes }: { reportes: ResumenReporte[] }) {
  if (!reportes.length) return null;
  return (
    <ul className="grid max-h-[340px] gap-1 overflow-auto px-3 pb-3">
      {reportes.slice(0, 30).map((r) => {
        const s = r.resumen ?? {};
        const enlace = (archivo: string, texto: string) => (
          <a className="text-primary underline-offset-2 hover:underline" href={`/reportes/${encodeURIComponent(r.nombre)}/${archivo}`} target="_blank" rel="noopener">{texto}</a>
        );
        return (
          <li key={r.nombre} className="grid grid-cols-[1fr_auto] gap-x-3 gap-y-1 rounded-campo px-3 py-2.5 text-[13px] transition-colors hover:bg-muted">
            <span className="font-medium">{r.fecha ? fechaCorta.format(new Date(r.fecha)) : r.nombre}</span>
            <Insignia tono={r.aprobado ? "ok" : "falla"}>{r.aprobado ? "APROBADO" : "CON FALLAS"}</Insignia>
            <span className="font-mono text-[12px] text-muted-foreground">{s.PASS ?? 0}/{(s.PASS ?? 0) + (s.FAIL ?? 0) + (s.ERROR ?? 0)} aprobadas</span>
            <span className="col-span-2 flex gap-3 text-xs">{enlace("reporte.md", "Reporte")}{enlace("resultados.csv", "CSV")}{enlace("protocolo.log", "Tráfico")}</span>
          </li>
        );
      })}
    </ul>
  );
}
