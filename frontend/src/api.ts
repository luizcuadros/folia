// Cliente de la API de Folia: sesión de Django con CSRF y empresa activa en cabecera.
let csrf = "";
let empresaActiva = "";

export function fijarEmpresa(id: string) {
  empresaActiva = id;
}

export class ErrorApi extends Error {
  constructor(mensaje: string, public estado: number) {
    super(mensaje);
  }
}

async function pedir<T>(metodo: string, ruta: string, cuerpo?: unknown, sinEmpresa = false): Promise<T> {
  const cabeceras: Record<string, string> = { Accept: "application/json" };
  if (cuerpo !== undefined) cabeceras["Content-Type"] = "application/json";
  if (metodo !== "GET") cabeceras["X-CSRFToken"] = csrf;
  if (empresaActiva && !sinEmpresa) cabeceras["X-Empresa-Id"] = empresaActiva;
  const r = await fetch(ruta, {
    method: metodo, headers: cabeceras, credentials: "same-origin",
    body: cuerpo === undefined ? undefined : JSON.stringify(cuerpo),
  });
  const texto = await r.text();
  const datos = texto ? JSON.parse(texto) : null;
  if (!r.ok) {
    const msg = datos?.error ?? datos?.detail ?? (typeof datos === "object" && datos
      ? Object.entries(datos).map(([k, v]) => `${k}: ${Array.isArray(v) ? v.join(" ") : v}`).join(" · ")
      : `Error ${r.status}`);
    throw new ErrorApi(String(msg), r.status);
  }
  return datos as T;
}

export const api = {
  get: <T,>(ruta: string, sinEmpresa = false) => pedir<T>("GET", ruta, undefined, sinEmpresa),
  post: <T,>(ruta: string, cuerpo?: unknown) => pedir<T>("POST", ruta, cuerpo ?? {}),
  patch: <T,>(ruta: string, cuerpo: unknown) => pedir<T>("PATCH", ruta, cuerpo),
  del: <T,>(ruta: string) => pedir<T>("DELETE", ruta),
};

export interface Sesion { autenticado: boolean; csrf: string; usuario: { nombre: string; email: string } | null }

export async function leerSesion(): Promise<Sesion> {
  const s = await pedir<Sesion>("GET", "/api/sesion/", undefined, true);
  csrf = s.csrf;
  return s;
}
export async function ingresar(email: string, password: string): Promise<Sesion> {
  const s = await pedir<Sesion>("POST", "/api/sesion/", { email, password }, true);
  csrf = s.csrf;
  return s;
}
export async function salir() {
  const s = await pedir<Sesion>("DELETE", "/api/sesion/", undefined, true);
  csrf = s.csrf;
}

// Tipos del dominio (los que usa la interfaz)
export interface Empresa { id: string; razon_social: string; codigo_fondo: string; roles: string[] }
export interface Yo { id: string; nombre: string; email: string; empresas: Empresa[] }
export interface Hallazgo { severidad: "ERROR" | "ADVERTENCIA"; regla: string; referencia: string; mensaje: string }
export interface Validacion { aprobable: boolean; errores: number; advertencias: number; hallazgos: Hallazgo[] }
export interface TrdVersion {
  id: string; empresa: string; tipo: string; version: number; estado: string; ccd_version: string;
  memoria_descriptiva_uri: string | null; fecha_aprobacion: string | null; vigente_desde: string | null; acta: string | null;
}
export interface ReglaTipo { orden: number; tipo_documental: string; tipo_documental_nombre?: string; soporte: string; extension: string | null }
export interface Regla {
  id: string; serie_codigo: string; serie_nombre: string; subserie_codigo: string | null; subserie_nombre: string | null;
  dependencia_id: string; dependencia_codigo: string; dependencia_nombre: string;
  retencion_gestion_anios: number | null; retencion_central_anios: number; disposicion: "CT" | "S" | "E";
  reproduccion_tecnica: string; seleccion_porcentaje: string | null; tipos: ReglaTipo[];
}
export interface TipoDocumental { id: string; nombre: string }
export interface Acta { id: string; tipo: string; numero: string; fecha: string }
export interface Dependencia { id: string; empresa: string; codigo: string; nombre: string; produce_documentos: boolean; activa: boolean }
export interface Encuesta {
  id: string; empresa: string; dependencia: string; dependencia_codigo: string; dependencia_nombre: string; fecha: string;
  estado: string; funciones: string | null; sistema_organizacion: string | null; volumen_anual_metros: string | null;
  volumen_anual_gb: string | null; realiza_seleccion_descarte: boolean | null; total_unidades: number;
}
export interface UnidadTipo { orden: number; nombre_tipo: string; tipo_documental?: string | null }
export interface Unidad {
  id?: string; empresa: string; encuesta_oficina: string; nombre_unidad: string; funcion: string | null; soporte: string[];
  formato: string | null; ordenacion: string | null; periodicidad: string | null; retencion_actual: string | null;
  quien_establece_retencion: string | null; consultan: string[]; motivo_consulta: string | null;
  normas_reguladoras: string | null; ccd_serie: string | null; serie_codigo?: string | null; serie_nombre?: string | null;
  tipos: UnidadTipo[];
}
export interface ResumenEmpresa {
  id: string; razon_social: string; codigo_fondo: string; fase: number; fase_nombre: string; fase_avance: number;
  dependencias: number; dependencias_productoras: number; series: number; encuestas_cerradas: number; encuestas_meta: number;
  ccd: { id: string; version: number; estado: string } | null;
  trd: { id: string; version: number; estado: string; errores: number; advertencias: number } | null;
  comite: boolean; actas: number;
}
export interface Resumen { empresas: ResumenEmpresa[]; actividad: { fecha: string; texto: string }[]; bitacora_integra: boolean }
