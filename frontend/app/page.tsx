"use client";

import { useState } from "react";
import Link from "next/link";
import { CATEGORY_COLORS, API_TO_CATEGORY } from "@/app/lib/constants";
import { useApi } from "@/app/lib/api";
import { ASSETS, CATEGORIES, type Category } from "@/app/lib/assets";
import { formatPrice } from "@/app/lib/format";
import {
  COUNTRIES, dayKey, daysUntil, formatDay, formatTime,
  type CalendarEvent, type CalendarResponse,
} from "@/app/lib/calendar";
import ChangeTag from "@/app/components/ui/ChangeTag";
import EventExplanation from "@/app/components/events/EventExplanation";
import NextDecisionCard, { CENTRAL_BANKS } from "@/app/components/events/NextDecisionCard";
import EventTitle from "@/app/components/events/EventTitle";
import { ErrorText, MutedText, PageHeader } from "@/app/components/ui";

const UPCOMING_DAYS = 7;
const UPCOMING_MAX  = 8;

type SnapshotItem = {
  category: string;
  asset: string;
  ticker: string;
  price: number;
  change_pct: number;
};

type MarketItem = SnapshotItem & { displayCategory: Category; name: string; symbol: string; order: number };

function enrich(items: SnapshotItem[]): MarketItem[] {
  return items.flatMap((item) => {
    const cat = API_TO_CATEGORY[item.category];
    if (!cat) return [];
    const order = ASSETS[cat].findIndex((a) => a.apiPath === `/${item.category}/${item.asset}`);
    if (order < 0) return [];
    const { name, symbol } = ASSETS[cat][order];
    return [{ ...item, displayCategory: cat, name, symbol, order }];
  });
}

export default function Dashboard() {
  const snapshot = useApi<SnapshotItem[]>("/snapshot");
  const calendar = useApi<CalendarResponse>("/calendar");

  const todayLabel = new Date().toLocaleDateString("fr-FR", { weekday: "long", day: "numeric", month: "long" });

  return (
    <main className="page">
      <PageHeader title="Tableau de bord" subtitle={<span style={{ textTransform: "capitalize" }}>{todayLabel}</span>} />

      <div style={{ display: "flex", flexDirection: "column", gap: "2.25rem" }}>
        <MarketsSection items={snapshot.data ? enrich(snapshot.data) : null} error={snapshot.error} />
        <EventsSection data={calendar.data} error={calendar.error} />
      </div>
    </main>
  );
}

// ── Marchés ───────────────────────────────────────────────────────────────────

function MarketsSection({ items, error }: { items: MarketItem[] | null; error: boolean }) {
  return (
    <section>
      <SectionTitle title="Marchés" hint="Variation sur 24h" href="/marches" linkLabel="Tous les marchés" />
      {error ? <ErrorText /> : (
        <div style={{ display: "flex", flexDirection: "column", gap: "0.5rem" }}>
          {CATEGORIES.map((cat) => (
            <div key={cat} className="mkt-grid">
              {items
                ? items.filter((i) => i.displayCategory === cat).sort((a, b) => a.order - b.order)
                    .map((item) => <MarketTile key={item.ticker} item={item} />)
                : ASSETS[cat].map((a) => <div key={a.ticker} className="mkt-tile mkt-tile--skeleton" />)}
            </div>
          ))}
        </div>
      )}
    </section>
  );
}

function MarketTile({ item }: { item: MarketItem }) {
  return (
    <Link href={`/marches/${encodeURIComponent(item.ticker)}`} className="mkt-tile" title={item.name}>
      <span className="mkt-tile__symbol" style={{ color: CATEGORY_COLORS[item.displayCategory] }}>{item.symbol}</span>
      <span className="mkt-tile__price">{formatPrice(item.price)}</span>
      <ChangeTag value={item.change_pct} fontSize="0.78rem" />
    </Link>
  );
}

// ── Événements ────────────────────────────────────────────────────────────────

function EventsSection({ data, error }: { data: CalendarResponse | null; error: boolean }) {
  const now   = Date.now();
  const today = dayKey(new Date());

  const upcoming = (data?.events ?? []).filter((e) => new Date(e.datetime).getTime() >= now);

  const important = upcoming
    .filter((e) => e.impact === "high" && daysUntil(dayKey(new Date(e.datetime)), today) < UPCOMING_DAYS)
    .slice(0, UPCOMING_MAX);

  return (
    <section>
      <SectionTitle
        title="À venir"
        hint={`Événements à fort impact · ${UPCOMING_DAYS} prochains jours`}
        href="/calendrier"
        linkLabel="Tout le calendrier"
      />
      {error ? <ErrorText /> : !data ? <EventsSkeleton /> : (
        <>
          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(260px, 1fr))", gap: "0.75rem", marginBottom: "1rem" }}>
            {CENTRAL_BANKS.map((cb) => <NextDecisionCard key={cb.country} {...cb} events={upcoming} today={today} />)}
          </div>
          {important.length === 0 ? (
            <MutedText>Aucun événement à fort impact dans les {UPCOMING_DAYS} prochains jours.</MutedText>
          ) : (
            <div className="cal-list">
              {important.map((e) => <UpcomingRow key={e.id} event={e} today={today} />)}
            </div>
          )}
        </>
      )}
    </section>
  );
}

function UpcomingRow({ event: e, today }: { event: CalendarEvent; today: string }) {
  const [open, setOpen] = useState(false);
  const key     = dayKey(new Date(e.datetime));
  const n       = daysUntil(key, today);
  const day     = n === 0 ? "Aujourd’hui" : n === 1 ? "Demain" : formatDay(key);
  const country = COUNTRIES[e.country] ?? { flag: "", label: e.country };
  return (
    <div className="cal-item">
      <button type="button" className={`up-row${open ? " cal-row--open" : ""}`} onClick={() => setOpen(!open)} aria-expanded={open}>
        <span className="up-row__when">
          <span style={{ textTransform: "capitalize" }}>{day}</span>
          <span className="up-row__time">{e.all_day ? "Journée" : formatTime(e.datetime)}</span>
        </span>
        <span className="cal-row__country" title={country.label}>{country.flag} {e.country}</span>
        <EventTitle event={e} open={open} />
      </button>
      {open && <EventExplanation event={e} />}
    </div>
  );
}

// ── Communs ───────────────────────────────────────────────────────────────────

function SectionTitle({ title, hint, href, linkLabel }: { title: string; hint: string; href: string; linkLabel: string }) {
  return (
    <div style={{ display: "flex", alignItems: "baseline", justifyContent: "space-between", gap: "1rem", marginBottom: "0.75rem" }}>
      <div style={{ display: "flex", alignItems: "baseline", gap: "0.6rem", flexWrap: "wrap" }}>
        <h2 style={{ fontSize: "0.8rem", fontWeight: 600, textTransform: "uppercase", letterSpacing: "0.08em", color: "#888" }}>{title}</h2>
        <span style={{ fontSize: "0.75rem", color: "#444" }}>{hint}</span>
      </div>
      <Link href={href} className="back-link" style={{ fontSize: "0.78rem", whiteSpace: "nowrap" }}>{linkLabel} →</Link>
    </div>
  );
}

function EventsSkeleton() {
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "0.75rem" }}>
      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "0.75rem" }}>
        {[0, 1].map((i) => <div key={i} style={{ height: 96, background: "#111", borderRadius: 10 }} />)}
      </div>
      {[0, 1, 2, 3].map((i) => <div key={i} style={{ height: 48, background: "#0f0f0f", borderRadius: 6 }} />)}
    </div>
  );
}
