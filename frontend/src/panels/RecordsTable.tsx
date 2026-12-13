import { records } from "../data/mock";
import { money } from "../lib/format";

const STATUS: Record<string, { label: string; cls: string; glyph: string }> = {
  paid: { label: "Paid", cls: "val-pos", glyph: "●" },
  due: { label: "Due", cls: "", glyph: "○" },
  overdue: { label: "Overdue", cls: "val-neg", glyph: "▲" },
};

export default function RecordsTable() {
  return (
    <table className="num" style={{ width: "100%", borderCollapse: "collapse", fontSize: "var(--fs-sm)" }}>
      <thead>
        <tr style={{ color: "var(--text-3)", fontSize: "var(--fs-xs)", textTransform: "uppercase",
          letterSpacing: "0.04em" }}>
          <th style={{ textAlign: "left", padding: "0 0 8px", fontWeight: 500 }}>ID</th>
          <th style={{ textAlign: "left", padding: "0 0 8px", fontWeight: 500 }}>Party</th>
          <th style={{ textAlign: "right", padding: "0 0 8px", fontWeight: 500 }}>Amount</th>
          <th style={{ textAlign: "right", padding: "0 0 8px", fontWeight: 500 }}>Status</th>
        </tr>
      </thead>
      <tbody>
        {records.map((r) => {
          const s = STATUS[r.status];
          return (
            <tr key={r.id} style={{ borderTop: "1px solid var(--border)" }}>
              <td style={{ padding: "7px 0", color: "var(--text-2)" }}>
                {r.id}
                <span style={{ color: r.type === "invoice" ? "var(--cat-1)" : "var(--cat-2)",
                  marginLeft: 6, fontSize: "var(--fs-micro)" }}>
                  {r.type === "invoice" ? "IN" : "OUT"}
                </span>
              </td>
              <td style={{ padding: "7px 0", color: "var(--text)", fontFamily: "var(--font-sans)" }}>{r.party}</td>
              <td style={{ padding: "7px 0", textAlign: "right", color: "var(--text)" }}>{money(r.amount)}</td>
              <td style={{ padding: "7px 0", textAlign: "right" }}>
                <span className={s.cls}>{s.glyph} {s.label}</span>
              </td>
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}
