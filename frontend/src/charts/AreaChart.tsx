import { useEffect, useId, useRef, useState } from "react";
import type { Point } from "../data/mock";
import { moneyCompact, money } from "../lib/format";

interface Props { data: Point[]; height?: number; }

// Single-series cash balance over time. Flat fill (no gradient), 2px line,
// hairline grid, crosshair + tooltip on hover. Accent is chrome, so the line
// uses the neutral --text, not a semantic or accent color.
export default function AreaChart({ data, height = 180 }: Props) {
  const wrap = useRef<HTMLDivElement>(null);
  const clip = useId();
  const [hover, setHover] = useState<number | null>(null);
  const [w, setW] = useState(600);

  useEffect(() => {
    if (typeof ResizeObserver === "undefined" || !wrap.current) return;
    const ro = new ResizeObserver((e) => setW(e[0].contentRect.width));
    ro.observe(wrap.current);
    return () => ro.disconnect();
  }, []);

  const pad = { t: 10, r: 8, b: 20, l: 46 };
  const iw = Math.max(10, w - pad.l - pad.r);
  const ih = height - pad.t - pad.b;
  const xs = data.map((_, i) => pad.l + (i / (data.length - 1)) * iw);
  const min = Math.min(...data.map((d) => d.v));
  const max = Math.max(...data.map((d) => d.v));
  const span = max - min || 1;
  const y = (v: number) => pad.t + ih - ((v - min) / span) * ih;

  const line = data.map((d, i) => `${i ? "L" : "M"}${xs[i].toFixed(1)},${y(d.v).toFixed(1)}`).join(" ");
  const area = `${line} L${xs[xs.length - 1].toFixed(1)},${pad.t + ih} L${xs[0].toFixed(1)},${pad.t + ih} Z`;
  const ticks = [max, min + span / 2, min];

  function onMove(e: React.MouseEvent<SVGSVGElement>) {
    const rect = e.currentTarget.getBoundingClientRect();
    const x = ((e.clientX - rect.left) / rect.width) * w;
    const i = Math.round(((x - pad.l) / iw) * (data.length - 1));
    setHover(Math.max(0, Math.min(data.length - 1, i)));
  }

  return (
    <div ref={wrap} style={{ position: "relative" }}>
      <svg
        width="100%" height={height} viewBox={`0 0 ${w} ${height}`}
        onMouseMove={onMove} onMouseLeave={() => setHover(null)}
        style={{ display: "block" }}
      >
        <defs>
          <clipPath id={clip}><rect x={pad.l} y={pad.t} width={iw} height={ih} /></clipPath>
        </defs>
        {ticks.map((v, i) => (
          <g key={i}>
            <line x1={pad.l} x2={w - pad.r} y1={y(v)} y2={y(v)} stroke="var(--grid)" strokeWidth="1" />
            <text x={pad.l - 8} y={y(v) + 3} textAnchor="end"
              fontSize="10" fill="var(--text-3)" className="num">{moneyCompact(v)}</text>
          </g>
        ))}
        <g clipPath={`url(#${clip})`}>
          <path d={area} fill="var(--text)" opacity={0.06} />
          <path d={line} fill="none" stroke="var(--text)" strokeWidth="2"
            strokeLinejoin="round" strokeLinecap="round" opacity={0.85} />
        </g>
        {hover != null && (
          <g>
            <line x1={xs[hover]} x2={xs[hover]} y1={pad.t} y2={pad.t + ih}
              stroke="var(--accent)" strokeWidth="1" strokeDasharray="3 3" />
            <circle cx={xs[hover]} cy={y(data[hover].v)} r="4"
              fill="var(--surface)" stroke="var(--accent)" strokeWidth="2" />
          </g>
        )}
      </svg>
      {hover != null && (
        <div className="num" style={{
          position: "absolute", top: 4,
          left: Math.min(Math.max(xs[hover] / w * 100, 8), 70) + "%",
          transform: "translateX(-50%)", pointerEvents: "none",
          background: "var(--surface-2)", border: "1px solid var(--border-strong)",
          borderRadius: "var(--radius)", padding: "4px 8px", fontSize: "var(--fs-xs)",
          whiteSpace: "nowrap", boxShadow: "var(--shadow)",
        }}>
          <div style={{ color: "var(--text-3)" }}>{data[hover].t}</div>
          <div style={{ color: "var(--text)", fontWeight: 600 }}>{money(data[hover].v)}</div>
        </div>
      )}
    </div>
  );
}
