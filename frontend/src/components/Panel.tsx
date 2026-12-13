import type { ReactNode } from "react";

interface Props { title: string; actions?: ReactNode; badge?: string; children: ReactNode; }

// Card panel: hairline border, soft radius, roomy padding. Header title reads
// as a normal heading (not a tiny uppercase label), matching the dashboard spec.
export default function Panel({ title, actions, badge, children }: Props) {
  return (
    <section style={{
      background: "var(--surface)", border: "1px solid var(--border)",
      borderRadius: "var(--radius)", boxShadow: "var(--shadow)",
      display: "flex", flexDirection: "column", minWidth: 0,
    }}>
      <header style={{
        display: "flex", alignItems: "center", justifyContent: "space-between",
        gap: "var(--sp-3)", padding: "16px 20px",
      }}>
        <h3 style={{ fontSize: "var(--fs-lg)", fontWeight: 600, color: "var(--text)",
          whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>{title}</h3>
        {badge && (
          <span className="mono" style={{ fontSize: "var(--fs-xs)", color: "var(--accent-hover)",
            background: "var(--accent-weak)", borderRadius: 20, padding: "3px 9px", whiteSpace: "nowrap" }}>{badge}</span>
        )}
        {actions}
      </header>
      <div style={{ padding: "0 20px 20px", flex: 1, minWidth: 0 }}>{children}</div>
    </section>
  );
}
