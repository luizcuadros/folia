import { createContext, useContext } from "react";
import type { Empresa, Yo } from "./api";

export interface ContextoApp {
  yo: Yo;
  empresa: Empresa | null; // null = todo el grupo (solo en el panel)
  elegirEmpresa: (id: string | null) => void;
  cerrarSesion: () => void;
}
export const Contexto = createContext<ContextoApp | null>(null);
export function useApp() {
  const c = useContext(Contexto);
  if (!c) throw new Error("Contexto de la aplicación no disponible");
  return c;
}

export const ESTADOS: Record<string, { texto: string; clase: string }> = {
  BORRADOR: { texto: "Borrador", clase: "borrador" },
  EN_REVISION: { texto: "En revisión", clase: "borrador" },
  APROBADA: { texto: "Aprobada", clase: "vigente" },
  VIGENTE: { texto: "Vigente", clase: "vigente" },
  HISTORICA: { texto: "Histórica", clase: "neutra" },
  VALIDADA_JEFE: { texto: "Validada por el jefe", clase: "vigente" },
  CERRADA: { texto: "Cerrada", clase: "vigente" },
};

export function fechaCorta(iso: string | null | undefined) {
  if (!iso) return "";
  const d = new Date(iso.length === 10 ? iso + "T12:00:00" : iso);
  return d.toLocaleDateString("es-CO", { day: "numeric", month: "short", year: "numeric" });
}
export function fechaHora(iso: string) {
  return new Date(iso).toLocaleString("es-CO", { day: "numeric", month: "short", hour: "numeric", minute: "2-digit" });
}
