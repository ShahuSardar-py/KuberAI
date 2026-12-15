import { useSettings } from "../lib/useSettings";
import type { View } from "../App";
import kuberIcon from "../theme/kuberai-icon.png";

interface NavItem { label: string; icon: string; view?: View; }
const NAV: NavItem[] = [
  { label: "Home", icon: "⌂", view: "home" },
  { label: "Cashflow", icon: "≈" },
  { label: "Spend", icon: "◧" },
  { label: "Receivables", icon: "⊘", view: "receivables" },
  { label: "Ingestion", icon: "⇪", view: "ingestion" },
  { label: "Records", icon: "▤", view: "records" },
  { label: "Alerts", icon: "◔", view: "alerts" },
  { label: "Reports", icon: "▦" },
  { label: "Settings", icon: "⚙", view: "settings" },
];

export default function Sidebar({ view, onNavigate, alertCount }: {
  view: View; onNavigate: (v: View) => void; alertCount: number;
}) {
  const { settings } = useSettings();
  return (
    <aside style={{
      width: 208, flexShrink: 0, display: "flex", flexDirection: "column",
      background: "var(--surface)", borderRight: "1px solid var(--border)",
    }}>
      <div style={{ display: "flex", alignItems: "center", gap: 9, height: 56, padding: "0 18px" }}>
        <div style={{ width: 32, height: 32, borderRadius: "var(--radius-sm)", background: "#F9F8F4",
          overflow: "hidden", display: "grid", placeItems: "center", flexShrink: 0 }}>
          <img src={kuberIcon} alt="" style={{ width: "100%", height: "100%", objectFit: "cover" }} />
        </div>
        <span style={{ fontWeight: 700, letterSpacing: "-0.01em", fontSize: "var(--fs-lg)" }}>KuberAI</span>
      </div>

      <nav style={{ padding: "6px 10px", display: "flex", flexDirection: "column", gap: 2 }}>
        {NAV.map((n) => {
          const active = n.view === view;
          const clickable = !!n.view;
          return (
            <button key={n.label} disabled={!clickable} onClick={() => n.view && onNavigate(n.view)} style={{
              display: "flex", alignItems: "center", gap: 11, padding: "8px 10px",
              borderRadius: "var(--radius-sm)", border: "none", textAlign: "left",
              background: active ? "var(--accent-weak)" : "transparent",
              color: active ? "var(--accent-hover)" : clickable ? "var(--text-2)" : "var(--text-3)",
              fontSize: "var(--fs-md)", fontWeight: active ? 600 : 500, position: "relative",
              opacity: clickable ? 1 : 0.55, cursor: clickable ? "pointer" : "default",
            }}
              onMouseEnter={(e) => { if (!active && clickable) e.currentTarget.style.background = "var(--surface-2)"; }}
              onMouseLeave={(e) => { if (!active) e.currentTarget.style.background = "transparent"; }}>
              <span style={{ width: 16, textAlign: "center", fontSize: 15, opacity: 0.9 }}>{n.icon}</span>
              {n.label}
              {n.view === "alerts" && alertCount > 0 && (
                <span className="mono" style={{ marginLeft: "auto", fontSize: "var(--fs-micro)",
                  minWidth: 16, height: 16, padding: "0 4px", borderRadius: 8, background: "var(--accent)",
                  color: "var(--on-accent)", display: "grid", placeItems: "center" }}>{alertCount}</span>
              )}
            </button>
          );
        })}
      </nav>

      <div style={{ marginTop: "auto", padding: 12, borderTop: "1px solid var(--border)" }}>
        <button onClick={() => onNavigate("settings")} style={{
          display: "flex", alignItems: "center", gap: 10, width: "100%", padding: "8px 10px",
          borderRadius: "var(--radius-sm)", border: "none", background: "transparent",
          color: "var(--text)", fontSize: "var(--fs-md)", cursor: "pointer",
        }}
          onMouseEnter={(e) => (e.currentTarget.style.background = "var(--surface-2)")}
          onMouseLeave={(e) => (e.currentTarget.style.background = "transparent")}>
          <span style={{ width: 24, height: 24, borderRadius: 6, background: "var(--surface-sunken)",
            display: "grid", placeItems: "center", fontSize: 12 }}>🏢</span>
          <span style={{ fontWeight: 600 }}>{settings.business_name}</span>
          <span style={{ marginLeft: "auto", color: "var(--text-3)" }}>▾</span>
        </button>
      </div>
    </aside>
  );
}
