export interface Kpi { label: string; value: string; sub: string; note?: string; tone?: "pos" | "neg"; link?: string; }

export default function KpiCard({ k }: { k: Kpi }) {
  const toneColor = k.tone === "neg" ? "var(--neg)" : "var(--accent)";
  return (
    <div style={{
      background: "var(--surface)", border: "1px solid var(--border)",
      borderRadius: "var(--radius)", padding: "16px 18px", boxShadow: "var(--shadow)",
      display: "flex", flexDirection: "column", gap: 7,
    }}>
      <div style={{ fontSize: "var(--fs-md)", color: "var(--text-2)" }}>{k.label}</div>
      <div className="num" style={{ fontSize: "var(--fs-hero)", fontWeight: 600, lineHeight: 1.1, whiteSpace: "nowrap",
        color: k.tone === "neg" ? "var(--neg)" : "var(--text)" }}>{k.value}</div>
      {k.link ? (
        <a style={{ fontSize: "var(--fs-sm)", color: toneColor, cursor: "pointer", width: "fit-content" }}>{k.sub}</a>
      ) : (
        <div className="num" style={{ fontSize: "var(--fs-sm)", color: toneColor }}>{k.sub}</div>
      )}
      {k.note && <div className="num" style={{ fontSize: "var(--fs-xs)", color: "var(--text-3)" }}>{k.note}</div>}
    </div>
  );
}
