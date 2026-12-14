import { useState, type FormEvent } from "react";
import { ingresar } from "../api";

export default function Ingreso({ alIngresar }: { alIngresar: () => Promise<void> }) {
  const [email, setEmail] = useState("");
  const [clave, setClave] = useState("");
  const [error, setError] = useState("");
  const [enviando, setEnviando] = useState(false);

  async function enviar(e: FormEvent) {
    e.preventDefault();
    if (!email.trim() || !clave) { setError("Escribe tu correo y tu contraseña."); return; }
    setEnviando(true); setError("");
    try { await ingresar(email, clave); await alIngresar(); }
    catch (err) { setError((err as Error).message); }
    finally { setEnviando(false); }
  }

  return (
    <div className="ingreso">
      <form className="tarjeta" onSubmit={enviar} noValidate style={{ gap: 18, padding: 32 }}>
        <div className="marca" style={{ padding: 0 }}>
          <span className="marca-icono"><svg aria-hidden="true" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="#FBF8F2" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M6 3h9l3 3v15H6z" /><path d="M9 10h6M9 14h6M9 18h3" /></svg></span>
          Folia
        </div>
        <div>
          <h1 style={{ fontSize: 22 }}>Ingresar</h1>
          <p className="muted small" style={{ margin: "6px 0 0" }}>Gestión documental alineada con el Archivo General de la Nación.</p>
        </div>
        <label className="campo">Correo
          <input type="email" autoComplete="username" value={email} onChange={(e) => { setEmail(e.target.value); setError(""); }} />
        </label>
        <label className="campo">Contraseña
          <input type="password" autoComplete="current-password" value={clave} onChange={(e) => { setClave(e.target.value); setError(""); }} />
        </label>
        {error && <p className="error-texto" role="alert" style={{ margin: 0 }}>{error}</p>}
        <button type="submit" className="primario" disabled={enviando}>{enviando ? "Ingresando…" : "Ingresar"}</button>
        <div className="aviso">
          <strong>Demostración (Grupo Ceiba).</strong> Contraseña <span className="mono">Folia-Demo-2026</span> para:<br />
          <span className="mono">lider@ceiba.demo</span> · ve las dos subsidiarias<br />
          <span className="mono">archivo@ceibalogistica.demo</span> · solo Ceiba Logística
        </div>
      </form>
    </div>
  );
}
