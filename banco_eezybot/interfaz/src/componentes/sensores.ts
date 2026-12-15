// Lo que necesita cualquier vista de los sensores (potenciómetros leídos por el ADS1115). Aquí no hay diseño.
import { ARTS_SENSOR, COLOR_VAR, NOMBRES, useBanco, type ArtSensor } from "@/banco";

export interface Lectura { art: ArtSensor; nombre: string; color: string; mv: number | null; texto: string }

/** Las lecturas de BASE, BRAZO y ANTEBRAZO, o null si la placa no tiene sensores (o no hay robot). */
export function useSensores(): Lectura[] | null {
  const hay = useBanco((e) => !!e.resumen?.conectado && !!e.resumen?.con_sensores);
  const sensores = useBanco((e) => e.sensores);
  if (!hay) return null;
  return ARTS_SENSOR.map((art) => {
    const mv = sensores?.[art] ?? null;
    return { art, nombre: NOMBRES[art], color: COLOR_VAR[art], mv, texto: mv === null ? "—" : `${(mv / 1000).toFixed(3)} V` };
  });
}

export const AYUDA_SENSOR = "Voltaje del potenciómetro interno del servo, leído por el ADS1115. Falta calibrarlo para pasarlo a grados.";
