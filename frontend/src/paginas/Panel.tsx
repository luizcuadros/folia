import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api, type Resumen, type ResumenEmpresa } from "../api";
import { ESTADOS, fechaHora, useApp } from "../contexto";

const FASES = ["Gobierno", "Diagnóstico", "Instrumentos", "PGD y PINAR", "Implementación", "Ciclo vital", "Mejora"];

function TarjetaEmpresa({ e, abrir, elegir }: { e: ResumenEmpresa; abrir: (id: string) => void; elegir: (id: string) => void }) {
  const trd = e.trd;
  const estadoTrd = !trd ? { texto: "Sin iniciar", color: "var(--texto-3)" }
    : trd.estado === "VIGENTE" ? { texto: `Vigente · v${trd.version}`, color: "var(--ok)" }
    : trd.errores ? { texto: `${ESTADOS[trd.estado]?.texto ?? trd.estado} · ${trd.errores} error${trd.errores > 1 ? "es" : ""}`, color: "var(--error)" }
    : { texto: `${ESTADOS[trd.estado]?.texto ?? trd.estado} · lista para aprobar`, color: "var(--aviso)" };
  const estadoCcd = !e.ccd ? { texto: "Sin iniciar", color: "var(--texto-3)" }
    : e.ccd.estado === "VIGENTE" ? { texto: `Vigente · v${e.ccd.version}`, color: "var(--ok)" }
    : { texto: ESTADOS[e.ccd.estado]?.texto ?? e.ccd.estado, color: "var(--aviso)" };
  return (
    <section className="tarjeta" style={{ gap: 18 }}>
      <div className="fila entre" style={{ alignItems: "flex-start" }}>
        <div>
          <h2 style={{ fontSize: 18, fontWeight: 700 }}>{e.razon_social}</h2>
          <span className="mono small muted">{e.codigo_fondo}</span>
        </div>
        <span className={"etiqueta " + (e.fase >= 3 ? "acento" : "neutra")}>Fase {e.fase} · {e.fase_nombre}</span>
      </div>
      <div className="rejilla-3" style={{ gridTemplateColumns: "repeat(3, minmax(0, 1fr))" }}>
        <div><div className="cifra">{e.dependencias}</div><div className="small muted">dependencias</div></div>
        <div><div className="cifra">{e.series}</div><div className="small muted">series en el CCD</div></div>
        <div><div className="cifra">{e.encuestas_cerradas} / {e.encuestas_meta}</div><div className="small muted">encuestas validadas</div></div>
      </div>
      <ul style={{ margin: 0, padding: 0, listStyle: "none", borderTop: "1px solid var(--borde)" }}>
        {[
          ["Cuadro de clasificación", estadoCcd],
          ["Tabla de retención", estadoTrd],
          ["Comité de archivo", e.comite ? { texto: `Constituido · ${e.actas} acta${e.actas === 1 ? "" : "s"}`, color: "var(--ok)" } : { texto: "Sin constituir", color: "var(--aviso)" }],
        ].map(([nombre, est]) => {
          const x = est as { texto: string; color: string };
          return (
            <li key={nombre as string} className="fila entre" style={{ padding: "12px 0", borderBottom: "1px solid var(--borde)", fontSize: 14 }}>
              <span>{nombre as string}</span><span style={{ fontWeight: 600, color: x.color }}>{x.texto}</span>
            </li>
          );
        })}
      </ul>
      <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
        <ol className="ruta" aria-label={`Ruta del PGD de ${e.razon_social}: fase ${e.fase} de 7`}>
          {FASES.map((f, i) => {
            const n = i + 1;
            const llenado = n < e.fase ? 100 : n === e.fase ? e.fase_avance : 0;
            return (
              <li key={f} title={`${n} ${f}`}>
                <div className="barra-fase"><span style={{ width: `${llenado}%` }} /></div>
                <span style={{ fontWeight: n === e.fase ? 700 : 400, color: n <= e.fase ? "var(--tinta)" : "var(--texto-4)" }}>{n}</span>
              </li>
            );
          })}
        </ol>
        <span className="small muted">
          Ruta del PGD: <strong style={{ color: "var(--tinta)" }}>{e.fase} · {e.fase_nombre}</strong>
          {e.fase < 7 ? ` · sigue ${e.fase + 1} · ${FASES[e.fase]}` : ""}
        </span>
      </div>
      <div className="fila">
        {trd && trd.estado !== "VIGENTE"
          ? <button className={trd.errores ? "primario" : ""} onClick={() => abrir(e.id)}>
              {trd.errores ? "Resolver errores de la TRD" : "Revisar y aprobar la TRD"}
            </button>
          : <Link className="boton" to="/encuestas" onClick={() => elegir(e.id)}>Ver encuestas</Link>}
      </div>
    </section>
  );
}

export default function Panel() {
  const { yo, empresa, elegirEmpresa } = useApp();
  const [datos, setDatos] = useState<Resumen | null>(null);
  const [error, setError] = useState("");
  const navegar = useNavigate();

  useEffect(() => {
    setDatos(null);
    api.get<Resumen>("/api/resumen/").then(setDatos).catch((e) => setError(e.message));
  }, [empresa?.id]);

  if (error) return <main className="pagina"><p className="error-texto">{error}</p></main>;
  if (!datos) return <div className="cargando">Cargando el resumen…</div>;
  const empresas = empresa ? datos.empresas.filter((e) => e.id === empresa.id) : datos.empresas;
  const grupo = yo.empresas.length > 1 && !empresa;

  return (
    <main className="pagina">
      <div>
        <h1>{grupo ? "Programa de gestión documental del grupo" : `Programa de gestión documental`}</h1>
        <p className="muted" style={{ margin: "6px 0 0", fontSize: 14 }}>
          {grupo ? "Cada subsidiaria es un fondo documental independiente. Aquí ves el avance de todas." : empresas[0]?.razon_social}
        </p>
      </div>
      <div className="rejilla-2">
        {empresas.map((e) => <TarjetaEmpresa key={e.id} e={e} abrir={(id) => { elegirEmpresa(id); navegar("/trd"); }} elegir={elegirEmpresa} />)}
      </div>
      <section className="tarjeta">
        <div className="fila entre">
          <h2>Actividad reciente</h2>
          <span className="small" style={{ fontWeight: 600, color: datos.bitacora_integra ? "var(--ok)" : "var(--error)" }}>
            {datos.bitacora_integra ? "Bitácora íntegra · cadena verificada" : "Alerta: la cadena de la bitácora no coincide"}
          </span>
        </div>
        {datos.actividad.length === 0
          ? <p className="muted small" style={{ margin: 0 }}>Aún no hay cambios hechos desde la aplicación.</p>
          : <ul style={{ margin: 0, padding: 0, listStyle: "none" }}>
              {datos.actividad.map((a, i) => (
                <li key={i} className="fila" style={{ gap: 16, padding: "10px 0", borderBottom: i < datos.actividad.length - 1 ? "1px solid var(--borde)" : "none", fontSize: 14, flexWrap: "nowrap", alignItems: "flex-start" }}>
                  <span className="muted" style={{ minWidth: 130 }}>{fechaHora(a.fecha)}</span><span>{a.texto}</span>
                </li>
              ))}
            </ul>}
      </section>
    </main>
  );
}
