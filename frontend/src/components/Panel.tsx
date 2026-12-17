import type { ReactNode } from "react";

interface Props { title: string; actions?: ReactNode; badge?: string; glow?: boolean; children: ReactNode; }

// Marks a special (AI) feature. Same logo-orange glow as the command bar, so the two read as one family.
const GLOW_BORDER = "rgba(232, 140, 50, 0.55)";
const GLOW_SHADOW = "0 0 14px rgba(232, 140, 50, 0.28), 0 0 4px rgba(232, 140, 50, 0.18)";

// Card panel: hairline border, soft radius, roomy padding. Header title reads
// as a normal heading (not a tiny uppercase label), matching the dashboard spec.
export default function Panel({ title, actions, badge, glow, children }: Props) {
  return (
    <section style={{
      background: "var(--surface)", border: `1px solid ${glow ? GLOW_BORDER : "var(--border)"}`,
      borderRadius: "var(--radius)", boxShadow: glow ? GLOW_SHADOW : "var(--shadow)",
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
