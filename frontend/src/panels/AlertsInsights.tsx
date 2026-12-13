import { alerts } from "../data/mock";

export default function AlertsInsights() {
  return (
    <div style={{ display: "flex", flexDirection: "column" }}>
      {alerts.map((a, i) => (
        <div key={i} style={{ padding: "12px 0", borderTop: i ? "1px solid var(--border)" : "none" }}>
          <div style={{ display: "flex", alignItems: "baseline", gap: 8, marginBottom: 4 }}>
            <span style={{ fontSize: "var(--fs-md)", fontWeight: 600, color: "var(--text)" }}>{a.title}</span>
            {a.delta && <span className="num" style={{ fontSize: "var(--fs-sm)", color: "var(--neg)" }}>{a.delta}</span>}
          </div>
          <div style={{ fontSize: "var(--fs-sm)", color: "var(--text-2)", lineHeight: 1.5 }}>{a.body}</div>
          {a.action && (
            <a style={{ fontSize: "var(--fs-sm)", color: "var(--accent)", cursor: "pointer",
              display: "inline-block", marginTop: 6 }}>{a.action}</a>
          )}
        </div>
      ))}
    </div>
  );
}
