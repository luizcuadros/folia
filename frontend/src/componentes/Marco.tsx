import { useEffect } from "react";
import { NavLink, Outlet, useLocation } from "react-router-dom";
import { useApp } from "../contexto";

const ICONO = (
  <svg aria-hidden="true" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#FBF8F2" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
    <path d="M6 3h9l3 3v15H6z" /><path d="M9 10h6M9 14h6M9 18h3" />
  </svg>
);

function iniciales(nombre: string) {
  const palabras = nombre.replace(/[·(),]/g, " ").split(/\s+/).filter((p) => p.length > 3);
  return (palabras[0]?.[0] ?? "F").toUpperCase() + (palabras[2]?.[0] ?? palabras[1]?.[0] ?? "").toUpperCase();
}

export default function Marco() {
  const { yo, empresa, elegirEmpresa, cerrarSesion } = useApp();
  const { pathname } = useLocation();
  const enPanel = pathname === "/";
  const varias = yo.empresas.length > 1;

  // Fuera del panel siempre se trabaja sobre una empresa concreta
  useEffect(() => {
    if (!enPanel && !empresa && yo.empresas.length) elegirEmpresa(yo.empresas[0].id);
  }, [enPanel, empresa, yo.empresas, elegirEmpresa]);

  const clase = ({ isActive }: { isActive: boolean }) => "item" + (isActive ? " activo" : "");
  return (
    <div className="app">
      <nav className="menu" aria-label="Principal">
        <NavLink to="/" className="marca"><span className="marca-icono">{ICONO}</span>Folia</NavLink>
        <NavLink to="/" end className={clase}>{varias ? "Inicio del grupo" : "Inicio"}</NavLink>
        <NavLink to="/encuestas" className={clase}>Encuestas</NavLink>
        <NavLink to="/ccd" className={clase}>Cuadro de clasificación</NavLink>
        <NavLink to="/trd" className={clase}>Tablas de retención</NavLink>
        <span className="pronto">Próximamente: estructura orgánica, comité y actas, normograma</span>
      </nav>
      <div className="contenido">
        <header className="barra">
          <label>Empresa
            <select value={empresa?.id ?? ""} onChange={(e) => elegirEmpresa(e.target.value || null)} style={{ fontWeight: 600 }}>
              {enPanel && varias && <option value="">Todo el grupo</option>}
              {yo.empresas.map((e) => <option key={e.id} value={e.id}>{e.razon_social}</option>)}
            </select>
          </label>
          <div className="usuario">
            <span>{yo.nombre}</span>
            <span className="avatar" aria-hidden="true">{iniciales(yo.nombre)}</span>
            <button type="button" className="enlace" onClick={cerrarSesion}>Salir</button>
          </div>
        </header>
        <Outlet />
      </div>
    </div>
  );
}
