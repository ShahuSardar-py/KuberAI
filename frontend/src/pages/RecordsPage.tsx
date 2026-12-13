import { useEffect, useState } from "react";
import { listRecords, type LedgerRecord } from "../lib/api";
import Panel from "../components/Panel";
import { money } from "../lib/format";

const STATUS_COLOR: Record<string, string> = {
  paid: "var(--accent)", overdue: "var(--neg)", due: "var(--text-2)", pending: "var(--text-3)",
};

export default function RecordsPage() {
  const [rows, setRows] = useState<LedgerRecord[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    listRecords().then(setRows).catch((e) => setError(String(e)));
  }, []);

  return (
    <div style={{ maxWidth: 1200, margin: "0 auto" }}>
      <Panel title="Records" badge={rows ? `${rows.length}` : undefined}>
        {error && <div className="val-neg" style={{ fontSize: "var(--fs-sm)" }}>⚠ {error}</div>}
        {!rows && !error && <div style={{ color: "var(--text-3)", fontSize: "var(--fs-sm)" }}>Loading…</div>}
        {rows && rows.length === 0 && (
          <div style={{ color: "var(--text-3)", fontSize: "var(--fs-sm)" }}>
            No records yet — use the Ingestion tab to upload your first file.
          </div>
        )}
        {rows && rows.length > 0 && (
          <div style={{ maxHeight: 560, overflow: "auto" }}>
            <table className="num" style={{ width: "100%", borderCollapse: "collapse", fontSize: "var(--fs-sm)" }}>
              <thead style={{ position: "sticky", top: 0, background: "var(--surface)" }}>
                <tr style={{ color: "var(--text-3)", fontSize: "var(--fs-xs)" }}>
                  {["Date", "Type", "Party", "Category", "Amount", "GST", "Status", "Reference"].map((h) => (
                    <th key={h} style={{ textAlign: h === "Amount" || h === "GST" ? "right" : "left", padding: "0 12px 8px 0", fontWeight: 500 }}>{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {rows.map((r) => (
                  <tr key={r.id} style={{ borderTop: "1px solid var(--border)" }}>
                    <td style={{ padding: "8px 12px 8px 0", color: "var(--text-2)" }}>{r.date}</td>
                    <td style={{ padding: "8px 12px 8px 0", color: "var(--text)", fontFamily: "var(--font-sans)" }}>{r.type}</td>
                    <td style={{ padding: "8px 12px 8px 0", color: "var(--text)", fontFamily: "var(--font-sans)" }}>{r.party}</td>
                    <td style={{ padding: "8px 12px 8px 0", color: "var(--text-2)", fontFamily: "var(--font-sans)" }}>{r.category}</td>
                    <td style={{ padding: "8px 0", textAlign: "right", color: "var(--text)" }}>{money(Number(r.amount))}</td>
                    <td style={{ padding: "8px 0 8px 12px", textAlign: "right", color: "var(--text-3)" }}>
                      {r.gst_amount ? money(Number(r.gst_amount)) : "—"}
                    </td>
                    <td style={{ padding: "8px 12px", color: r.status ? STATUS_COLOR[r.status] ?? "var(--text-2)" : "var(--text-3)" }}>
                      {r.status ?? "—"}
                    </td>
                    <td style={{ padding: "8px 0", color: "var(--text-3)", fontFamily: "var(--font-sans)" }}>{r.reference ?? "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Panel>
    </div>
  );
}
