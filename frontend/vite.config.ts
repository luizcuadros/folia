import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// La compilación queda en backend/spa y Django la sirve en /static/.
// En desarrollo (npm run dev), Vite reenvía /api al servidor de Django.
export default defineConfig({
  plugins: [react()],
  base: "/static/",
  build: { outDir: "../backend/spa", emptyOutDir: true },
  server: { port: 5173, proxy: { "/api": "http://localhost:8000" } },
});
