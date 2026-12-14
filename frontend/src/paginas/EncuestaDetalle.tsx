import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api, type Encuesta, type Unidad } from "../api";
import { ESTADOS, fechaCorta, useApp } from "../contexto";

interface Serie { id: string; codigo: string; nombre: string; ccd_version: string; dependencia: string }
interface CcdV { id: string; version: number }

const SOPORTES = [["PAPEL", "Papel"], ["ELECTRONICO", "Electrónico"], ["MICROFILME", "Microfilme"], ["OTRO", "Otro"]];
const FORMATOS = [["EXPEDIENTE", "Expediente"], ["LIBRO", "Libro"], ["DOCUMENTO_SIMPLE", "Documento simple"]];
const ORDENACION = [["CRONOLOGICA", "Cronológica"], ["NUMERICA", "Numérica"], ["ONOMASTICA", "Onomástica"], ["ALFATEMATICA", "Alfatemática"], ["OTRA", "Otra"]];
const PERIODICIDAD = [["DIARIA", "Diaria"], ["SEMANAL", "Semanal"], ["MENSUAL", "Mensual"], ["ANUAL", "Anual"], ["OTRA", "Otra"]];
const CONSULTAN = [["MISMA_OFICINA", "La misma oficina"], ["OTRAS_OFICINAS", "Otras oficinas"], ["OTRAS_ENTIDADES", "Otras entidades"], ["PERSONAS", "Personas naturales"]];

function unidadVacia(empresa: string, encuesta: string): Unidad {
  return {
    empresa, encuesta_oficina: encuesta, nombre_unidad: "", funcion: "", soporte: [], formato: "EXPEDIENTE",
    ordenacion: null, periodicidad: null, retencion_actual: "", quien_establece_retencion: "", consultan: [],
    motivo_consulta: "", normas_reguladoras: "", ccd_serie: null, tipos: [],
  };
}

function Seleccion({ etiqueta, valor, opciones, cambiar, deshabilitado }: {
  etiqueta: string; valor: string | null; opciones: string[][]; cambiar: (v: string | null) => void; deshabilitado: boolean;
}) {
  return (
    <label className="campo">{etiqueta}
      <select value={valor ?? ""} disabled={deshabilitado} onChange={(e) => cambiar(e.target.value || null)}>
        <option value="">Sin definir</option>
        {opciones.map(([v, t]) => <option key={v} value={v}>{t}</option>)}
      </select>
    </label>
  );
}

function Marcas({ leyenda, valores, opciones, cambiar, deshabilitado }: {
  leyenda: string; valores: string[]; opciones: string[][]; cambiar: (v: string[]) => void; deshabilitado: boolean;
}) {
  return (
    <fieldset style={{ border: "none", margin: 0, padding: 0 }}>
      <legend className="campo" style={{ padding: "0 0 8px", fontSize: 13, fontWeight: 600, color: "var(--texto-2)" }}>{leyenda}</legend>
      <div className="fila" style={{ gap: 8 }}>
        {opciones.map(([v, t]) => {
          const marcada = valores.includes(v);
          return (
            <label key={v} className={"opcion" + (marcada ? " marcada" : "")}>
              <input type="checkbox" checked={marcada} disabled={deshabilitado}
                onChange={() => cambiar(marcada ? valores.filter((x) => x !== v) : [...valores, v])} /> {t}
            </label>
          );
        })}
      </div>
    </fieldset>
  );
}

export default function EncuestaDetalle() {
  const { id } = useParams();
  const { empresa } = useApp();
  const [enc, setEnc] = useState<Encuesta | null>(null);
  const [unidades, setUnidades] = useState<Unidad[]>([]);
  const [series, setSeries] = useState<Serie[]>([]);
  const [actual, setActual] = useState<Unidad | null>(null);
  const [nuevoTipo, setNuevoTipo] = useState("");
  const [mensaje, setMensaje] = useState<{ texto: string; error?: boolean } | null>(null);
  const [errNombre, setErrNombre] = useState("");

  async function cargar(seleccionar?: string) {
    const [e, u, ccds, s] = await Promise.all([
      api.get<Encuesta>(`/api/encuestas/${id}/`),
      api.get<Unidad[]>(`/api/encuesta-unidades/?encuesta=${id}`),
      api.get<CcdV[]>("/api/ccd/"),
      api.get<Serie[]>("/api/ccd-series/"),
    ]);
    const ultimo = ccds.sort((a, b) => b.version - a.version)[0];
    setEnc(e); setUnidades(u);
    setSeries(s.filter((x) => x.ccd_version === ultimo?.id));
    const elegida = u.find((x) => x.id === seleccionar) ?? u[0];
    setActual(elegida ? structuredClone(elegida) : unidadVacia(e.empresa, e.id));
  }

  useEffect(() => { cargar().catch((e) => setMensaje({ texto: e.message, error: true })); }, [id, empresa?.id]);

  if (!enc || !actual) return <div className="cargando">{mensaje?.texto ?? "Cargando la encuesta…"}</div>;
  const soloLectura = enc.estado !== "BORRADOR";
  const indice = unidades.findIndex((u) => u.id === actual.id);
  const parteI = Boolean(enc.funciones && enc.sistema_organizacion);
  const serieElegida = series.find((s) => s.id === actual.ccd_serie);
  const cambiar = (c: Partial<Unidad>) => { setActual({ ...actual, ...c }); setMensaje(null); };
  const cambiarEnc = (c: Partial<Encuesta>) => { setEnc({ ...enc, ...c }); setMensaje(null); };

  function agregarTipo() {
    const nombre = nuevoTipo.trim();
    if (!nombre) return;
    cambiar({ tipos: [...actual!.tipos, { orden: actual!.tipos.length + 1, nombre_tipo: nombre }] });
    setNuevoTipo("");
  }
  function moverTipo(i: number, d: number) {
    const t = [...actual!.tipos];
    const j = i + d;
    if (j < 0 || j >= t.length) return;
    [t[i], t[j]] = [t[j], t[i]];
    cambiar({ tipos: t.map((x, k) => ({ ...x, orden: k + 1 })) });
  }
  function quitarTipo(i: number) {
    cambiar({ tipos: actual!.tipos.filter((_, k) => k !== i).map((x, k) => ({ ...x, orden: k + 1 })) });
  }

  async function guardarParteI() {
    try {
      await api.patch(`/api/encuestas/${enc!.id}/`, {
        funciones: enc!.funciones, sistema_organizacion: enc!.sistema_organizacion,
        volumen_anual_metros: enc!.volumen_anual_metros || null, volumen_anual_gb: enc!.volumen_anual_gb || null,
        realiza_seleccion_descarte: enc!.realiza_seleccion_descarte,
      });
      setMensaje({ texto: "Parte I guardada." });
    } catch (e) { setMensaje({ texto: (e as Error).message, error: true }); }
  }

  async function guardarUnidad(siguiente?: "nueva") {
    if (!actual!.nombre_unidad.trim()) { setErrNombre("Escribe el nombre de la unidad documental."); return; }
    setErrNombre("");
    const { serie_codigo: _a, serie_nombre: _b, ...datos } = actual!;
    try {
      const guardada = datos.id
        ? await api.patch<Unidad>(`/api/encuesta-unidades/${datos.id}/`, datos)
        : await api.post<Unidad>("/api/encuesta-unidades/", datos);
      await cargar(guardada.id);
      if (siguiente === "nueva") setActual(unidadVacia(enc!.empresa, enc!.id));
      setMensaje({ texto: `Unidad "${guardada.nombre_unidad}" guardada.` });
    } catch (e) { setMensaje({ texto: (e as Error).message, error: true }); }
  }

  async function validar() {
    try {
      await api.post(`/api/encuestas/${enc!.id}/cerrar/`);
      await cargar(actual!.id);
      setMensaje({ texto: "Encuesta validada. Ya puede usarse para conformar las series." });
    } catch (e) { setMensaje({ texto: (e as Error).message, error: true }); }
  }

  return (
    <main className="pagina" style={{ flexDirection: "row", flexWrap: "wrap", alignItems: "flex-start", gap: 24 }}>
      <div style={{ flex: "999 1 560px", minWidth: 0, display: "flex", flexDirection: "column", gap: 20 }}>
        <div>
          <span className="small muted"><Link to="/encuestas">Encuestas</Link> › {enc.dependencia_codigo} {enc.dependencia_nombre}</span>
          <div className="fila" style={{ marginTop: 6 }}>
            <h1>Encuesta de unidad documental</h1>
            <span className={"etiqueta " + (ESTADOS[enc.estado]?.clase ?? "neutra")}>{enc.estado === "BORRADOR" ? "En curso" : ESTADOS[enc.estado]?.texto}</span>
          </div>
          <p className="muted" style={{ margin: "6px 0 0", fontSize: 14 }}>
            {enc.dependencia_nombre} · iniciada el {fechaCorta(enc.fecha)}{soloLectura ? " · solo lectura" : ""}
          </p>
        </div>

        {mensaje && <div className={mensaje.error ? "aviso" : "exito"} role="status" style={mensaje.error ? { color: "var(--error)", background: "var(--error-fondo)", borderColor: "var(--error-borde)" } : undefined}>{mensaje.texto}</div>}

        <section className="tarjeta">
          <h2>Parte I · Datos de la oficina</h2>
          <label className="campo">Funciones de la dependencia
            <textarea value={enc.funciones ?? ""} disabled={soloLectura} onChange={(e) => cambiarEnc({ funciones: e.target.value })} />
          </label>
          <div className="rejilla-3">
            <label className="campo">Cómo organizan hoy el archivo
              <input value={enc.sistema_organizacion ?? ""} disabled={soloLectura} onChange={(e) => cambiarEnc({ sistema_organizacion: e.target.value })} />
            </label>
            <label className="campo">Volumen anual (metros lineales)
              <input inputMode="decimal" value={enc.volumen_anual_metros ?? ""} disabled={soloLectura} onChange={(e) => cambiarEnc({ volumen_anual_metros: e.target.value })} />
            </label>
            <label className="campo">Volumen anual electrónico (GB)
              <input inputMode="decimal" value={enc.volumen_anual_gb ?? ""} disabled={soloLectura} onChange={(e) => cambiarEnc({ volumen_anual_gb: e.target.value })} />
            </label>
          </div>
          {!soloLectura && <div><button onClick={guardarParteI}>Guardar parte I</button></div>}
        </section>

        <section className="tarjeta" style={{ gap: 18 }}>
          <div className="fila entre">
            <h2>Parte II · Unidades documentales</h2>
            <span className="small muted">{indice >= 0 ? `Unidad ${indice + 1} de ${unidades.length}` : "Unidad nueva"}</span>
          </div>
          <div className="fila" style={{ gap: 8 }}>
            {unidades.map((u) => (
              <button key={u.id} className={"chip" + (u.id === actual.id ? " activo" : "")} onClick={() => { setActual(structuredClone(u)); setMensaje(null); }}>{u.nombre_unidad}</button>
            ))}
            {!soloLectura && <button className="chip" onClick={() => setActual(unidadVacia(enc.empresa, enc.id))}>+ Nueva unidad</button>}
          </div>

          <div className="rejilla-2">
            <label className="campo">Nombre de la unidad documental
              <input value={actual.nombre_unidad} disabled={soloLectura} aria-invalid={Boolean(errNombre)}
                onChange={(e) => { cambiar({ nombre_unidad: e.target.value }); setErrNombre(""); }} />
              {errNombre && <span className="error-texto">{errNombre}</span>}
            </label>
            <label className="campo">Función que la genera
              <input value={actual.funcion ?? ""} disabled={soloLectura} onChange={(e) => cambiar({ funcion: e.target.value })} />
            </label>
          </div>

          <Marcas leyenda="Soporte" valores={actual.soporte} opciones={SOPORTES} deshabilitado={soloLectura} cambiar={(v) => cambiar({ soporte: v })} />

          <div className="rejilla-3">
            <Seleccion etiqueta="Formato" valor={actual.formato} opciones={FORMATOS} deshabilitado={soloLectura} cambiar={(v) => cambiar({ formato: v })} />
            <Seleccion etiqueta="Ordenación" valor={actual.ordenacion} opciones={ORDENACION} deshabilitado={soloLectura} cambiar={(v) => cambiar({ ordenacion: v })} />
            <Seleccion etiqueta="Periodicidad" valor={actual.periodicidad} opciones={PERIODICIDAD} deshabilitado={soloLectura} cambiar={(v) => cambiar({ periodicidad: v })} />
          </div>

          <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
            <span className="campo">¿Qué documentos la conforman? (en el orden del trámite)</span>
            {actual.tipos.length === 0 && <span className="small muted">Aún no hay tipos documentales.</span>}
            <ol className="lista-tipos">
              {actual.tipos.map((t, i) => (
                <li key={i}>
                  <span className="mono">{String(i + 1).padStart(2, "0")}</span>
                  <span className="nombre">{t.nombre_tipo}</span>
                  {!soloLectura && <>
                    <button className="icono-boton" aria-label={`Subir ${t.nombre_tipo}`} onClick={() => moverTipo(i, -1)} disabled={i === 0}>↑</button>
                    <button className="icono-boton" aria-label={`Bajar ${t.nombre_tipo}`} onClick={() => moverTipo(i, 1)} disabled={i === actual.tipos.length - 1}>↓</button>
                    <button className="icono-boton" aria-label={`Quitar ${t.nombre_tipo}`} onClick={() => quitarTipo(i)}>×</button>
                  </>}
                </li>
              ))}
            </ol>
            {!soloLectura && (
              <div className="fila" style={{ gap: 8 }}>
                <input aria-label="Nuevo tipo documental" placeholder="Ej.: Acta de liquidación" value={nuevoTipo}
                  onChange={(e) => setNuevoTipo(e.target.value)} onKeyDown={(e) => { if (e.key === "Enter") { e.preventDefault(); agregarTipo(); } }}
                  style={{ flex: "1 1 240px" }} />
                <button className="punteado" onClick={agregarTipo} disabled={!nuevoTipo.trim()}>+ Agregar tipo documental</button>
              </div>
            )}
          </div>

          <div className="rejilla-2">
            <label className="campo">¿Cuánto tiempo la conservan hoy en la oficina?
              <input value={actual.retencion_actual ?? ""} disabled={soloLectura} onChange={(e) => cambiar({ retencion_actual: e.target.value })} />
            </label>
            <label className="campo">Normas que regulan su producción o conservación
              <input value={actual.normas_reguladoras ?? ""} disabled={soloLectura} onChange={(e) => cambiar({ normas_reguladoras: e.target.value })} />
            </label>
          </div>
          <Marcas leyenda="¿Quién la consulta?" valores={actual.consultan} opciones={CONSULTAN} deshabilitado={soloLectura} cambiar={(v) => cambiar({ consultan: v })} />
          <label className="campo">¿Para qué la consultan?
            <input value={actual.motivo_consulta ?? ""} disabled={soloLectura} onChange={(e) => cambiar({ motivo_consulta: e.target.value })} />
          </label>
        </section>

        {!soloLectura && (
          <div className="fila entre">
            <button onClick={() => guardarUnidad("nueva")}>Guardar y agregar otra</button>
            <div className="fila">
              <button onClick={() => guardarUnidad()}>Guardar unidad</button>
              <button className="primario" onClick={validar} disabled={!unidades.length}>Validar encuesta (jefe)</button>
            </div>
          </div>
        )}
      </div>

      <aside style={{ flex: "1 1 280px", maxWidth: 340, display: "flex", flexDirection: "column", gap: 16 }}>
        <section className="tarjeta">
          <h2 style={{ fontSize: 15 }}>Avance de la encuesta</h2>
          <div className="fila small" style={{ gap: 10 }}><span aria-hidden="true">{parteI ? "✓" : "○"}</span>Parte I · Datos de la oficina</div>
          <div className="fila small" style={{ gap: 10, fontWeight: 600 }}><span aria-hidden="true">{unidades.length ? "✓" : "○"}</span>Parte II · {unidades.length} unidad{unidades.length === 1 ? "" : "es"}</div>
          <div className="fila small" style={{ gap: 10, color: soloLectura ? "var(--ok)" : "var(--texto-3)" }}><span aria-hidden="true">{soloLectura ? "✓" : "○"}</span>Validación del jefe</div>
        </section>
        <section className="tarjeta">
          <h2 style={{ fontSize: 15 }}>Mapeo al cuadro de clasificación</h2>
          <span className="small muted">Esta unidad alimenta la serie:</span>
          {serieElegida
            ? <div style={{ border: "1px solid var(--acento)", background: "var(--acento-suave)", borderRadius: 2, padding: "10px 12px" }}>
                <div className="mono small" style={{ color: "var(--acento)" }}>{serieElegida.codigo}</div>
                <div style={{ fontWeight: 600, fontSize: 14, color: "var(--acento-osc)" }}>{serieElegida.nombre}</div>
              </div>
            : <span className="small" style={{ color: "var(--aviso)" }}>Sin asignar</span>}
          <label className="campo">Cambiar serie
            <select value={actual.ccd_serie ?? ""} disabled={soloLectura} onChange={(e) => cambiar({ ccd_serie: e.target.value || null })}>
              <option value="">Sin asignar</option>
              {series.filter((s) => s.dependencia === enc.dependencia).map((s) => <option key={s.id} value={s.id}>{s.codigo} {s.nombre}</option>)}
            </select>
          </label>
        </section>
        <section className="aviso">
          <strong>Pista para la valoración.</strong> Si la unidad soporta derechos de terceros (laborales, pensionales, contractuales),
          registra la norma que sustenta su tiempo de retención: la TRD la pedirá como fundamento legal.
        </section>
      </aside>
    </main>
  );
}
