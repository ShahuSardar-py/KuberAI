import type { ReactNode } from "react";

interface Props { title: string; sub?: string; actions?: ReactNode; children: ReactNode; span?: number; }

// Dense panel: hairline border, flat surface, tight header. No shadow in dark.
export default function Panel({ title, sub, actions, children, span = 1 }: Props) {
  return (
    <section style={{
      gridColumn: `span ${span}`, background: "var(--surface)",
      border: "1px solid var(--border)", borderRadius: "var(--radius)",
      boxShadow: "var(--shadow)", display: "flex", flexDirection: "column", minWidth: 0,
    }}>
      <header style={{
        display: "flex", alignItems: "baseline", justifyContent: "space-between",
        gap: "var(--sp-2)", padding: "var(--sp-3) var(--sp-4)",
        borderBottom: "1px solid var(--border)",
      }}>
        <div style={{ display: "flex", alignItems: "baseline", gap: "var(--sp-2)", minWidth: 0 }}>
          <h3 style={{ fontSize: "var(--fs-sm)", letterSpacing: "0.04em", textTransform: "uppercase",
            color: "var(--text-2)", whiteSpace: "nowrap" }}>{title}</h3>
          {sub && <span className="num" style={{ fontSize: "var(--fs-xs)", color: "var(--text-3)" }}>{sub}</span>}
        </div>
        {actions}
      </header>
      <div style={{ padding: "var(--sp-4)", flex: 1, minWidth: 0 }}>{children}</div>
    </section>
  );
}
