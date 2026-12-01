import { ACCENT_COLOR } from "@/app/lib/constants";
import {
  COUNTRIES, dayKey, daysUntil, formatDay, formatTime, relativeDay,
  type CalendarEvent,
} from "@/app/lib/calendar";

export const CENTRAL_BANKS = [
  { country: "USD", name: "Réserve fédérale", short: "Fed" },
  { country: "EUR", name: "Banque centrale européenne", short: "BCE" },
];

export default function NextDecisionCard({ country, name, short, events, today }: {
  country: string; name: string; short: string; events: CalendarEvent[]; today: string;
}) {
  const next = events.find((e) => e.country === country && e.category === "central_bank" && e.impact === "high");
  const key  = next && dayKey(new Date(next.datetime));
  return (
    <div className="cal-cb-card">
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline" }}>
        <span style={{ fontSize: "0.72rem", fontWeight: 600, textTransform: "uppercase", letterSpacing: "0.08em", color: "#666" }}>
          {COUNTRIES[country].flag} {short}
        </span>
        {key && <span style={{ fontSize: "0.75rem", color: ACCENT_COLOR }}>{relativeDay(daysUntil(key, today))}</span>}
      </div>
      <span style={{ fontSize: "0.8rem", color: "#888" }}>Prochaine décision · {name}</span>
      {next && key ? (
        <span style={{ fontSize: "1.1rem", fontWeight: 600, textTransform: "capitalize" }}>
          {formatDay(key)} <span style={{ color: "#666", fontWeight: 400, fontSize: "0.9rem" }}>· {formatTime(next.datetime)}</span>
        </span>
      ) : (
        <span style={{ fontSize: "0.875rem", color: "#555" }}>Date non publiée</span>
      )}
    </div>
  );
}
