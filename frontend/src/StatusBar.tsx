import { useEffect, useState } from "react";
import { health, type Health } from "./lib/api";

// Bottom status line: live backend/LLM state. Accent dot = connected (chrome use).
export default function StatusBar() {
  const [h, setH] = useState<Health | null>(null);
  const [err, setErr] = useState(false);
  useEffect(() => {
    let on = true;
    const tick = () => health().then((d) => on && (setH(d), setErr(false))).catch(() => on && setErr(true));
    tick();
    const id = setInterval(tick, 15000);
    return () => { on = false; clearInterval(id); };
  }, []);

  return (
    <footer className="mono" style={{
      display: "flex", alignItems: "center", gap: 16, height: 26, padding: "0 var(--sp-4)",
      borderTop: "1px solid var(--border)", background: "var(--surface)",
      fontSize: "var(--fs-xs)", color: "var(--text-3)",
    }}>
      <span style={{ display: "flex", alignItems: "center", gap: 6 }}>
        <span style={{ width: 7, height: 7, borderRadius: "50%",
          background: err ? "var(--neg)" : "var(--accent)" }} />
        {err ? "backend offline" : h ? `backend ${h.version} · ${h.llm_mode}` : "connecting…"}
      </span>
      {h && <span>analyst: {h.models.analyst}</span>}
      <span style={{ marginLeft: "auto" }}>⌘K to ask the agent</span>
    </footer>
  );
}
