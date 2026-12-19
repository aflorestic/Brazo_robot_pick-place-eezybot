// Lo que necesita la pantalla de conexión (Conectar.tsx), sin el diseño: buscar los puertos, elegir uno y conectar (o usar
// el simulador).
import * as React from "react";

import { api } from "@/banco";

export interface Puerto { dispositivo: string; descripcion: string }

export interface Conexion {
  /** Los puertos serie que ve la computadora. */
  puertos: Puerto[];
  /** El que parece un Arduino (por el fabricante del chip USB), o null si ninguno lo parece. */
  sugerido: string | null;
  /** El puerto elegido; "" si todavía no hay ninguno. */
  puerto: string;
  elegir: (dispositivo: string) => void;
  /** Mientras se buscan los puertos. */
  buscando: boolean;
  buscar: () => Promise<void>;
  /** Una frase con lo que se encontró, o "" mientras se busca la primera vez. */
  nota: string;
  /** Si falló la conexión, por qué (texto del servidor, ya en español). */
  error: string;
  conectar: (modo: "serie" | "sim") => Promise<void>;
}

const SIN_ARDUINO = "No veo ningún Arduino. Revisa que el cable sea de datos.";

/** La conexión de verdad, contra el servidor. */
export function useConexion(): Conexion {
  const [puertos, setPuertos] = React.useState<Puerto[]>([]);
  const [sugerido, setSugerido] = React.useState<string | null>(null);
  const [puerto, setPuerto] = React.useState("");
  const [buscando, setBuscando] = React.useState(true);
  const [nota, setNota] = React.useState("");
  const [error, setError] = React.useState("");

  const buscar = React.useCallback(async () => {
    setBuscando(true);
    try {
      const r = await api<{ puertos: Puerto[]; sugerido: string | null }>("/api/puertos");
      setPuertos(r.puertos);
      setSugerido(r.sugerido);
      setPuerto(r.sugerido ?? ""); // sin Arduino detectado, que la persona elija: no adivinar
      setNota(r.sugerido ? `Encontrado en ${r.sugerido}` : SIN_ARDUINO);
    } catch (e) { setNota((e as Error).message); }
    finally { setBuscando(false); }
  }, []);
  React.useEffect(() => { void buscar(); }, [buscar]);

  const conectar = React.useCallback(async (modo: "serie" | "sim") => {
    setError("");
    try { await api("/api/conectar", { modo, puerto: modo === "serie" ? puerto : null }); }
    catch (e) { setError((e as Error).message); }
  }, [puerto]);

  return { puertos, sugerido, puerto, elegir: setPuerto, buscando, buscar, nota, error, conectar };
}
