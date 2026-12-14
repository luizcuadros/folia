import React, { useCallback, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { api, fijarEmpresa, leerSesion, salir, type Yo } from "./api";
import { Contexto } from "./contexto";
import Marco from "./componentes/Marco";
import Ingreso from "./paginas/Ingreso";
import Panel from "./paginas/Panel";
import Encuestas from "./paginas/Encuestas";
import EncuestaDetalle from "./paginas/EncuestaDetalle";
import Ccd from "./paginas/Ccd";
import Trd from "./paginas/Trd";
import "./estilos.css";

const CLAVE = "folia.empresa";
function leerGuardada() {
  try { return localStorage.getItem(CLAVE); } catch { return null; }
}
function guardar(id: string | null) {
  try { id ? localStorage.setItem(CLAVE, id) : localStorage.removeItem(CLAVE); } catch { /* sin almacenamiento */ }
}

function App() {
  const [yo, setYo] = useState<Yo | null>(null);
  const [estado, setEstado] = useState<"cargando" | "fuera" | "dentro">("cargando");
  const [empresaId, setEmpresaId] = useState<string | null>(leerGuardada());

  const cargar = useCallback(async () => {
    const s = await leerSesion();
    if (!s.autenticado) { setEstado("fuera"); return; }
    const datos = await api.get<Yo>("/api/yo/", true);
    setYo(datos);
    setEstado("dentro");
  }, []);

  useEffect(() => { cargar().catch(() => setEstado("fuera")); }, [cargar]);

  const empresa = yo?.empresas.find((e) => e.id === empresaId) ?? null;
  fijarEmpresa(empresa?.id ?? "");

  if (estado === "cargando") return <div className="cargando">Cargando Folia…</div>;
  if (estado === "fuera" || !yo) return <Ingreso alIngresar={cargar} />;

  const elegirEmpresa = (id: string | null) => { setEmpresaId(id); guardar(id); };
  const cerrarSesion = async () => { await salir(); setYo(null); setEstado("fuera"); };

  return (
    <Contexto.Provider value={{ yo, empresa, elegirEmpresa, cerrarSesion }}>
      <BrowserRouter>
        <Routes>
          <Route element={<Marco />}>
            <Route path="/" element={<Panel />} />
            <Route path="/encuestas" element={<Encuestas />} />
            <Route path="/encuestas/:id" element={<EncuestaDetalle />} />
            <Route path="/ccd" element={<Ccd />} />
            <Route path="/trd" element={<Trd />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Route>
        </Routes>
      </BrowserRouter>
    </Contexto.Provider>
  );
}

createRoot(document.getElementById("raiz")!).render(<React.StrictMode><App /></React.StrictMode>);
