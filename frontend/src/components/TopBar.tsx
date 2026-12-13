import { useTheme } from "../theme/ThemeProvider";
import { company } from "../data/mock";

export default function TopBar({ onOpenCmd }: { onOpenCmd: () => void }) {
  const { theme, toggle } = useTheme();
  return (
    <header style={{
      display: "flex", alignItems: "center", gap: "var(--sp-4)",
      padding: "0 var(--sp-4)", height: 48, background: "var(--surface)",
    }}>
      <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
        <div style={{ width: 10, height: 10, borderRadius: 2, background: "var(--accent)" }} />
        <span style={{ fontWeight: 700, letterSpacing: "-0.01em" }}>KuberAI</span>
        <span className="mono" style={{ fontSize: "var(--fs-xs)", color: "var(--text-3)",
          border: "1px solid var(--border)", borderRadius: 3, padding: "0 5px" }}>TERMINAL</span>
      </div>

      <div style={{ marginLeft: "auto", display: "flex", alignItems: "center", gap: "var(--sp-3)" }}>
        <div className="num" style={{ fontSize: "var(--fs-xs)", color: "var(--text-3)" }}>
          {company.name} · {company.period}
        </div>

        {/* command-bar trigger */}
        <button onClick={onOpenCmd} style={{
          display: "flex", alignItems: "center", gap: 8, height: 30, padding: "0 10px",
          background: "var(--surface-2)", border: "1px solid var(--border-strong)",
          borderRadius: "var(--radius)", color: "var(--text-2)", fontSize: "var(--fs-sm)",
        }}>
          Ask the agent… <span className="kbd">⌘K</span>
        </button>

        <button onClick={toggle} aria-label="Toggle theme" title="Toggle terminal mode" style={{
          height: 30, width: 30, display: "grid", placeItems: "center",
          background: "transparent", border: "1px solid var(--border-strong)",
          borderRadius: "var(--radius)", color: "var(--text-2)", fontSize: 14,
        }}>
          {theme === "light" ? "◐" : "◑"}
        </button>
      </div>
    </header>
  );
}
