export type Impact   = "high" | "medium" | "low";
export type EventCategory = "central_bank" | "macro" | "speech" | "holiday";

export type CalendarEvent = {
  id: string;
  datetime: string;        // ISO UTC
  all_day: boolean;
  title: string;
  country: string;         // code devise (USD, EUR…) ou "All"
  category: EventCategory;
  impact: Impact;
  forecast: string | null;
  previous: string | null;
  source: "forexfactory" | "fed" | "ecb";
};

export type CalendarResponse = {
  events: CalendarEvent[];
  sources: Record<string, { ok: boolean; fetched_at: string | null }>;
  macro_coverage: { start: string; end: string } | null;
};

export const TIME_ZONE = "Europe/Paris";

export const COUNTRIES: Record<string, { flag: string; label: string }> = {
  USD: { flag: "🇺🇸", label: "États-Unis" },
  EUR: { flag: "🇪🇺", label: "Zone euro" },
  GBP: { flag: "🇬🇧", label: "Royaume-Uni" },
  JPY: { flag: "🇯🇵", label: "Japon" },
  CHF: { flag: "🇨🇭", label: "Suisse" },
  CAD: { flag: "🇨🇦", label: "Canada" },
  AUD: { flag: "🇦🇺", label: "Australie" },
  NZD: { flag: "🇳🇿", label: "Nouvelle-Zélande" },
  CNY: { flag: "🇨🇳", label: "Chine" },
  All: { flag: "🌐", label: "Mondial" },
};

export const IMPACTS: Record<Impact, { label: string; color: string }> = {
  high:   { label: "Élevé",  color: "#f87171" },
  medium: { label: "Moyen",  color: "#fb923c" },
  low:    { label: "Faible", color: "#555"    },
};

export const SOURCE_LABELS: Record<string, string> = {
  forexfactory: "Forex Factory",
  fed:          "Fed",
  ecb:          "BCE",
};

/** Clé de jour (AAAA-MM-JJ) dans le fuseau de Paris. */
export function dayKey(d: Date): string {
  return d.toLocaleDateString("sv-SE", { timeZone: TIME_ZONE });
}

export function formatDay(key: string): string {
  return new Date(`${key}T12:00:00Z`).toLocaleDateString("fr-FR", {
    weekday: "long", day: "numeric", month: "long", timeZone: TIME_ZONE,
  });
}

export function formatTime(iso: string): string {
  return new Date(iso).toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit", timeZone: TIME_ZONE });
}

export function daysUntil(key: string, today: string): number {
  return Math.round((Date.parse(key) - Date.parse(today)) / 86_400_000);
}

export function relativeDay(n: number): string {
  if (n === 0) return "aujourd’hui";
  if (n === 1) return "demain";
  return `dans ${n} jours`;
}
