"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { API_BASE } from "../lib/constants";
import { findAsset } from "../lib/assets";
import type { CalendarEvent } from "../lib/calendar";

type Explanation = {
  resume: string;
  importance: string;
  scenarios: { cas: string; effet: string }[];
  actifs: { cle: string; effet: string; categorie: string; ticker: string }[];
};

// Une explication ne dépend que du titre, du pays et de la catégorie : on la garde pour la session
const cache = new Map<string, Promise<Explanation>>();

function loadExplanation(e: CalendarEvent): Promise<Explanation> {
  const params = new URLSearchParams({ title: e.title, country: e.country, category: e.category });
  const key = params.toString();
  if (!cache.has(key)) {
    const p = fetch(`${API_BASE}/calendar/explain?${key}`).then((r) => {
      if (!r.ok) throw new Error(String(r.status));
      return r.json();
    });
    p.catch(() => cache.delete(key));  // un échec ne doit pas rester en cache
    cache.set(key, p);
  }
  return cache.get(key)!;
}

export default function EventExplanation({ event }: { event: CalendarEvent }) {
  const [data, setData]   = useState<Explanation | null>(null);
  const [error, setError] = useState(false);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let cancelled = false;
    setError(false);
    loadExplanation(event)
      .then((d) => { if (!cancelled) setData(d); })
      .catch(() => { if (!cancelled) setError(true); });
    return () => { cancelled = true; };
  }, [event, attempt]);

  if (error) return (
    <div className="cal-explain" style={{ display: "flex", alignItems: "center", gap: "1rem" }}>
      <span style={{ fontSize: "0.8rem", color: "#555" }}>Explication indisponible</span>
      <button onClick={() => setAttempt(attempt + 1)} className="btn-commentary">Réessayer</button>
    </div>
  );

  if (!data) return (
    <div className="cal-explain">
      {[70, 90, 55].map((w, i) => (
        <div key={i} style={{ width: `${w}%`, height: 11, background: "#1a1a1a", borderRadius: 4, marginBottom: 8 }} />
      ))}
    </div>
  );

  return (
    <div className="cal-explain">
      <p className="cal-explain__text">{data.resume}</p>
      {data.importance && <p className="cal-explain__text" style={{ color: "#888" }}>{data.importance}</p>}

      {(event.forecast || event.previous) && (
        <p className="cal-explain__figures">
          {event.forecast && <>Prévision <strong>{event.forecast}</strong></>}
          {event.forecast && event.previous && " · "}
          {event.previous && <>Précédent <strong>{event.previous}</strong></>}
        </p>
      )}

      {data.scenarios.length > 0 && (
        <div className="cal-explain__grid">
          {data.scenarios.map((s) => (
            <div key={s.cas} className="cal-explain__card">
              <span className="cal-explain__label">{s.cas}</span>
              <span style={{ fontSize: "0.82rem", color: "#bbb", lineHeight: 1.5 }}>{s.effet}</span>
            </div>
          ))}
        </div>
      )}

      {data.actifs.length > 0 && (
        <div style={{ marginTop: "1rem" }}>
          <span className="cal-explain__label">Actifs concernés</span>
          <ul style={{ listStyle: "none", display: "flex", flexDirection: "column", gap: "0.4rem", marginTop: "0.4rem" }}>
            {data.actifs.map((a) => {
              const asset = findAsset(a.ticker);
              return (
                <li key={a.cle} style={{ fontSize: "0.82rem", color: "#999", lineHeight: 1.5 }}>
                  <Link href={`/marches/${encodeURIComponent(a.ticker)}`} className="cal-explain__asset">
                    {asset ? `${asset.name} (${asset.symbol})` : a.ticker}
                  </Link>
                  {" — "}{a.effet}
                </li>
              );
            })}
          </ul>
        </div>
      )}

      <p style={{ fontSize: "0.68rem", color: "#333", marginTop: "1rem" }}>
        Explication générée par IA · réactions habituelles, pas une prédiction
      </p>
    </div>
  );
}
