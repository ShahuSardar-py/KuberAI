import { useTheme } from "../theme/ThemeProvider";
import { company } from "../data/mock";
import { useSettings } from "../lib/useSettings";
import { CURRENCY_SYMBOLS, type Currency } from "../lib/api";

export default function TopBar({ onOpenCmd, alertCount, onOpenAlerts }: {
  onOpenCmd?: () => void; alertCount: number; onOpenAlerts: () => void;
}) {
  const { theme, toggle } = useTheme();
  const { settings } = useSettings();
  const ccy = settings.base_currency as Currency;
  return (
    <header style={{
      display: "flex", alignItems: "center", gap: "var(--sp-4)", height: 56,
      padding: "0 20px", background: "var(--surface)", borderBottom: "1px solid var(--border)",
    }}>
      <div style={{ flex: 1 }} />

      {onOpenCmd ? (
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
      ) : (
        <div style={{ flex: 1 }} />
      )}

      <div style={{ flex: 1 }} />

      <div style={{ display: "flex", alignItems: "center", gap: "var(--sp-3)" }}>
        <button className="mono" style={{ height: 32, padding: "0 10px", background: "transparent",
          border: "1px solid var(--border-strong)", borderRadius: "var(--radius-sm)",
          color: "var(--text-2)", fontSize: "var(--fs-sm)" }}
          title="Base currency. Change it in Settings → Business.">{ccy} {CURRENCY_SYMBOLS[ccy] ?? ""}</button>

        <button onClick={toggle} aria-label="Toggle terminal mode" title="Toggle terminal mode" style={{
          height: 32, width: 32, display: "grid", placeItems: "center", background: "transparent",
          border: "1px solid var(--border-strong)", borderRadius: "var(--radius-sm)",
          color: "var(--text-2)", fontSize: 14 }}>
          {theme === "light" ? "◐" : "◑"}
        </button>

        <button aria-label="Alerts" title={alertCount ? `${alertCount} open alert${alertCount > 1 ? "s" : ""}` : "No open alerts"}
          onClick={onOpenAlerts} style={{ height: 32, width: 32, display: "grid",
          placeItems: "center", background: "transparent", border: "none", color: "var(--text-2)",
          fontSize: 16, position: "relative" }}>
          ◔
          {alertCount > 0 && (
            <span style={{ position: "absolute", top: 5, right: 6, width: 6, height: 6, borderRadius: 3,
              background: "var(--neg)" }} />
          )}
        </button>

        <div style={{ width: 30, height: 30, borderRadius: "50%", background: "var(--text)",
          color: "var(--surface)", display: "grid", placeItems: "center", fontSize: "var(--fs-xs)",
          fontWeight: 700 }}>{company.user}</div>
      </div>
    </header>
  );
}
