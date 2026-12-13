import { useEffect, useRef, useState } from "react";
import { chat, suggestDashboardWidget, type AgentReply } from "../lib/api";
import { useTheme } from "../theme/ThemeProvider";

interface Turn { q: string; replies?: AgentReply[]; error?: string; pending?: boolean; }

const SUGGESTIONS = [
  "What's our cash runway?",
  "Why did cloud spend jump this month?",
  "Show overdue invoices",
  "ADD PANEL spend on legal",
];

// Dispatched after a widget is added via the command bar so the Home page
// (if mounted) refetches its widget list without a page reload.
export const WIDGETS_CHANGED_EVENT = "kuberai:widgets-changed";

export default function CommandBar({ open, onClose }: { open: boolean; onClose: () => void }) {
  const [q, setQ] = useState("");
  const [log, setLog] = useState<Turn[]>([]);
  const [busy, setBusy] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);
  const bodyRef = useRef<HTMLDivElement>(null);
  const { toggle } = useTheme();

  useEffect(() => { if (open) setTimeout(() => inputRef.current?.focus(), 10); }, [open]);
  useEffect(() => { bodyRef.current?.scrollTo(0, bodyRef.current.scrollHeight); }, [log]);
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape" && open) onClose(); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  async function run(text: string) {
    const msg = text.trim();
    if (!msg || busy) return;
    // local slash command
    if (msg === "/theme") { toggle(); setQ(""); return; }

    // local command: ADD PANEL <query> — resolved deterministically/by the
    // dashboard service, not routed through the chat agent graph.
    const addPanelMatch = /^add panel\s*(.*)$/i.exec(msg);
    if (addPanelMatch) {
      setQ("");
      setBusy(true);
      setLog((l) => [...l, { q: msg, pending: true }]);
      try {
        const { message } = await suggestDashboardWidget(addPanelMatch[1].trim() || null);
        setLog((l) => l.map((t, i) => (
          i === l.length - 1 ? { q: msg, replies: [{ agent: "dashboard", content: message }] } : t
        )));
        window.dispatchEvent(new CustomEvent(WIDGETS_CHANGED_EVENT));
      } catch (e) {
        setLog((l) => l.map((t, i) => (i === l.length - 1 ? { q: msg, error: String(e) } : t)));
      } finally {
        setBusy(false);
        inputRef.current?.focus();
      }
      return;
    }

    setQ("");
    setBusy(true);
    setLog((l) => [...l, { q: msg, pending: true }]);
    try {
      const res = await chat(msg);
      setLog((l) => l.map((t, i) => (i === l.length - 1 ? { q: msg, replies: res.replies } : t)));
    } catch (e) {
      setLog((l) => l.map((t, i) => (i === l.length - 1 ? { q: msg, error: String(e) } : t)));
    } finally {
      setBusy(false);
      inputRef.current?.focus();
    }
  }

  if (!open) return null;

  return (
    <div onMouseDown={onClose} style={{
      position: "fixed", inset: 0, background: "rgba(0,0,0,0.35)", zIndex: 100,
      display: "flex", justifyContent: "center", alignItems: "flex-start", paddingTop: "12vh",
    }}>
      <div onMouseDown={(e) => e.stopPropagation()} style={{
        width: "min(680px, 92vw)", maxHeight: "72vh", display: "flex", flexDirection: "column",
        background: "var(--surface)", border: "1px solid var(--accent)",
        borderRadius: "var(--radius)", boxShadow: "0 16px 48px rgba(0,0,0,0.3)", overflow: "hidden",
      }}>
        <div style={{ display: "flex", alignItems: "center", gap: 10, padding: "0 14px",
          borderBottom: "1px solid var(--border)" }}>
          <span className="mono" style={{ color: "var(--accent)", fontWeight: 700 }}>›</span>
          <input
            ref={inputRef} value={q} onChange={(e) => setQ(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && run(q)}
            placeholder="ASK KuberAI  (Esc to close)"
            className="mono"
            style={{ flex: 1, height: 48, border: "none", outline: "none", background: "transparent",
              color: "var(--text)", fontSize: "var(--fs-lg)" }}
          />
          {busy && <span className="mono" style={{ fontSize: "var(--fs-xs)", color: "var(--accent)" }}>working…</span>}
        </div>

        <div ref={bodyRef} style={{ overflowY: "auto", padding: "var(--sp-3) 0" }}>
          {log.length === 0 && (
            <div style={{ padding: "4px 14px 10px" }}>
              <div style={{ fontSize: "var(--fs-xs)", color: "var(--text-3)", textTransform: "uppercase",
                letterSpacing: "0.05em", marginBottom: 6 }}>Try</div>
              {SUGGESTIONS.map((s) => (
                <button key={s} onClick={() => run(s)} style={{
                  display: "block", width: "100%", textAlign: "left", padding: "7px 10px",
                  background: "transparent", border: "none", borderRadius: "var(--radius)",
                  color: "var(--text-2)", fontSize: "var(--fs-md)",
                }}
                  onMouseEnter={(e) => (e.currentTarget.style.background = "var(--accent-weak)")}
                  onMouseLeave={(e) => (e.currentTarget.style.background = "transparent")}>
                  {s}
                </button>
              ))}
            </div>
          )}

          {log.map((t, i) => (
            <div key={i} style={{ padding: "6px 14px 14px" }}>
              <div className="mono" style={{ color: "var(--text-2)", fontSize: "var(--fs-sm)", marginBottom: 8 }}>
                <span style={{ color: "var(--accent)" }}>› </span>{t.q}
              </div>
              {t.pending && <div className="mono" style={{ color: "var(--text-3)", fontSize: "var(--fs-sm)" }}>routing to agents…</div>}
              {t.error && <div className="val-neg" style={{ fontSize: "var(--fs-sm)" }}>⚠ {t.error}</div>}
              {t.replies?.map((r, j) => (
                <div key={j} style={{ marginBottom: 10 }}>
                  <div className="mono" style={{ fontSize: "var(--fs-xs)", color: "var(--accent)",
                    textTransform: "uppercase", letterSpacing: "0.05em", marginBottom: 3 }}>{r.agent}</div>
                  <div style={{ fontSize: "var(--fs-md)", color: "var(--text)", whiteSpace: "pre-wrap" }}>{r.content}</div>
                </div>
              ))}
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
