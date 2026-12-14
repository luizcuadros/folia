import { useEffect, useState } from "react";
import { api } from "../api";
import { ESTADOS, fechaCorta, useApp } from "../contexto";

interface Arbol {
  ccd: { id: string; version: number; estado: string; vigente_desde: string | null };
  dependencias: { id: string; codigo: string; nombre: string; series: { id: string; codigo: string; nombre: string; es_ddhh: boolean; subseries: { id: string; codigo: string; nombre: string }[] }[] }[];
}

export default function Ccd() {
  const { empresa } = useApp();
  const [arbol, setArbol] = useState<Arbol | null>(null);
  const [vacio, setVacio] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!empresa) return;
    setArbol(null); setVacio(false);
    api.get<{ id: string; version: number }[]>("/api/ccd/")
      .then(async (v) => {
        const ultimo = v.sort((a, b) => b.version - a.version)[0];
        if (!ultimo) { setVacio(true); return; }
        setArbol(await api.get<Arbol>(`/api/ccd/${ultimo.id}/arbol/`));
      })
      .catch((e) => setError(e.message));
  }, [empresa?.id]);

  if (error) return <main className="pagina"><p className="error-texto">{error}</p></main>;
  if (vacio) return <main className="pagina"><h1>Cuadro de clasificación</h1><p className="muted">{empresa?.razon_social} aún no tiene cuadro de clasificación.</p></main>;
  if (!arbol) return <div className="cargando">Cargando el cuadro de clasificación…</div>;
  const nSeries = arbol.dependencias.reduce((n, d) => n + d.series.length, 0);

  return (
    <main className="pagina">
      <div>
        <div className="fila">
          <h1>Cuadro de clasificación · versión {arbol.ccd.version}</h1>
          <span className={"etiqueta " + (ESTADOS[arbol.ccd.estado]?.clase ?? "neutra")}>{ESTADOS[arbol.ccd.estado]?.texto ?? arbol.ccd.estado}</span>
        </div>
        <p className="muted" style={{ margin: "6px 0 0", fontSize: 14 }}>
          {arbol.dependencias.length} dependencias productoras · {nSeries} series
          {arbol.ccd.vigente_desde ? ` · vigente desde ${fechaCorta(arbol.ccd.vigente_desde)}` : ""}
        </p>
      </div>
      {arbol.dependencias.map((d) => (
        <section key={d.id} className="tarjeta" style={{ gap: 10 }}>
          <h2><span className="mono muted" style={{ marginRight: 10 }}>{d.codigo}</span>{d.nombre}</h2>
          <ul style={{ margin: 0, padding: 0, listStyle: "none", display: "flex", flexDirection: "column", gap: 8 }}>
            {d.series.map((s) => (
              <li key={s.id} style={{ borderTop: "1px solid var(--borde)", paddingTop: 8 }}>
                <div className="fila" style={{ gap: 10 }}>
                  <span className="mono small" style={{ color: "var(--acento)", minWidth: 80 }}>{s.codigo}</span>
                  <strong style={{ fontSize: 14 }}>{s.nombre}</strong>
                  {s.es_ddhh && <span className="etiqueta acento">DD.HH./DIH</span>}
                </div>
                {s.subseries.length > 0 && (
                  <ul style={{ margin: "6px 0 0", padding: "0 0 0 90px", listStyle: "none", display: "flex", flexDirection: "column", gap: 4 }}>
                    {s.subseries.map((x) => (
                      <li key={x.id} className="fila small" style={{ gap: 10 }}>
                        <span className="mono muted" style={{ minWidth: 80 }}>{x.codigo}</span>{x.nombre}
                      </li>
                    ))}
                  </ul>
                )}
              </li>
            ))}
          </ul>
        </section>
      ))}
    </main>
  );
}
