import { StrictMode } from "react";
import { createRoot } from "react-dom/client";

import App from "@/App";
import { iniciarEventos } from "@/banco";
import "@/index.css";
import "@/vidrio.css";   // después de index.css: el vidrio cambia lo que index.css deja por defecto

iniciarEventos();
createRoot(document.getElementById("raiz")!).render(
  <StrictMode>
    <App />
  </StrictMode>,
);

// Taller de diseño (http://127.0.0.1:8765/?taller): prueba opciones de aspecto sobre la página real.
if (new URLSearchParams(location.search).has("taller")) void import("@/taller/Taller").then((m) => m.abrirTaller());
