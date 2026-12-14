import { useState, type FormEvent } from "react";
import PanelChart from "../charts/PanelChart";
import { pinPanel, previewPanel, spinPanel, type DashboardWidget, type PanelChartType, type SpinResult } from "../lib/api";

const EXAMPLES = [
  "Pie chart of all clients by revenue",
  "Monthly spend this year",
  "Unpaid amount by client",
];

const button = {
  height: 32, padding: "0 14px", borderRadius: "var(--radius-sm)", fontSize: "var(--fs-md)",
  cursor: "pointer", whiteSpace: "nowrap",
} as const;
const primary = { ...button, background: "var(--accent)", color: "var(--on-accent)", border: "none", fontWeight: 600 } as const;

/** Type a graph, look at it, then "Spin on dashboard" to keep it. */
export default function PanelSpinner({ onPinned }: { onPinned: (widgets: DashboardWidget[]) => void }) {
  const [text, setText] = useState("");
  const [result, setResult] = useState<SpinResult | null>(null);
  const [busy, setBusy] = useState(false);
  const [pinned, setPinned] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const spin = async (request: string) => {
    if (!request.trim() || busy) return;
    setBusy(true);
    setError(null);
    try {
      const next = await spinPanel(request.trim(), result?.spec ?? null);
      // A request that can't be built leaves the current graph in place.
      if (next.spec) { setResult(next); setPinned(false); setText(""); }
      else setError(next.message);
    } catch (e) {
      setError(String(e));
    } finally {
      setBusy(false);
    }
  };

  const submit = (e: FormEvent) => { e.preventDefault(); spin(text); };

  const pin = async () => {
    if (!result?.spec) return;
    try {
      onPinned(await pinPanel(result.spec));
      setPinned(true);
    } catch (e) {
      setError(String(e));
    }
  };

  const spec = result?.spec;
  const views: PanelChartType[] = !spec || spec.group_by === "none" ? []
    : spec.group_by === "month" ? ["line", "bar", "table"] : ["bar", "pie", "table"];

  // Each chart type holds a different number of points, so the data is refetched.
  const show = async (chart: PanelChartType) => {
    if (!result?.spec) return;
    try {
      setResult(await previewPanel({ ...result.spec, chart }));
      setPinned(false);
    } catch (e) {
      setError(String(e));
    }
  };

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 10, height: "100%" }}>
      <form onSubmit={submit} style={{ display: "flex", gap: 8 }}>
        <input value={text} onChange={(e) => setText(e.target.value)} maxLength={500}
          placeholder={spec ? "Change it, or ask for another…" : "Describe the graph you need…"}
          style={{ flex: 1, minWidth: 0, height: 32, padding: "0 10px", background: "var(--surface-2)",
            color: "var(--text)", border: "1px solid var(--border-strong)", borderRadius: "var(--radius-sm)",
            fontSize: "var(--fs-sm)" }} />
        <button type="submit" disabled={busy || !text.trim()} style={{ ...primary, opacity: busy || !text.trim() ? 0.5 : 1 }}>
          {busy ? "Spinning…" : "Spin"}
        </button>
      </form>

      {error && <div style={{ fontSize: "var(--fs-xs)", color: "var(--warn)" }}>{error}</div>}

      {!spec && !busy && EXAMPLES.map((x) => (
        <button key={x} onClick={() => spin(x)} style={{ textAlign: "left", background: "transparent",
          border: "none", padding: "2px 0", color: "var(--text-2)", fontSize: "var(--fs-sm)", cursor: "pointer" }}>
          › {x}
        </button>
      ))}

      {spec && result?.data && (
        <>
          <div style={{ fontSize: "var(--fs-md)", fontWeight: 600 }}>{spec.title}</div>
          <PanelChart chart={spec.chart} data={result.data} />
          <div style={{ fontSize: "var(--fs-micro)", color: "var(--text-3)" }}>{result.message}</div>
          <div style={{ display: "flex", gap: 6, alignItems: "center", flexWrap: "wrap", marginTop: "auto" }}>
            {views.map((v) => (
              <button key={v} onClick={() => show(v)} className="mono" style={{ ...button, height: 26, padding: "0 8px",
                fontSize: "var(--fs-xs)", background: spec.chart === v ? "var(--accent-weak)" : "transparent",
                color: spec.chart === v ? "var(--accent-hover)" : "var(--text-3)", border: "1px solid var(--border)" }}>
                {v}
              </button>
            ))}
            <button onClick={pin} disabled={pinned} style={{ ...primary, marginLeft: "auto", opacity: pinned ? 0.6 : 1 }}>
              {pinned ? "On dashboard ✓" : "Spin on dashboard"}
            </button>
          </div>
        </>
      )}
    </div>
  );
}
