import { useEffect, useMemo, useState } from "react";
import { api, type Acta, type Regla, type ReglaTipo, type TipoDocumental, type TrdVersion, type Validacion } from "../api";
import { ESTADOS, fechaCorta, useApp } from "../contexto";

const NOMBRES_REGLA: Record<string, string> = {
  R1_DEPENDENCIA_SIN_TRD: "Dependencia sin TRD", R2_SERIE_CCD_SIN_REGLA: "Serie sin regla", R2_SUBSERIE_CCD_SIN_REGLA: "Subserie sin regla",
  R2_REGLA_DUPLICADA_NIVEL: "Regla en nivel equivocado", R3_ORDEN_ALFABETICO: "Orden alfabético", R4_CODIGO_JERARQUICO: "Código jerárquico",
  R5_SIGLAS_EN_NOMBRE: "Siglas en el nombre", R6_SUSTENTO_GENERICO: "Sustento genérico", R7_SIN_TIPOS_DOCUMENTALES: "Sin tipos documentales",
  R8_SIN_FUNDAMENTO_LEGAL: "Sin fundamento legal", R9_DDHH_INCONSISTENTE: "DD.HH. inconsistente", R10_SIN_MEMORIA: "Memoria descriptiva",
};

function capitalizar(s: string) {
  return s.charAt(0) + s.slice(1).toLowerCase();
}

/** Diálogo para elegir y ordenar los tipos documentales de una regla. */
function EditorTipos({ regla, catalogo, empresaId, cerrar, guardado }: {
  regla: Regla; catalogo: TipoDocumental[]; empresaId: string; cerrar: () => void; guardado: () => void;
}) {
  const [tipos, setTipos] = useState<ReglaTipo[]>(regla.tipos);
  const [buscar, setBuscar] = useState("");
  const [cat, setCat] = useState(catalogo);
  const [error, setError] = useState("");
  const usados = new Set(tipos.map((t) => t.tipo_documental));
  const sugeridos = cat.filter((t) => !usados.has(t.id) && t.nombre.toLowerCase().includes(buscar.toLowerCase())).slice(0, 8);

  const agregar = (t: TipoDocumental) => {
    setTipos([...tipos, { orden: tipos.length + 1, tipo_documental: t.id, tipo_documental_nombre: t.nombre, soporte: "ELECTRONICO", extension: "PDF/A" }]);
    setBuscar(""); setError("");
  };
  async function crear() {
    try {
      const nuevo = await api.post<TipoDocumental>("/api/tipos-documentales/", { empresa: empresaId, nombre: buscar.trim() });
      setCat([...cat, nuevo]); agregar(nuevo);
    } catch (e) { setError((e as Error).message); }
  }
  const actualizar = (i: number, c: Partial<ReglaTipo>) => setTipos(tipos.map((t, k) => (k === i ? { ...t, ...c } : t)));
  const mover = (i: number, d: number) => {
    const t = [...tipos]; const j = i + d;
    if (j < 0 || j >= t.length) return;
    [t[i], t[j]] = [t[j], t[i]]; setTipos(t.map((x, k) => ({ ...x, orden: k + 1 })));
  };
  async function guardar() {
    if (!tipos.length) { setError("Agrega al menos un tipo documental."); return; }
    try {
      await api.patch(`/api/trd-reglas/${regla.id}/`, {
        tipos: tipos.map((t, k) => ({ orden: k + 1, tipo_documental: t.tipo_documental, soporte: t.soporte, extension: t.soporte === "PAPEL" ? null : (t.extension || "PDF/A") })),
      });
      guardado();
    } catch (e) { setError((e as Error).message); }
  }

  return (
    <div className="velo" role="dialog" aria-modal="true" aria-labelledby="titulo-tipos">
      <div className="dialogo">
        <div>
          <h2 id="titulo-tipos" style={{ fontSize: 18 }}>Tipos documentales</h2>
          <p className="small muted" style={{ margin: "4px 0 0" }}>
            {regla.subserie_codigo ?? regla.serie_codigo} · {regla.subserie_nombre ?? capitalizar(regla.serie_nombre)}. Ordénalos como ocurren en el trámite.
          </p>
        </div>
        <ol className="lista-tipos">
          {tipos.map((t, i) => (
            <li key={t.tipo_documental} style={{ flexWrap: "wrap" }}>
              <span className="mono">{String(i + 1).padStart(2, "0")}</span>
              <span className="nombre">{t.tipo_documental_nombre}</span>
              <select aria-label={`Soporte de ${t.tipo_documental_nombre}`} value={t.soporte} onChange={(e) => actualizar(i, { soporte: e.target.value })} style={{ minHeight: 36, fontSize: 13 }}>
                <option value="ELECTRONICO">Electrónico</option><option value="PAPEL">Papel</option>
              </select>
              {t.soporte === "ELECTRONICO" && (
                <select aria-label={`Formato de ${t.tipo_documental_nombre}`} value={t.extension ?? "PDF/A"} onChange={(e) => actualizar(i, { extension: e.target.value })} style={{ minHeight: 36, fontSize: 13 }}>
                  {["PDF/A", "TIFF", "XML", "JPEG2000", "WAV"].map((x) => <option key={x}>{x}</option>)}
                </select>
              )}
              <button className="icono-boton" aria-label="Subir" onClick={() => mover(i, -1)} disabled={i === 0}>↑</button>
              <button className="icono-boton" aria-label="Bajar" onClick={() => mover(i, 1)} disabled={i === tipos.length - 1}>↓</button>
              <button className="icono-boton" aria-label={`Quitar ${t.tipo_documental_nombre}`} onClick={() => setTipos(tipos.filter((_, k) => k !== i).map((x, k) => ({ ...x, orden: k + 1 })))}>×</button>
            </li>
          ))}
        </ol>
        <label className="campo">Agregar del catálogo del grupo
          <input placeholder="Escribe para buscar: solicitud, respuesta…" value={buscar} onChange={(e) => { setBuscar(e.target.value); setError(""); }} />
        </label>
        {buscar && (
          <div className="fila" style={{ gap: 8 }}>
            {sugeridos.map((t) => <button key={t.id} className="chip" onClick={() => agregar(t)}>+ {t.nombre}</button>)}
            {!cat.some((t) => t.nombre.toLowerCase() === buscar.trim().toLowerCase()) && (
              <button className="punteado" onClick={crear}>Crear "{buscar.trim()}"</button>
            )}
          </div>
        )}
        {error && <p className="error-texto" role="alert" style={{ margin: 0 }}>{error}</p>}
        <div className="fila" style={{ justifyContent: "flex-end" }}>
          <button onClick={cerrar}>Cancelar</button>
          <button className="primario" onClick={guardar}>Guardar tipos</button>
        </div>
      </div>
    </div>
  );
}

/** Diálogo de aprobación con acta del comité. */
function Aprobar({ trd, actas, cerrar, aprobado }: { trd: TrdVersion; actas: Acta[]; cerrar: () => void; aprobado: () => void }) {
  const [acta, setActa] = useState(actas[0]?.id ?? "");
  const [desde, setDesde] = useState(new Date().toISOString().slice(0, 10));
  const [error, setError] = useState("");
  async function enviar() {
    if (!acta) { setError("Elige el acta del comité que aprueba la TRD."); return; }
    if (!desde) { setError("Indica desde cuándo rige."); return; }
    try { await api.post(`/api/trd/${trd.id}/aprobar/`, { acta, vigente_desde: desde }); aprobado(); }
    catch (e) { setError((e as Error).message); }
  }
  return (
    <div className="velo" role="dialog" aria-modal="true" aria-labelledby="titulo-aprobar">
      <div className="dialogo">
        <h2 id="titulo-aprobar" style={{ fontSize: 18 }}>Aprobar la TRD versión {trd.version}</h2>
        <p className="small muted" style={{ margin: 0 }}>
          Al aprobarla queda vigente y ya no se puede modificar: cualquier cambio posterior exige una versión nueva, también aprobada por acta.
        </p>
        {actas.length === 0
          ? <div className="aviso">No hay actas de aprobación de TRD registradas para esta empresa. Registra primero el acta del comité.</div>
          : <label className="campo">Acta del comité de archivo
              <select value={acta} onChange={(e) => { setActa(e.target.value); setError(""); }}>
                {actas.map((a) => <option key={a.id} value={a.id}>Acta {a.numero} · {fechaCorta(a.fecha)}</option>)}
              </select>
            </label>}
        <label className="campo">Vigente desde
          <input type="date" value={desde} onChange={(e) => { setDesde(e.target.value); setError(""); }} />
        </label>
        {error && <p className="error-texto" role="alert" style={{ margin: 0 }}>{error}</p>}
        <div className="fila" style={{ justifyContent: "flex-end" }}>
          <button onClick={cerrar}>Cancelar</button>
          <button className="primario" onClick={enviar} disabled={!actas.length}>Aprobar con esta acta</button>
        </div>
      </div>
    </div>
  );
}

export default function Trd() {
  const { empresa } = useApp();
  const [trd, setTrd] = useState<TrdVersion | null>(null);
  const [sinTrd, setSinTrd] = useState(false);
  const [reglas, setReglas] = useState<Regla[]>([]);
  const [val, setVal] = useState<Validacion | null>(null);
  const [catalogo, setCatalogo] = useState<TipoDocumental[]>([]);
  const [actas, setActas] = useState<Acta[]>([]);
  const [filtro, setFiltro] = useState<string>("todas");
  const [editando, setEditando] = useState<Regla | null>(null);
  const [aprobando, setAprobando] = useState(false);
  const [memoria, setMemoria] = useState("");
  const [aviso, setAviso] = useState<{ texto: string; error?: boolean } | null>(null);
  const [error, setError] = useState("");

  async function cargar() {
    const versiones = await api.get<TrdVersion[]>("/api/trd/");
    const actual = versiones.filter((v) => v.tipo === "TRD").sort((a, b) => b.version - a.version)[0];
    if (!actual) { setSinTrd(true); setTrd(null); return; }
    const [r, v, c, a] = await Promise.all([
      api.get<Regla[]>(`/api/trd-reglas/?trd_version=${actual.id}`),
      api.get<Validacion>(`/api/trd/${actual.id}/validar/`),
      api.get<TipoDocumental[]>("/api/tipos-documentales/"),
      api.get<Acta[]>("/api/actas/"),
    ]);
    setTrd(actual); setSinTrd(false); setReglas(r); setVal(v); setCatalogo(c);
    setActas(a.filter((x) => x.tipo === "APROBACION_TRD"));
  }

  useEffect(() => {
    if (!empresa) return;
    setTrd(null); setFiltro("todas"); setAviso(null);
    cargar().catch((e) => setError(e.message));
  }, [empresa?.id]);

  const dependencias = useMemo(() => {
    const m = new Map<string, string>();
    reglas.forEach((r) => m.set(r.dependencia_codigo, r.dependencia_nombre));
    return [...m.entries()];
  }, [reglas]);

  if (error) return <main className="pagina"><p className="error-texto">{error}</p></main>;
  if (sinTrd) return <main className="pagina"><h1>Tablas de retención</h1><p className="muted">{empresa?.razon_social} aún no tiene una TRD. Primero se aprueba el cuadro de clasificación.</p></main>;
  if (!trd || !val) return <div className="cargando">Cargando la tabla de retención…</div>;

  const editable = trd.estado === "BORRADOR" || trd.estado === "EN_REVISION";
  const conError = (r: Regla) => r.tipos.length === 0;
  const advertencia = (r: Regla) => val.hallazgos.some((h) => h.severidad === "ADVERTENCIA" && h.referencia.startsWith(r.serie_codigo));
  const visibles = reglas.filter((r) => filtro === "todas" || (filtro === "errores" ? conError(r) : r.dependencia_codigo === filtro));
  const nSeries = new Set(reglas.map((r) => r.serie_codigo)).size;
  const faltaMemoria = val.hallazgos.some((h) => h.regla === "R10_SIN_MEMORIA");
  // Las advertencias se repiten por serie: se agrupan en una tarjeta por regla
  const advertenciasPorRegla: Record<string, { mensaje: string; refs: string[] }> = {};
  val.hallazgos.filter((h) => h.severidad === "ADVERTENCIA").forEach((h) => {
    const g = (advertenciasPorRegla[h.regla] ??= { mensaje: h.mensaje, refs: [] });
    if (!g.refs.includes(h.referencia)) g.refs.push(h.referencia);
  });
  Object.values(advertenciasPorRegla).forEach((g) => g.refs.sort());

  async function guardarMemoria() {
    if (!memoria.trim()) { setAviso({ texto: "Indica dónde está la memoria descriptiva.", error: true }); return; }
    try {
      await api.patch(`/api/trd/${trd!.id}/`, { memoria_descriptiva_uri: memoria.trim() });
      setMemoria(""); setAviso({ texto: "Memoria descriptiva registrada." }); await cargar();
    } catch (e) { setAviso({ texto: (e as Error).message, error: true }); }
  }
  async function revalidar() {
    setVal(await api.get<Validacion>(`/api/trd/${trd!.id}/validar/`));
    setAviso({ texto: "Validación actualizada." });
  }

  return (
    <main className="pagina">
      <div className="fila entre" style={{ alignItems: "flex-end", gap: 16 }}>
        <div>
          <span className="small muted">Tablas de retención › {empresa?.razon_social}</span>
          <div className="fila" style={{ marginTop: 6 }}>
            <h1>TRD · versión {trd.version}</h1>
            <span className={"etiqueta " + (ESTADOS[trd.estado]?.clase ?? "neutra")}>{ESTADOS[trd.estado]?.texto ?? trd.estado}</span>
          </div>
          <p className="muted" style={{ margin: "6px 0 0", fontSize: 14 }}>
            {dependencias.length} dependencias · {nSeries} series · {reglas.length} reglas de retención
          </p>
        </div>
        <div className="fila">
          <a className="boton" href={`/api/trd/${trd.id}/exportar/`}>Exportar a Excel</a>
          {editable && <button onClick={revalidar}>Validar de nuevo</button>}
          {editable && <button className="primario" disabled={!val.aprobable} onClick={() => setAprobando(true)}
            title={val.aprobable ? undefined : "Corrige los errores del validador para poder aprobar"}>Aprobar con acta</button>}
        </div>
      </div>

      {aviso && <div className={aviso.error ? "aviso" : "exito"} role="status">{aviso.texto}</div>}

      {!editable ? (
        <div className="exito">
          <strong>TRD vigente</strong> desde {fechaCorta(trd.vigente_desde)}, aprobada el {fechaCorta(trd.fecha_aprobacion)}.
          Ya no se puede modificar: los cambios se hacen en una versión nueva.
        </div>
      ) : (
        <section className="tarjeta" aria-label="Resultado del validador">
          <div className="fila entre">
            <div className="fila" style={{ gap: 10 }}>
              <svg aria-hidden="true" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke={val.aprobable ? "var(--ok)" : "var(--error)"} strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                {val.aprobable ? <path d="M5 12l5 5 9-10" /> : <><circle cx="12" cy="12" r="9" /><path d="M12 8v5M12 16h.01" /></>}
              </svg>
              <h2>{val.aprobable ? "Lista para aprobar" : "No se puede aprobar todavía"}</h2>
            </div>
            <span className="small muted">Guía de evaluación de TRD · AGN 2024 · {val.errores} error{val.errores === 1 ? "" : "es"} · {val.advertencias} advertencia{val.advertencias === 1 ? "" : "s"}</span>
          </div>
          {val.hallazgos.length > 0 && (
            <div className="rejilla-3">
              {val.hallazgos.filter((h) => h.severidad === "ERROR").map((h, i) => {
                const regla = reglas.find((r) => r.serie_codigo === h.referencia && conError(r));
                return (
                  <div key={i} className="hallazgo ERROR">
                    <span className="tipo">ERROR · {h.regla.split("_")[0]}</span>
                    <span style={{ fontSize: 14, fontWeight: 600 }}>{h.regla === "R10_SIN_MEMORIA" ? "Memoria descriptiva" : `${h.referencia} · ${NOMBRES_REGLA[h.regla] ?? h.regla}`}</span>
                    <span className="small muted">{h.mensaje}</span>
                    {h.regla === "R7_SIN_TIPOS_DOCUMENTALES" && regla && <button className="enlace" style={{ alignSelf: "flex-start" }} onClick={() => setEditando(regla)}>Agregar tipos documentales</button>}
                  </div>
                );
              })}
              {Object.entries(advertenciasPorRegla).map(([regla, { mensaje, refs }]) => (
                <div key={regla} className="hallazgo ADVERTENCIA">
                  <span className="tipo">ADVERTENCIA · {regla.split("_")[0]}</span>
                  <span style={{ fontSize: 14, fontWeight: 600 }}>{NOMBRES_REGLA[regla] ?? regla} en {refs.length} serie{refs.length === 1 ? "" : "s"}</span>
                  <span className="mono small" style={{ color: "var(--texto-2)" }}>{refs.join(" · ")}</span>
                  <span className="small muted">{mensaje}</span>
                </div>
              ))}
            </div>
          )}
          {faltaMemoria && (
            <div className="fila" style={{ gap: 8, alignItems: "flex-end" }}>
              <label className="campo" style={{ flex: "1 1 320px" }}>Ubicación de la memoria descriptiva (enlace o ruta del documento)
                <input placeholder="Ej.: https://intranet/gd/memoria_trd_v1.pdf" value={memoria} onChange={(e) => { setMemoria(e.target.value); setAviso(null); }} />
              </label>
              <button onClick={guardarMemoria}>Registrar memoria</button>
            </div>
          )}
        </section>
      )}

      <section className="tarjeta" style={{ padding: 0, gap: 0 }} aria-label="Reglas de retención">
        <div className="fila" style={{ gap: 8, padding: "14px 16px", borderBottom: "1px solid var(--borde)" }}>
          <button className={"chip" + (filtro === "todas" ? " activo" : "")} onClick={() => setFiltro("todas")}>Todas ({reglas.length})</button>
          {dependencias.map(([cod, nombre]) => (
            <button key={cod} className={"chip" + (filtro === cod ? " activo" : "")} onClick={() => setFiltro(cod)}>{cod} {nombre}</button>
          ))}
          {reglas.some(conError) && <button className={"chip error" + (filtro === "errores" ? " activo" : "")} onClick={() => setFiltro("errores")}>Con errores ({reglas.filter(conError).length})</button>}
        </div>
        <div className="tabla-caja">
          <table className="t">
            <thead><tr>
              <th scope="col" style={{ width: "11%" }}>Código</th>
              <th scope="col" style={{ width: "26%" }}>Serie / subserie</th>
              <th scope="col" style={{ width: "27%" }}>Tipos documentales</th>
              <th scope="col" className="centro" style={{ width: "8%" }}>Gestión</th>
              <th scope="col" className="centro" style={{ width: "8%" }}>Central</th>
              <th scope="col" style={{ width: "10%" }}>Disposición</th>
              <th scope="col" style={{ width: "10%" }}>Estado</th>
            </tr></thead>
            <tbody>
              {visibles.map((r) => (
                <tr key={r.id} className={conError(r) ? "con-error" : undefined}>
                  <td className="mono muted">{r.subserie_codigo ?? r.serie_codigo}</td>
                  <th scope="row" style={{ fontWeight: 500 }}>
                    <div className="small muted" style={{ fontWeight: 400 }}>{r.subserie_codigo ? r.serie_nombre : "SERIE"}</div>
                    <div>{r.subserie_nombre ?? capitalizar(r.serie_nombre)}</div>
                  </th>
                  <td>
                    {r.tipos.length
                      ? <span className="muted">{r.tipos.map((t) => t.tipo_documental_nombre).join(" · ")}</span>
                      : editable ? <button className="punteado error" onClick={() => setEditando(r)}>+ Agregar tipos documentales</button>
                      : <span className="muted">—</span>}
                    {r.tipos.length > 0 && editable && <div><button className="enlace small" onClick={() => setEditando(r)}>Editar</button></div>}
                  </td>
                  <td className="centro">{r.retencion_gestion_anios ?? "—"} años</td>
                  <td className="centro">{r.retencion_central_anios} años</td>
                  <td>
                    <span className={"disp " + r.disposicion}>{r.disposicion}{r.disposicion === "S" && r.seleccion_porcentaje ? ` ${Number(r.seleccion_porcentaje)}%` : ""}</span>
                    {r.reproduccion_tecnica !== "NINGUNA" && <span className="small muted"> · {r.reproduccion_tecnica === "DIGITALIZACION" ? "D" : "M"}</span>}
                  </td>
                  <td className="small" style={{ fontWeight: conError(r) ? 600 : 400, color: conError(r) ? "var(--error)" : advertencia(r) ? "var(--aviso)" : "var(--ok)" }}>
                    {conError(r) ? "Error R7" : advertencia(r) ? "Advertencia R8" : "Completa"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <div className="small muted" style={{ padding: "12px 16px", borderTop: "1px solid var(--borde)" }}>
          CT conservación total · S selección · E eliminación · D digitalización · M microfilmación · Tiempos de la demostración: ficticios
        </div>
      </section>

      {editando && empresa && (
        <EditorTipos regla={editando} catalogo={catalogo} empresaId={empresa.id} cerrar={() => setEditando(null)}
          guardado={async () => { setEditando(null); setAviso({ texto: "Tipos documentales guardados." }); await cargar(); }} />
      )}
      {aprobando && (
        <Aprobar trd={trd} actas={actas} cerrar={() => setAprobando(false)}
          aprobado={async () => { setAprobando(false); setAviso({ texto: "TRD aprobada y vigente." }); await cargar(); }} />
      )}
    </main>
  );
}
