import { useState } from "react";
import { money, moneyCompact, pct } from "../lib/format";
import type { PanelChartType, PanelData } from "../lib/api";

// Series colors come from the categorical palette only (see tokens.css).
const SLICE = ["var(--cat-1)", "var(--cat-2)", "var(--cat-3)", "var(--cat-4)", "var(--cat-5)"];
const muted = { fontSize: "var(--fs-xs)", color: "var(--text-3)" } as const;
const cell = { padding: "5px 0", borderBottom: "1px solid var(--border)", fontSize: "var(--fs-sm)" } as const;

export default function PanelChart({ chart, data }: { chart: PanelChartType; data: PanelData }) {
  const [hover, setHover] = useState<number | null>(null);
  const full = (v: number) => (data.unit === "count" ? String(v) : money(v));
  const short = (v: number) => (data.unit === "count" ? String(v) : moneyCompact(v));
  const points = data.points;

  if (chart === "kpi") {
    return <div className="num" style={{ fontSize: "var(--fs-hero)", fontWeight: 600 }}>{full(data.total)}</div>;
  }
  if (!points.length) return <div style={muted}>No matching records.</div>;

  const max = Math.max(1, ...points.map((p) => p.value));

  if (chart === "table") {
    return (
      <div style={{ maxHeight: 220, overflowY: "auto" }}>
        <table style={{ width: "100%", borderCollapse: "collapse" }}>
          <tbody>
            {points.map((p) => (
              <tr key={p.label}>
                <td style={cell}>{p.label}</td>
                <td className="num" style={{ ...cell, textAlign: "right" }}>{full(p.value)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    );
  }

  if (chart === "bar") {
    return (
      <div style={{ display: "flex", flexDirection: "column", gap: 7 }}>
        {points.map((p, i) => (
          <div key={p.label} title={`${p.label}: ${full(p.value)}`}
            onMouseEnter={() => setHover(i)} onMouseLeave={() => setHover(null)}>
            <div style={{ display: "flex", justifyContent: "space-between", gap: 8, fontSize: "var(--fs-xs)" }}>
              <span style={{ color: "var(--text-2)", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{p.label}</span>
              <span className="num">{hover === i ? full(p.value) : short(p.value)}</span>
            </div>
            <div style={{ height: 6, marginTop: 2, borderRadius: "0 4px 4px 0", background: "var(--cat-1)",
              width: `${Math.max(1, (p.value / max) * 100)}%`, opacity: hover === null || hover === i ? 1 : 0.4 }} />
          </div>
        ))}
      </div>
    );
  }

  if (chart === "line") {
    const W = 300, H = 110, pad = 6;
    const x = (i: number) => (points.length === 1 ? W / 2 : pad + (i * (W - 2 * pad)) / (points.length - 1));
    const y = (v: number) => H - pad - (v / max) * (H - 2 * pad);
    const at = hover ?? points.length - 1;
    return (
      <div onMouseLeave={() => setHover(null)}>
        <div className="num" style={muted}>{points[at].label} · {full(points[at].value)}</div>
        <svg viewBox={`0 0 ${W} ${H}`} style={{ width: "100%", display: "block" }} role="img" aria-label="Line chart">
          <line x1={0} x2={W} y1={H - pad} y2={H - pad} stroke="var(--grid)" />
          <polyline fill="none" stroke="var(--cat-1)" strokeWidth={2}
            points={points.map((p, i) => `${x(i)},${y(p.value)}`).join(" ")} />
          {points.map((p, i) => (
            <g key={p.label} onMouseEnter={() => setHover(i)}>
              <rect x={x(i) - W / points.length / 2} y={0} width={W / points.length} height={H} fill="transparent" />
              <circle cx={x(i)} cy={y(p.value)} r={at === i ? 4.5 : 3} fill="var(--cat-1)" stroke="var(--surface)" strokeWidth={1.5} />
            </g>
          ))}
        </svg>
        <div className="num" style={{ ...muted, display: "flex", justifyContent: "space-between" }}>
          <span>{points[0].label}</span><span>{points[points.length - 1].label}</span>
        </div>
      </div>
    );
  }

  // pie, drawn as a donut with a legend that names and values every slice
  const sum = points.reduce((s, p) => s + p.value, 0) || 1;
  const color = (i: number) => SLICE[i] ?? "var(--text-3)"; // the sixth slice is "Other"
  const R = 40, C = 2 * Math.PI * R;
  let before = 0;
  return (
    <div style={{ display: "flex", gap: 14, alignItems: "center", flexWrap: "wrap" }}
      onMouseLeave={() => setHover(null)}>
      <svg viewBox="0 0 100 100" width={116} height={116} role="img" aria-label="Pie chart">
        {points.map((p, i) => {
          const length = (p.value / sum) * C;
          const offset = -before;
          before += length;
          return (
            <circle key={p.label} cx={50} cy={50} r={R} fill="none" stroke={color(i)}
              strokeWidth={hover === i ? 19 : 16} opacity={hover === null || hover === i ? 1 : 0.4}
              strokeDasharray={`${Math.max(0, length - 1.5)} ${C}`} strokeDashoffset={offset}
              transform="rotate(-90 50 50)" onMouseEnter={() => setHover(i)}>
              <title>{`${p.label}: ${full(p.value)}`}</title>
            </circle>
          );
        })}
      </svg>
      <div style={{ flex: 1, minWidth: 130, display: "flex", flexDirection: "column", gap: 4 }}>
        {points.map((p, i) => (
          <div key={p.label} onMouseEnter={() => setHover(i)} style={{ display: "flex", gap: 6,
            alignItems: "center", fontSize: "var(--fs-xs)", opacity: hover === null || hover === i ? 1 : 0.4 }}>
            <span style={{ width: 8, height: 8, borderRadius: 2, flex: "none", background: color(i) }} />
            <span style={{ flex: 1, color: "var(--text-2)", overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{p.label}</span>
            <span className="num">{hover === i ? full(p.value) : pct((p.value / sum) * 100)}</span>
          </div>
        ))}
      </div>
    </div>
  );
}
