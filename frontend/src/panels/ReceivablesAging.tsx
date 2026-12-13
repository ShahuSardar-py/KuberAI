import { money } from "../lib/format";

export interface ReceivableRow {
  party: string;
  due_date: string | null;
  amount: number;
  status: "due" | "overdue" | "pending";
  age_days: number | null;
}

const STATUS_COLOR: Record<string, string> = {
  overdue: "var(--neg)", due: "var(--accent)", pending: "var(--text-3)",
};

function cap(s: string) {
  return s.charAt(0).toUpperCase() + s.slice(1);
}

export default function ReceivablesAging({ rows }: { rows: ReceivableRow[] }) {
  if (rows.length === 0) {
    return <div style={{ color: "var(--text-3)", fontSize: "var(--fs-sm)" }}>No outstanding receivables.</div>;
  }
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
        {rows.map((r, i) => (
          <tr key={`${r.party}-${i}`} style={{ borderTop: "1px solid var(--border)" }}>
            <td style={{ padding: "10px 12px 10px 0", color: "var(--text)", whiteSpace: "nowrap" }}>{r.party}</td>
            <td className="num" style={{ padding: "10px 10px 10px 0", color: "var(--text-2)", whiteSpace: "nowrap" }}>
              {r.due_date ?? "—"}
            </td>
            <td className="num" style={{ padding: "10px 0", textAlign: "right", color: "var(--text)",
              textDecoration: "underline", textDecorationColor: "var(--border-strong)", textUnderlineOffset: 2 }}>
              {money(r.amount)}
            </td>
            <td style={{ padding: "10px 0 10px 18px", color: STATUS_COLOR[r.status], fontWeight: 500 }}>
              {cap(r.status)}
            </td>
            <td className="num" style={{ padding: "10px 0", textAlign: "right", color: "var(--text-3)" }}>
              {r.age_days == null ? "—" : r.age_days > 0 ? `${r.age_days}d overdue` : `due in ${-r.age_days}d`}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
