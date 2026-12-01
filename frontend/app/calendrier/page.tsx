"use client";

import { useEffect, useMemo, useState } from "react";
import { API_BASE } from "../lib/constants";
import EventExplanation from "../components/EventExplanation";
import {
  COUNTRIES, IMPACTS, SOURCE_LABELS,
  dayKey, daysUntil, formatDay, formatTime, relativeDay,
  type CalendarEvent, type CalendarResponse, type Impact,
} from "../lib/calendar";

const IMPACT_ORDER: Impact[] = ["high", "medium", "low"];

const CENTRAL_BANKS = [
  { country: "USD", name: "Réserve fédérale", short: "Fed" },
  { country: "EUR", name: "Banque centrale européenne", short: "BCE" },
];

export default function CalendarPage() {
  const [data, setData]           = useState<CalendarResponse | null>(null);
  const [error, setError]         = useState(false);
  const [impacts, setImpacts]     = useState<Set<Impact>>(new Set(["high", "medium"]));
  const [countries, setCountries] = useState<Set<string>>(new Set());

  useEffect(() => {
    fetch(`${API_BASE}/calendar`)
      .then((r) => { if (!r.ok) throw new Error(); return r.json(); })
      .then(setData)
      .catch(() => setError(true));
  }, []);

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
    <main style={{ padding: "2rem", maxWidth: 960, margin: "0 auto" }}>
      <div style={{ marginBottom: "2rem" }}>
        <h1 style={{ fontSize: "1.5rem", fontWeight: 700 }}>Calendrier</h1>
        <p style={{ color: "#555", fontSize: "0.8rem", marginTop: "0.25rem" }}>
          Événements susceptibles de faire bouger les marchés · heures de Paris
        </p>
      </div>

      {error && (
        <p style={{ color: "#555", fontSize: "0.875rem" }}>
          Impossible de charger le calendrier. L’API est-elle démarrée ?
        </p>
      )}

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
            <p style={{ color: "#555", fontSize: "0.875rem" }}>Aucun événement pour ces filtres.</p>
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

function NextDecisionCard({ country, name, short, events, today }: {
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
        {key && <span style={{ fontSize: "0.75rem", color: "#f5c842" }}>{relativeDay(daysUntil(key, today))}</span>}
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

function DaySection({ dayKey: key, events, today }: { dayKey: string; events: CalendarEvent[]; today: string }) {
  const isToday = key === today;
  return (
    <section>
      <h2 className="cal-day-title" style={{ color: isToday ? "#f5c842" : "#888" }}>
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
  const isCb    = e.category === "central_bank";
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
        <span className="cal-row__title">
          <span className="cal-dot" style={{ background: IMPACTS[e.impact].color }} title={`Impact ${IMPACTS[e.impact].label.toLowerCase()}`} />
          <span style={{ color: isCb ? "#f5c842" : "#ccc", fontWeight: isCb ? 600 : 400 }}>{e.title}</span>
          <span className="cal-row__chevron" aria-hidden>{open ? "−" : "+"}</span>
        </span>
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
