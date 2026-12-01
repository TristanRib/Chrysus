"use client";

import { useMemo, useState } from "react";
import { ACCENT_COLOR } from "@/app/lib/constants";
import { useApi } from "@/app/lib/api";
import EventExplanation from "@/app/components/events/EventExplanation";
import NextDecisionCard, { CENTRAL_BANKS } from "@/app/components/events/NextDecisionCard";
import EventTitle from "@/app/components/events/EventTitle";
import { ErrorText, MutedText, PageHeader } from "@/app/components/ui";
import {
  COUNTRIES, IMPACTS, SOURCE_LABELS,
  dayKey, formatDay, formatTime,
  type CalendarEvent, type CalendarResponse, type Impact,
} from "@/app/lib/calendar";

const IMPACT_ORDER: Impact[] = ["high", "medium", "low"];

export default function CalendarPage() {
  const { data, error }           = useApi<CalendarResponse>("/calendar");
  const [impacts, setImpacts]     = useState<Set<Impact>>(new Set(["high", "medium"]));
  const [countries, setCountries] = useState<Set<string>>(new Set());

  const today = dayKey(new Date());

  const upcoming = useMemo(
    () => (data?.events ?? []).filter((e) => dayKey(new Date(e.datetime)) >= today),
    [data, today],
  );

  const availableCountries = useMemo(
    () => Object.keys(COUNTRIES).filter((c) => upcoming.some((e) => e.country === c)),
    [upcoming],
  );

  const visible = upcoming.filter((e) =>
    impacts.has(e.impact) &&
    (countries.size === 0 || countries.has(e.country)),
  );

  const days = groupByDay(visible);
  const coverageEnd = data?.macro_coverage?.end;
  const failing = Object.entries(data?.sources ?? {}).filter(([, s]) => !s.ok).map(([k]) => SOURCE_LABELS[k] ?? k);

  return (
    <main className="page">
      <PageHeader title="Calendrier" subtitle="Événements susceptibles de faire bouger les marchés · heures de Paris" />

      {error && <ErrorText>Impossible de charger le calendrier. L’API est-elle démarrée ?</ErrorText>}

      {!data && !error && <CalendarSkeleton />}

      {data && (
        <>
          <section style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(260px, 1fr))", gap: "0.75rem", marginBottom: "2rem" }}>
            {CENTRAL_BANKS.map((cb) => (
              <NextDecisionCard key={cb.country} {...cb} events={upcoming} today={today} />
            ))}
          </section>

          <div style={{ display: "flex", flexWrap: "wrap", gap: "1.5rem", marginBottom: "1.5rem" }}>
            <FilterGroup label="Impact">
              {IMPACT_ORDER.map((i) => (
                <Chip key={i} active={impacts.has(i)} onClick={() => setImpacts(toggle(impacts, i))}>
                  <span className="cal-dot" style={{ background: IMPACTS[i].color }} />
                  {IMPACTS[i].label}
                </Chip>
              ))}
            </FilterGroup>
            <FilterGroup label="Zone">
              <Chip active={countries.size === 0} onClick={() => setCountries(new Set())}>Toutes</Chip>
              {availableCountries.map((c) => (
                <Chip key={c} active={countries.has(c)} onClick={() => setCountries(toggle(countries, c))}>
                  {COUNTRIES[c].flag} {c}
                </Chip>
              ))}
            </FilterGroup>
          </div>

          {failing.length > 0 && (
            <p style={{ color: "#fb923c", fontSize: "0.8rem", marginBottom: "1rem" }}>
              Source indisponible : {failing.join(", ")} — données possiblement incomplètes.
            </p>
          )}

          {days.length === 0 && (
            <MutedText>Aucun événement pour ces filtres.</MutedText>
          )}

          <div style={{ display: "flex", flexDirection: "column", gap: "1.5rem" }}>
            {days.map(([key, events], i) => (
              <div key={key}>
                {coverageEnd && key > coverageEnd && (i === 0 || days[i - 1][0] <= coverageEnd) && (
                  <p className="cal-coverage-note">
                    Au-delà de cette semaine, seules les décisions des banques centrales sont connues à l’avance.
                  </p>
                )}
                <DaySection dayKey={key} events={events} today={today} />
              </div>
            ))}
          </div>

          <p style={{ color: "#333", fontSize: "0.72rem", marginTop: "2.5rem" }}>
            Sources : Forex Factory (statistiques de la semaine), federalreserve.gov, ecb.europa.eu
          </p>
        </>
      )}
    </main>
  );
}

function groupByDay(events: CalendarEvent[]): [string, CalendarEvent[]][] {
  const map = new Map<string, CalendarEvent[]>();
  for (const e of events) {
    const key = dayKey(new Date(e.datetime));
    map.set(key, [...(map.get(key) ?? []), e]);
  }
  return [...map.entries()];
}

function toggle<T>(set: Set<T>, value: T): Set<T> {
  const next = new Set(set);
  if (next.has(value)) next.delete(value); else next.add(value);
  return next;
}

function DaySection({ dayKey: key, events, today }: { dayKey: string; events: CalendarEvent[]; today: string }) {
  const isToday = key === today;
  return (
    <section>
      <h2 className="cal-day-title" style={{ color: isToday ? ACCENT_COLOR : "#888" }}>
        {formatDay(key)}{isToday && " · aujourd’hui"}
      </h2>
      <div className="cal-list">
        <div className="cal-row cal-row--head" aria-hidden>
          <span>Heure</span>
          <span>Zone</span>
          <span>Événement</span>
          <span className="cal-row__num">Prévision</span>
          <span className="cal-row__num">Précédent</span>
        </div>
        {events.map((e) => <EventRow key={e.id} event={e} />)}
      </div>
    </section>
  );
}

function EventRow({ event: e }: { event: CalendarEvent }) {
  const [open, setOpen] = useState(false);
  const country = COUNTRIES[e.country] ?? { flag: "", label: e.country };
  const past    = new Date(e.datetime).getTime() < Date.now();
  return (
    <div className="cal-item">
      <button
        type="button"
        className={`cal-row${open ? " cal-row--open" : ""}`}
        style={{ opacity: past && !open ? 0.45 : 1 }}
        onClick={() => setOpen(!open)}
        aria-expanded={open}
        title="Comprendre cet événement"
      >
        <span className="cal-row__time">{e.all_day ? "Journée" : formatTime(e.datetime)}</span>
        <span className="cal-row__country" title={country.label}>{country.flag} {e.country}</span>
        <EventTitle event={e} open={open} />
        <span className="cal-row__num" title="Prévision">{e.forecast ?? ""}</span>
        <span className="cal-row__num cal-row__num--muted" title="Précédent">{e.previous ?? ""}</span>
      </button>
      {open && <EventExplanation event={e} />}
    </div>
  );
}

function FilterGroup({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div style={{ display: "flex", alignItems: "center", flexWrap: "wrap", gap: "0.4rem" }}>
      <span style={{ fontSize: "0.72rem", color: "#555", textTransform: "uppercase", letterSpacing: "0.06em", marginRight: "0.25rem" }}>
        {label}
      </span>
      {children}
    </div>
  );
}

function Chip({ active, onClick, children }: { active: boolean; onClick: () => void; children: React.ReactNode }) {
  return (
    <button onClick={onClick} className={`cal-chip${active ? " cal-chip--active" : ""}`}>
      {children}
    </button>
  );
}

function CalendarSkeleton() {
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "0.75rem" }}>
      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "0.75rem", marginBottom: "1.25rem" }}>
        {[0, 1].map((i) => <div key={i} style={{ height: 96, background: "#111", borderRadius: 10 }} />)}
      </div>
      {[0, 1, 2, 3, 4, 5].map((i) => <div key={i} style={{ height: 44, background: "#0f0f0f", borderRadius: 6 }} />)}
    </div>
  );
}
