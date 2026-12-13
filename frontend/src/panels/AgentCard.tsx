import { agentAction } from "../data/mock";

export default function AgentCard() {
  return (
    <div style={{ display: "flex", flexDirection: "column", height: "100%" }}>
      <div style={{ fontSize: "var(--fs-md)", fontWeight: 600, color: "var(--text)", marginBottom: 8 }}>
        {agentAction.heading}
      </div>
      <div style={{ fontSize: "var(--fs-sm)", color: "var(--text-2)", lineHeight: 1.55, marginBottom: 18 }}>
        {agentAction.body}
      </div>
      <div style={{ display: "flex", gap: 10, marginBottom: 12 }}>
        <button style={{ height: 34, padding: "0 18px", background: "var(--accent)", color: "var(--on-accent)",
          border: "none", borderRadius: "var(--radius-sm)", fontWeight: 600, fontSize: "var(--fs-md)" }}
          onMouseEnter={(e) => (e.currentTarget.style.background = "var(--accent-hover)")}
          onMouseLeave={(e) => (e.currentTarget.style.background = "var(--accent)")}>Approve</button>
        <button style={{ height: 34, padding: "0 18px", background: "transparent", color: "var(--text-2)",
          border: "1px solid var(--border-strong)", borderRadius: "var(--radius-sm)", fontSize: "var(--fs-md)" }}>Dismiss</button>
      </div>
      <div className="num" style={{ marginTop: "auto", fontSize: "var(--fs-xs)", color: "var(--text-3)" }}>{agentAction.meta}</div>
    </div>
  );
}
