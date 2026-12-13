import { useEffect, useId, useRef, useState } from "react";
import type { FlowPoint } from "../data/mock";

interface Props {
  points: FlowPoint[];
  /** Index where real data ends and projection begins. Omit (or set to
   * points.length) when there is no forecast — real metric-store data never
   * fabricates future months, so the forecast band/legend/divider only render
   * when the caller actually has one. */
  forecastFrom?: number;
  height?: number;
}

function niceMax(raw: number): number {
  if (raw <= 0) return 1;
  const exp = Math.floor(Math.log10(raw));
  const base = 10 ** exp;
  const frac = raw / base;
  const niceFrac = frac <= 1 ? 1 : frac <= 2 ? 2 : frac <= 5 ? 5 : 10;
  return niceFrac * base;
}

// 12-month inflow/outflow, optionally with a dashed forecast tail and
// confidence band. Inflow = emerald, outflow = soft salmon (money-in good /
// money-out), both semantic flows. Crosshair tooltip shows both values.
export default function CashflowChart({ points, forecastFrom, height = 300 }: Props) {
  const wrap = useRef<HTMLDivElement>(null);
  const clip = useId();
  const [w, setW] = useState(760);
  const [hover, setHover] = useState<number | null>(null);

  useEffect(() => {
    if (typeof ResizeObserver === "undefined" || !wrap.current) return;
    const ro = new ResizeObserver((e) => setW(e[0].contentRect.width));
    ro.observe(wrap.current);
    return () => ro.disconnect();
  }, []);

  const n = points.length;
  const effectiveForecastFrom = forecastFrom ?? n;
  const hasForecast = effectiveForecastFrom < n;

  const pad = { t: 14, r: 14, b: 26, l: 44 };
  const iw = Math.max(10, w - pad.l - pad.r);
  const ih = height - pad.t - pad.b;
  const rawMax = Math.max(0, ...points.map((p) => Math.max(p.inflow, p.outflow)));
  const yMax = niceMax(rawMax * 1.15);
  const x = (i: number) => pad.l + (n > 1 ? (i / (n - 1)) * iw : iw / 2);
  const y = (v: number) => pad.t + ih - (v / yMax) * ih;
  const boundary = hasForecast ? effectiveForecastFrom - 1 : n - 1;

  const path = (from: number, to: number, key: "inflow" | "outflow") =>
    points.slice(from, to + 1).map((p, k) =>
      `${k ? "L" : "M"}${x(from + k).toFixed(1)},${y(p[key]).toFixed(1)}`).join(" ");

  // confidence band polygon over the forecast tail (±15%)
  const band = (key: "inflow" | "outflow") => {
    const up = points.slice(boundary).map((p, k) => `${k ? "L" : "M"}${x(boundary + k).toFixed(1)},${y(p[key] * 1.15).toFixed(1)}`).join(" ");
    const dn = points.slice(boundary).map((p, k) => `L${x(boundary + k).toFixed(1)},${y(p[key] * 0.85).toFixed(1)}`).reverse().join(" ");
    return `${up} ${dn} Z`;
  };

  const yticks = [0, yMax / 4, yMax / 2, (yMax * 3) / 4, yMax];

  function onMove(e: React.MouseEvent<SVGSVGElement>) {
    const r = e.currentTarget.getBoundingClientRect();
    const px = ((e.clientX - r.left) / r.width) * w;
    const i = Math.round(((px - pad.l) / iw) * (n - 1));
    setHover(Math.max(0, Math.min(n - 1, i)));
  }

  const legend = [
    { label: "Inflow", color: "var(--accent)", dash: false },
    { label: "Outflow", color: "var(--flow-out)", dash: false },
    ...(hasForecast ? [{ label: "Forecast", color: "var(--text-3)", dash: true }] : []),
  ];

  if (n === 0) {
    return (
      <div style={{ height, display: "grid", placeItems: "center", color: "var(--text-3)", fontSize: "var(--fs-sm)" }}>
        No cashflow data yet
      </div>
    );
  }

  return (
    <div ref={wrap} style={{ position: "relative" }}>
      <div style={{ position: "absolute", top: -34, right: 0, display: "flex", gap: 14 }}>
        {legend.map((l) => (
          <span key={l.label} style={{ display: "flex", alignItems: "center", gap: 6,
            fontSize: "var(--fs-xs)", color: "var(--text-2)" }}>
            <svg width="18" height="8"><line x1="0" y1="4" x2="18" y2="4" stroke={l.color}
              strokeWidth="2" strokeDasharray={l.dash ? "3 2" : undefined} /></svg>
            {l.label}
          </span>
        ))}
      </div>

      <svg width="100%" height={height} viewBox={`0 0 ${w} ${height}`}
        onMouseMove={onMove} onMouseLeave={() => setHover(null)} style={{ display: "block" }}>
        <defs><clipPath id={clip}><rect x={pad.l} y={pad.t} width={iw} height={ih} /></clipPath></defs>

        {yticks.map((v) => (
          <g key={v}>
            <line x1={pad.l} x2={w - pad.r} y1={y(v)} y2={y(v)} stroke="var(--grid)" strokeWidth="1" />
            <text x={pad.l - 8} y={y(v) + 3} textAnchor="end" fontSize="10" fill="var(--text-3)" className="num">₹{v.toFixed(v < 1 ? 1 : 0)}L</text>
          </g>
        ))}

        <g clipPath={`url(#${clip})`}>
          {hasForecast && (
            <>
              <rect x={x(boundary)} y={pad.t} width={x(n - 1) - x(boundary)} height={ih} fill="var(--text)" opacity={0.025} />
              <path d={band("inflow")} fill="var(--accent)" opacity={0.1} />
              <path d={band("outflow")} fill="var(--flow-out)" opacity={0.12} />
            </>
          )}
          <path d={path(0, boundary, "inflow")} fill="none" stroke="var(--accent)" strokeWidth="2" strokeLinejoin="round" />
          <path d={path(0, boundary, "outflow")} fill="none" stroke="var(--flow-out)" strokeWidth="2" strokeLinejoin="round" />
          {hasForecast && (
            <>
              <path d={path(boundary, n - 1, "inflow")} fill="none" stroke="var(--accent)" strokeWidth="2" strokeDasharray="4 3" strokeLinejoin="round" />
              <path d={path(boundary, n - 1, "outflow")} fill="none" stroke="var(--flow-out)" strokeWidth="2" strokeDasharray="4 3" strokeLinejoin="round" />
            </>
          )}
        </g>

        {hasForecast && (
          <line x1={x(boundary)} x2={x(boundary)} y1={pad.t} y2={pad.t + ih} stroke="var(--border-strong)" strokeWidth="1" strokeDasharray="2 3" />
        )}

        {/* x labels — every other month to avoid crowding */}
        {points.map((p, i) => (i % 2 === 0 || i === n - 1) && (
          <text key={i} x={x(i)} y={height - 8} textAnchor="middle" fontSize="10" fill="var(--text-3)">{p.month}</text>
        ))}

        {hover != null && (
          <g>
            <line x1={x(hover)} x2={x(hover)} y1={pad.t} y2={pad.t + ih} stroke="var(--accent-ring)" strokeWidth="1" />
            <circle cx={x(hover)} cy={y(points[hover].inflow)} r="4" fill="var(--surface)" stroke="var(--accent)" strokeWidth="2" />
            <circle cx={x(hover)} cy={y(points[hover].outflow)} r="4" fill="var(--surface)" stroke="var(--flow-out)" strokeWidth="2" />
          </g>
        )}
      </svg>

      {hover != null && (
        <div className="num" style={{
          position: "absolute", top: 6, pointerEvents: "none",
          left: `clamp(8px, ${(x(hover) / w) * 100}%, calc(100% - 150px))`,
          background: "var(--surface)", border: "1px solid var(--border-strong)",
          borderRadius: "var(--radius-sm)", padding: "7px 10px", fontSize: "var(--fs-xs)",
          boxShadow: "var(--shadow)", minWidth: 128,
        }}>
          <div style={{ color: "var(--text-3)", marginBottom: 4 }}>
            {points[hover].month}{hover >= effectiveForecastFrom ? " · forecast" : ""}
          </div>
          <div style={{ display: "flex", justifyContent: "space-between", gap: 12 }}>
            <span style={{ color: "var(--accent)" }}>Inflow</span><span>₹{points[hover].inflow.toFixed(1)}L</span>
          </div>
          <div style={{ display: "flex", justifyContent: "space-between", gap: 12 }}>
            <span style={{ color: "var(--flow-out)" }}>Outflow</span><span>₹{points[hover].outflow.toFixed(1)}L</span>
          </div>
        </div>
      )}
    </div>
  );
}
