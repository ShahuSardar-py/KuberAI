import { useTheme } from "../theme/ThemeProvider";
import { company } from "../data/mock";

export default function TopBar({ onOpenCmd }: { onOpenCmd: () => void }) {
  const { theme, toggle } = useTheme();
  return (
    <header style={{
      display: "flex", alignItems: "center", gap: "var(--sp-4)", height: 56,
      padding: "0 20px", background: "var(--surface)", borderBottom: "1px solid var(--border)",
    }}>
      <div style={{ flex: 1 }} />
      {/* command-bar trigger — centered, with a subtle logo-orange glow */}
      <button onClick={onOpenCmd} style={{
        display: "flex", alignItems: "center", gap: 10, width: "100%", maxWidth: 620, height: 38,
        padding: "0 14px", background: "var(--surface-2)", border: "1px solid var(--border-strong)",
        borderRadius: "var(--radius-sm)", color: "var(--text-3)", fontSize: "var(--fs-md)",
        textAlign: "left",
        boxShadow: "0 0 12px rgba(232, 140, 50, 0.25), 0 0 4px rgba(232, 140, 50, 0.15)",
      }}>
        <span style={{ fontSize: 15 }}>⌕</span>
        <span className="mono" style={{ flex: 1, overflow: "hidden", textOverflow: "ellipsis",
          whiteSpace: "nowrap" }}>
          Type a command or ask: SPEND Q3, RUNWAY, why did cloud costs rise?
        </span>
        <span className="kbd">Ctrl+K</span>
      </button>
      <div style={{ flex: 1 }} />

      <div style={{ display: "flex", alignItems: "center", gap: "var(--sp-3)" }}>
        <button className="mono" style={{ height: 32, padding: "0 10px", background: "transparent",
          border: "1px solid var(--border-strong)", borderRadius: "var(--radius-sm)",
          color: "var(--text-2)", fontSize: "var(--fs-sm)" }}>INR ₹</button>

        <button onClick={toggle} aria-label="Toggle terminal mode" title="Toggle terminal mode" style={{
          height: 32, width: 32, display: "grid", placeItems: "center", background: "transparent",
          border: "1px solid var(--border-strong)", borderRadius: "var(--radius-sm)",
          color: "var(--text-2)", fontSize: 14 }}>
          {theme === "light" ? "◐" : "◑"}
        </button>

        <button aria-label="Notifications" style={{ height: 32, width: 32, display: "grid",
          placeItems: "center", background: "transparent", border: "none", color: "var(--text-2)",
          fontSize: 16, position: "relative" }}>
          ◔
          <span style={{ position: "absolute", top: 5, right: 6, width: 6, height: 6, borderRadius: 3,
            background: "var(--neg)" }} />
        </button>

        <div style={{ width: 30, height: 30, borderRadius: "50%", background: "var(--text)",
          color: "var(--surface)", display: "grid", placeItems: "center", fontSize: "var(--fs-xs)",
          fontWeight: 700 }}>{company.user}</div>
      </div>
    </header>
  );
}
