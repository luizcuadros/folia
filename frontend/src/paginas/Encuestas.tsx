import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api, type Dependencia, type Encuesta } from "../api";
import { ESTADOS, fechaCorta, useApp } from "../contexto";

export default function Encuestas() {
  const { empresa } = useApp();
  const navegar = useNavigate();
  const [deps, setDeps] = useState<Dependencia[] | null>(null);
  const [encuestas, setEncuestas] = useState<Encuesta[]>([]);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!empresa) return;
    setDeps(null);
    Promise.all([api.get<Dependencia[]>("/api/dependencias/"), api.get<Encuesta[]>("/api/encuestas/")])
      .then(([d, e]) => { setDeps(d); setEncuestas(e); })
      .catch((e) => setError(e.message));
  }, [empresa?.id]);

  async function iniciar(dep: Dependencia) {
    try {
      const nueva = await api.post<Encuesta>("/api/encuestas/", {
        empresa: empresa!.id, dependencia: dep.id, fecha: new Date().toISOString().slice(0, 10),
      });
      navegar(`/encuestas/${nueva.id}`);
    } catch (e) { setError((e as Error).message); }
  }

  if (!empresa || !deps) return <div className="cargando">{error || "Cargando encuestas…"}</div>;
  const productoras = deps.filter((d) => d.produce_documentos && d.activa);
  const validadas = encuestas.filter((e) => e.estado !== "BORRADOR").length;

  return (
    <main className="pagina">
      <div>
        <h1>Encuestas de unidad documental</h1>
        <p className="muted" style={{ margin: "6px 0 0", fontSize: 14 }}>
          Una por dependencia productora. Son la base para conformar las series y valorar los tiempos de retención.
        </p>
      </div>
      <section className="tarjeta" style={{ gap: 10 }}>
        <div className="fila entre">
          <h2>Avance</h2>
          <span className="small muted">{validadas} de {productoras.length} dependencias con encuesta validada</span>
        </div>
        <div className="progreso"><span style={{ width: `${productoras.length ? (validadas / productoras.length) * 100 : 0}%` }} /></div>
      </section>
      {error && <p className="error-texto" role="alert">{error}</p>}
      <section className="tarjeta" style={{ padding: 0 }}>
        <div className="tabla-caja">
          <table className="t" style={{ minWidth: 640 }}>
            <thead><tr>
              <th scope="col" style={{ width: "12%" }}>Código</th>
              <th scope="col" style={{ width: "34%" }}>Dependencia</th>
              <th scope="col" style={{ width: "18%" }}>Unidades</th>
              <th scope="col" style={{ width: "18%" }}>Estado</th>
              <th scope="col" style={{ width: "18%" }}><span className="muted">Acción</span></th>
            </tr></thead>
            <tbody>
              {productoras.map((d) => {
                const enc = encuestas.find((e) => e.dependencia === d.id);
                return (
                  <tr key={d.id}>
                    <td className="mono muted">{d.codigo}</td>
                    <th scope="row" style={{ fontWeight: 500 }}>{d.nombre}</th>
                    <td>{enc ? `${enc.total_unidades} unidad${enc.total_unidades === 1 ? "" : "es"}` : <span className="muted">—</span>}</td>
                    <td>{enc
                      ? <span className={"etiqueta " + (ESTADOS[enc.estado]?.clase ?? "neutra")}>{enc.estado === "BORRADOR" ? "En curso" : ESTADOS[enc.estado]?.texto}</span>
                      : <span className="etiqueta neutra">Sin iniciar</span>}
                      {enc && <div className="small muted" style={{ marginTop: 6 }}>{fechaCorta(enc.fecha)}</div>}
                    </td>
                    <td>{enc
                      ? <Link className="boton" to={`/encuestas/${enc.id}`}>{enc.estado === "BORRADOR" ? "Continuar" : "Ver"}</Link>
                      : <button onClick={() => iniciar(d)}>Iniciar encuesta</button>}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </section>
    </main>
  );
}
