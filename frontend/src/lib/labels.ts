import type { Band, Level, SkillCategory } from "@/api/types";

export const LEVEL_LABEL: Record<Level, string> = {
  beginner: "Débutant", intermediate: "Intermédiaire", advanced: "Avancé", expert: "Expert",
};
export const CATEGORY_LABEL: Record<SkillCategory, string> = {
  technical: "Techniques et métier", language: "Langues", soft: "Savoir-être", managerial: "Management", other: "Autres",
};
export const REMOTE_LABEL: Record<string, string> = {
  remote: "Télétravail", hybrid: "Hybride", onsite: "Sur site", unknown: "", any: "Indifférent",
};
export const BAND_LABEL: Record<Band, string> = {
  strong: "Forte correspondance", medium: "Correspondance moyenne", weak: "Correspondance faible",
};
export const BAND_TEXT: Record<Band, string> = { strong: "text-strong", medium: "text-medium", weak: "text-weak" };
export const BAND_BG: Record<Band, string> = { strong: "bg-strong", medium: "bg-medium", weak: "bg-weak" };
export const SOURCE_LABEL: Record<string, string> = {
  arbeitnow: "Arbeitnow", remotive: "Remotive", adzuna: "Adzuna", manual: "Importée", demo: "Démo",
};
export const EDU_LEVELS = ["", "bac", "bac+2", "bac+3", "bac+5", "doctorat"] as const;

/** "2023-04" -> "avr. 2023" ; "2023" -> "2023" */
export function formatMonth(d: string) {
  if (!d) return "";
  const [y, m] = d.split("-");
  if (!m) return y;
  return new Date(Number(y), Number(m) - 1).toLocaleDateString("fr-FR", { month: "short", year: "numeric" });
}

export function formatPeriod(start: string, end: string, current: boolean) {
  const f = formatMonth;
  if (!start && !end && !current) return "";
  return `${f(start) || "?"} – ${current ? "aujourd'hui" : f(end) || "?"}`;
}

export function relativeDate(iso: string | null) {
  if (!iso) return "";
  const days = Math.floor((Date.now() - new Date(iso).getTime()) / 86_400_000);
  if (days <= 0) return "aujourd'hui";
  if (days === 1) return "hier";
  if (days < 30) return `il y a ${days} jours`;
  return new Date(iso).toLocaleDateString("fr-FR", { day: "numeric", month: "short" });
}

export const STATUS_LABEL: Record<string, string> = {
  draft: "Brouillon", ready: "Prête à envoyer", sent: "Envoyée", interview: "Entretien", offer: "Offre reçue",
  rejected: "Refusée", withdrawn: "Abandonnée",
};
export const STATUS_ORDER = ["ready", "draft", "sent", "interview", "offer", "rejected", "withdrawn"] as const;
export const STATUS_DOT: Record<string, string> = {
  draft: "bg-muted-foreground/40", ready: "bg-primary", sent: "bg-saffron", interview: "bg-strong",
  offer: "bg-strong", rejected: "bg-weak", withdrawn: "bg-muted-foreground/40",
};
export const QUESTION_TYPE_LABEL: Record<string, string> = {
  technical: "Technique", behavioral: "Expérience", situational: "Mise en situation", motivation: "Motivation",
};
export function formatDate(iso: string | null) {
  return iso ? new Date(iso).toLocaleDateString("fr-FR", { day: "numeric", month: "long" }) : "";
}
