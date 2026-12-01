import { ACCENT_COLOR } from "@/app/lib/constants";
import { IMPACTS, type CalendarEvent } from "@/app/lib/calendar";

/** Pastille d'impact + titre (en or pour une banque centrale) + indicateur d'ouverture. */
export default function EventTitle({ event: e, open }: { event: CalendarEvent; open: boolean }) {
  const isCb = e.category === "central_bank";
  return (
    <span className="cal-row__title">
      <span className="cal-dot" style={{ background: IMPACTS[e.impact].color }} title={`Impact ${IMPACTS[e.impact].label.toLowerCase()}`} />
      <span style={{ color: isCb ? ACCENT_COLOR : "#ccc", fontWeight: isCb ? 600 : 400 }}>{e.title}</span>
      <span className="cal-row__chevron" aria-hidden>{open ? "−" : "+"}</span>
    </span>
  );
}
