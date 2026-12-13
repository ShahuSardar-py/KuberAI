import { arrow, dirOf, pct } from "../lib/format";

interface Props {
  label: string;
  value: string;
  deltaPct?: number;
  /** For spend/burn, a rise is bad — flip which direction reads as positive. */
  invert?: boolean;
  hint?: string;
}

export default function KpiTile({ label, value, deltaPct, invert, hint }: Props) {
  const dir = deltaPct == null ? "flat" : dirOf(deltaPct);
  const good = deltaPct == null ? false : invert ? deltaPct < 0 : deltaPct > 0;
  const cls = deltaPct == null || deltaPct === 0 ? "" : good ? "val-pos" : "val-neg";

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 2, padding: "var(--sp-2) 0" }}>
      <div style={{ fontSize: "var(--fs-xs)", color: "var(--text-3)", textTransform: "uppercase",
        letterSpacing: "0.04em" }}>{label}</div>
      <div className="num" style={{ fontSize: "var(--fs-xl)", fontWeight: 600, color: "var(--text)" }}>{value}</div>
      <div style={{ display: "flex", alignItems: "center", gap: 6, fontSize: "var(--fs-xs)" }}>
        {deltaPct != null && deltaPct !== 0 && (
          <span className={`num ${cls}`}>{arrow[dir]} {pct(Math.abs(deltaPct))}</span>
        )}
        {hint && <span style={{ color: "var(--text-3)" }}>{hint}</span>}
      </div>
    </div>
  );
}
