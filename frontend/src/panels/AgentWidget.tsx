import { useState } from "react";
import Panel from "../components/Panel";
import PanelChart from "../charts/PanelChart";
import { moneyCompact } from "../lib/format";
import { type DashboardWidget, type PanelData, type PanelSpec, dismissDashboardWidget } from "../lib/api";

/** One pinned or agent-added widget. An unrecognized `source` still shows the card
 * (title + reason), just without a chart, rather than disappearing. */
export default function AgentWidget({ widget, onDismissed }: {
  widget: DashboardWidget; onDismissed: (id: string) => void;
}) {
  const [busy, setBusy] = useState(false);

  const dismiss = async () => {
    setBusy(true);
    try {
      await dismissDashboardWidget(widget.id);
      onDismissed(widget.id);
    } catch {
      setBusy(false);
    }
  };

  const months = widget.source === "category_spend_trend" && "months" in widget.data
    ? widget.data.months
    : null;
  const max = months ? Math.max(1, ...months.map((m) => m.amount)) : 1;

  return (
    <Panel
      title={widget.title}
      badge={widget.source === "panel" ? "Spun by you" : "Added by agent"}
      actions={
        <button onClick={dismiss} disabled={busy} className="mono" style={{
          fontSize: "var(--fs-xs)", color: "var(--text-3)", background: "transparent",
          border: "1px solid var(--border)", borderRadius: 4, padding: "4px 9px", cursor: "pointer",
        }}>{busy ? "…" : "Dismiss"}</button>
      }
    >
      {widget.source === "panel" && "points" in widget.data && (
        <div style={{ marginBottom: 10 }}>
          <PanelChart chart={(widget.params as PanelSpec).chart} data={widget.data as PanelData} />
        </div>
      )}
      {months && (
        <div style={{ display: "flex", alignItems: "flex-end", gap: 6, height: 90, marginBottom: 10 }}>
          {months.map((m) => (
            <div key={m.month} style={{ flex: 1, display: "flex", flexDirection: "column", alignItems: "center", gap: 4 }}>
              <div className="num" style={{ fontSize: "var(--fs-micro)", color: "var(--text-3)" }}>
                {m.amount ? moneyCompact(m.amount) : ""}
              </div>
              <div style={{
                width: "100%", borderRadius: 2, background: "var(--accent)",
                height: `${Math.max(2, (m.amount / max) * 64)}px`,
                opacity: m.amount ? 1 : 0.15,
              }} />
              <div className="num" style={{ fontSize: "var(--fs-micro)", color: "var(--text-3)" }}>
                {m.month.slice(5)}
              </div>
            </div>
          ))}
        </div>
      )}
      <div style={{ fontSize: "var(--fs-xs)", color: "var(--text-3)", lineHeight: 1.5 }}>{widget.reason}</div>
    </Panel>
  );
}
