import * as React from "react";

import { useBanco } from "@/banco";
import { Ayuda } from "@/componentes/comunes";
import { useReportes } from "@/componentes/Reportes";
import { cn } from "@/lib/utils";

function duracion(segundos: number) {
  const h = Math.floor(segundos / 3600), m = Math.floor((segundos % 3600) / 60), s = Math.floor(segundos % 60);
  return h ? `${h}:${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}` : `${m}:${String(s).padStart(2, "0")}`;
}

interface Indicador { nombre: string; valor: string; unidad?: string; ayuda: string; tono?: "ok" | "falla" | "alerta" }

/** Los tres datos del banco: cuánto tarda en responder, pruebas aprobadas y tiempo conectado. */
function useIndicadores(): Indicador[] {
  const metricas = useBanco((e) => e.metricas);
  const reportes = useReportes();
  const [ahora, setAhora] = React.useState(() => Date.now());
  React.useEffect(() => {
    const id = window.setInterval(() => setAhora(Date.now()), 1000);
    return () => window.clearInterval(id);
  }, []);

  const ultimos = reportes.slice(0, 10);
  const t = ultimos.reduce((a, r) => {
    const s = r.resumen ?? {};
    return { pass: a.pass + (s.PASS ?? 0), total: a.total + (s.PASS ?? 0) + (s.FAIL ?? 0) + (s.ERROR ?? 0) };
  }, { pass: 0, total: 0 });
  const tasa = t.total ? Math.round((t.pass / t.total) * 100) : null;
  const lat = metricas.latencia_ms;
  return [
    { nombre: "Respuesta", valor: lat === null ? "—" : lat < 10 ? lat.toFixed(1) : `${Math.round(lat)}`, unidad: "ms",
      tono: lat !== null && lat > 200 ? "alerta" : undefined, ayuda: "Latencia: lo que tarda el robot en responder" },
    { nombre: "Aprobadas", valor: tasa === null ? "—" : `${tasa}%`,
      tono: tasa === null ? undefined : tasa >= 90 ? "ok" : tasa >= 60 ? "alerta" : "falla",
      ayuda: `Pruebas aprobadas en las últimas ${ultimos.length} corridas` },
    { nombre: "Conectado", valor: metricas.conectado_desde ? duracion(ahora / 1000 - metricas.conectado_desde) : "—", ayuda: "Tiempo conectado" },
  ];
}

const TONO = { ok: "text-ok", falla: "text-falla", alerta: "text-alerta" };

/** Los datos del banco con su nombre escrito, como la ficha de un plano. */
export function Indicadores() {
  return (
    <dl data-zona="indicadores" className="hoja grid grid-cols-3">
      {useIndicadores().map((i) => (
        <Ayuda key={i.nombre} texto={i.ayuda} lado="bottom">
          <div tabIndex={0} className="px-4 py-3 not-first:border-l">
            <dt className="text-[12px] text-muted-foreground">{i.nombre}</dt>
            <dd className={cn("text-[14px] font-semibold whitespace-nowrap", i.tono && TONO[i.tono])}>{i.valor}{i.unidad && i.valor !== "—" && ` ${i.unidad}`}</dd>
          </div>
        </Ayuda>
      ))}
    </dl>
  );
}
