"use client";

import { useState } from "react";
import { useApi } from "@/app/lib/api";
import { type Period } from "@/app/lib/constants";
import { SkeletonLines } from "@/app/components/ui";

type Props = { apiPath: string; period: Period };

const BOX = { marginTop: "2rem", borderRadius: 8, background: "#111", border: "1px solid #1e1e1e" } as const;

export default function Commentary({ apiPath, period }: Props) {
  // Chargé seulement au clic (chaque analyse consomme du quota Groq), pour la période choisie à ce moment
  const [requested, setRequested] = useState<string | null>(null);
  const { data, error, loading, reload } = useApi<{ commentary: string }>(requested);

  function request() {
    const path = `/commentary${apiPath}?period=${period}`;
    if (path === requested) reload(); else setRequested(path);
  }

  if (!requested) return (
    <div style={{ marginTop: "2rem" }}>
      <button onClick={request} className="btn-commentary">Analyser</button>
    </div>
  );

  if (loading) return <div style={{ ...BOX, padding: "1rem" }}><SkeletonLines /></div>;

  if (error || !data) return (
    <div style={{ marginTop: "2rem", display: "flex", alignItems: "center", gap: "1rem" }}>
      <span style={{ fontSize: "0.8rem", color: "#555" }}>Analyse indisponible</span>
      <button onClick={request} className="btn-commentary">Réessayer</button>
    </div>
  );

  return (
    <div style={{ ...BOX, padding: "1rem 1.25rem" }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "0.6rem" }}>
        <span style={{ fontSize: "0.7rem", color: "#444", textTransform: "uppercase", letterSpacing: "0.08em" }}>
          Analyse · qwen3.8-27b
        </span>
        <button onClick={request} title="Regénérer" className="btn-regen">↺</button>
      </div>
      <p style={{ fontSize: "0.875rem", color: "#aaa", lineHeight: 1.7, margin: 0 }}>{data.commentary}</p>
    </div>
  );
}
