import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { fileURLToPath } from "node:url";
import { defineConfig } from "vite";

// `npm run build` deja la interfaz compilada en eezybot/web/app, que es lo que sirve
// `python -m eezybot web`. En desarrollo (`npm run dev`) las llamadas a /api van al servidor Python.
export default defineConfig({
  base: "./",
  plugins: [react(), tailwindcss()],
  resolve: { alias: { "@": fileURLToPath(new URL("./src", import.meta.url)) } },
  build: { outDir: "../eezybot/web/app", emptyOutDir: true, chunkSizeWarningLimit: 1200 },
  server: {
    port: 5173,
    proxy: { "/api": "http://127.0.0.1:8765", "/reportes": "http://127.0.0.1:8765" },
  },
});
