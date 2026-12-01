"use client";

import { useState } from "react";
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from "recharts";
import PeriodSelector from "@/app/components/ui/PeriodSelector";
import { ACCENT_COLOR, CHART_STYLE, UP_COLOR, DOWN_COLOR, type Period } from "@/app/lib/constants";
import { useApi } from "@/app/lib/api";
import { ErrorText } from "@/app/components/ui";
import { formatPrice } from "@/app/lib/format";

type DataPoint = { date: string; close: number };

type Props = {
  apiPath: string;
  period?: Period;
  onPeriodChange?: (p: Period) => void;
};

export default function AssetChart({ apiPath, period: controlledPeriod, onPeriodChange }: Props) {
  const [internalPeriod, setInternalPeriod] = useState<Period>("1mo");
  const period = controlledPeriod ?? internalPeriod;
  const setPeriod = (p: Period) => {
    setInternalPeriod(p);
    onPeriodChange?.(p);
  };

  const history = useApi<{ data: DataPoint[] }>(`${apiPath}?period=${period}`);
  const data    = history.data?.data ?? [];
  const { loading, error } = history;

  const latest = data.at(-1);
  const first  = data.at(0);
  const change    = latest && first ? latest.close - first.close : null;
  const changePct = change && first  ? (change / first.close) * 100 : null;
  const isUp      = (change ?? 0) >= 0;

  return (
    <div>
      <PeriodSelector value={period} onChange={setPeriod} />

      {latest && (
        <div style={{ margin: "1.25rem 0" }}>
          <span style={{ fontSize: "2rem", fontWeight: 700, color: ACCENT_COLOR }}>
            {formatPrice(latest.close)}
          </span>
          {changePct !== null && (
            <span style={{ marginLeft: "0.75rem", color: isUp ? UP_COLOR : DOWN_COLOR, fontSize: "0.95rem" }}>
              {isUp ? "+" : ""}{change?.toFixed(2)} ({isUp ? "+" : ""}{changePct.toFixed(2)}%)
            </span>
          )}
        </div>
      )}

      {loading && <div style={{ height: 320, display: "flex", alignItems: "center", color: "#555" }}>Chargement...</div>}
      {error   && <ErrorText />}

      {!loading && !error && (
        <ResponsiveContainer width="100%" height={320}>
          <LineChart data={data} margin={{ top: 4, right: 8, bottom: 4, left: 8 }}>
            <CartesianGrid {...CHART_STYLE.grid} />
            <XAxis    dataKey="date" {...CHART_STYLE.xAxis} />
            <YAxis    domain={["auto", "auto"]} {...CHART_STYLE.yAxis} tickFormatter={(v) => `$${v.toLocaleString()}`} width={75} />
            <Tooltip  {...CHART_STYLE.tooltip} itemStyle={{ color: ACCENT_COLOR }}
              formatter={(v: number) => [`$${v.toLocaleString("en-US", { minimumFractionDigits: 2 })}`, "Close"]}
            />
            <Line type="monotone" dataKey="close" stroke={ACCENT_COLOR} strokeWidth={2} dot={false} activeDot={{ r: 4, fill: ACCENT_COLOR }} />
          </LineChart>
        </ResponsiveContainer>
      )}
    </div>
  );
}
