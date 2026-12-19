import * as React from "react";
import { Toaster } from "sonner";

import { parar, useBanco } from "@/banco";
import { ProveedorAyudas, useTema } from "@/componentes/comunes";
import { Conectar } from "@/componentes/Conectar";
import { Marco } from "@/componentes/Marco";
import { Paleta, type Pagina } from "@/componentes/Paleta";
import { Vidrio } from "@/componentes/Vidrio";
import { Calibracion } from "@/paginas/Calibracion";
import { Consola } from "@/paginas/Consola";
import { Control } from "@/paginas/Control";
import { Pid } from "@/paginas/Pid";
import { Pruebas } from "@/paginas/Pruebas";

export default function App() {
  // ?pagina=pruebas abre directo esa sección (sirve para sacar capturas).
  const [pagina, setPagina] = React.useState<Pagina>(() => {
    const p = new URLSearchParams(location.search).get("pagina");
    return p === "pid" || p === "pruebas" || p === "calibracion" || p === "consola" ? p : "control";
  });
  const [paleta, setPaleta] = React.useState(false);
  const [oscuro, setOscuro] = useTema();
  const resumen = useBanco((e) => e.resumen);
  const servidor = useBanco((e) => e.servidor);
  const corrida = useBanco((e) => !!e.corrida);
  const pregunta = useBanco((e) => !!e.pregunta);

  // Esc = parada de emergencia, salvo que la paleta esté abierta (ahí Esc la cierra).
  React.useEffect(() => {
    const tecla = (e: KeyboardEvent) => {
      if (e.key === "Escape" && !e.repeat && !paleta) { e.preventDefault(); void parar(); }
    };
    window.addEventListener("keydown", tecla);
    return () => window.removeEventListener("keydown", tecla);
  }, [paleta]);

  // Si el banco hace una pregunta, ir a Pruebas para responderla.
  React.useEffect(() => { if (pregunta) setPagina("pruebas"); }, [pregunta]);

  const conectado = !!resumen?.conectado;
  const PaginaActual = { control: Control, pid: Pid, pruebas: Pruebas, calibracion: Calibracion, consola: Consola }[pagina];
  const conexion = servidor === "caido" ? { texto: "Servidor detenido", color: "bg-falla" }
    : !conectado ? { texto: "Sin robot", color: "bg-muted-foreground/50" }
    : resumen?.simulado ? { texto: "Simulador", color: "bg-[#e0b80f]" }
    : { texto: resumen?.conexion?.replace("puerto ", "") ?? "", color: "bg-ok" };

  return (
    <ProveedorAyudas>
      <Marco pagina={pagina} irA={setPagina} conectado={conectado} corrida={corrida} conexion={conexion}
        oscuro={oscuro} setOscuro={setOscuro} abrirPaleta={() => setPaleta(true)}>
        {/* Sin fundido al cambiar de sección: mientras dura, las placas de vidrio no ven lo que tienen detrás y aparecen de golpe. */}
        <div key={conectado ? pagina : "conectar"}>
          {conectado ? <PaginaActual /> : <Conectar />}
        </div>
      </Marco>
      <Vidrio />
      <Paleta abierta={paleta} setAbierta={setPaleta} irA={setPagina} />
      {/* Los avisos salen arriba a la derecha: el PARO está abajo y no deben taparlo. */}
      {/* En la Consola la línea de órdenes está arriba a la derecha: ahí los avisos bajan a la esquina de la pantalla (vidrio.css, 4c). */}
      <Toaster position="top-right" theme={oscuro ? "dark" : "light"} closeButton
        className={conectado && pagina === "consola" ? "avisos-consola" : undefined} toastOptions={{ className: "aviso" }} />
    </ProveedorAyudas>
  );
}
