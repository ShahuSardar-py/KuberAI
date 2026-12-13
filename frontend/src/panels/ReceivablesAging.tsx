import { receivables } from "../data/mock";
import { money } from "../lib/format";

const STATUS: Record<string, string> = {
  Overdue: "var(--neg)", Current: "var(--accent)", Pending: "var(--text-3)",
};

export default function ReceivablesAging() {
  return (
    <table style={{ width: "100%", borderCollapse: "collapse", fontSize: "var(--fs-sm)" }}>
      <thead>
        <tr style={{ color: "var(--text-3)", fontSize: "var(--fs-xs)" }}>
          <th style={{ textAlign: "left", padding: "0 0 10px", fontWeight: 500 }}>Customer</th>
          <th style={{ textAlign: "left", padding: "0 10px 10px 0", fontWeight: 500, whiteSpace: "nowrap" }}>Due Date</th>
          <th style={{ textAlign: "right", padding: "0 0 10px", fontWeight: 500 }}>Amount</th>
          <th style={{ textAlign: "left", padding: "0 0 10px 18px", fontWeight: 500 }}>Status</th>
          <th style={{ textAlign: "right", padding: "0 0 10px", fontWeight: 500 }}>Age</th>
        </tr>
      </thead>
      <tbody>
        {receivables.map((r) => (
          <tr key={r.customer} style={{ borderTop: "1px solid var(--border)" }}>
            <td style={{ padding: "10px 12px 10px 0", color: "var(--text)", whiteSpace: "nowrap" }}>{r.customer}</td>
            <td className="num" style={{ padding: "10px 10px 10px 0", color: "var(--text-2)", whiteSpace: "nowrap" }}>{r.due}</td>
            <td className="num" style={{ padding: "10px 0", textAlign: "right", color: "var(--text)",
              textDecoration: "underline", textDecorationColor: "var(--border-strong)", textUnderlineOffset: 2 }}>
              {money(r.amount)}
            </td>
            <td style={{ padding: "10px 0 10px 18px", color: STATUS[r.status], fontWeight: 500 }}>{r.status}</td>
            <td className="num" style={{ padding: "10px 0", textAlign: "right", color: "var(--text-3)" }}>{r.age}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
