// Placeholder data for a ~20-person software/IT firm (INR). Replaced by live
// backend queries in the data stage; shapes here are the contract the panels expect.

export interface Point { t: string; v: number; }

export const company = { name: "Northbridge Labs Pvt Ltd", period: "Dec 2026" };

export const kpis = {
  cash: 8420000,          // ₹84.2L in bank
  cashDeltaPct: 4.2,
  burn: 1960000,          // monthly net burn
  burnDeltaPct: 12.0,     // up => bad
  runwayMonths: 4.3,
  mrr: 2750000,
  mrrDeltaPct: 3.1,
  ar: 3120000,            // receivables outstanding
  ap: 1480000,            // payables due
};

// 90-day cash balance
export const cashSeries: Point[] = (() => {
  const out: Point[] = [];
  let v = 10_250_000;
  const start = new Date("2026-09-15");
  for (let i = 0; i < 90; i += 3) {
    const d = new Date(start);
    d.setDate(d.getDate() + i);
    v += (Math.sin(i / 7) * 180000) - 62000 + (i % 30 === 0 ? 2_600_000 : 0); // payroll dips, invoice spikes
    out.push({ t: d.toISOString().slice(0, 10), v: Math.round(v) });
  }
  return out;
})();

export interface SpendCat { name: string; amount: number; deltaPct: number; isNew?: boolean; }
// Ordered desc. "Vercel" is a newly-appeared category — the agent would add a chart for it.
export const spendByCategory: SpendCat[] = [
  { name: "Payroll", amount: 4_200_000, deltaPct: 2.1 },
  { name: "Cloud (AWS)", amount: 650_000, deltaPct: 62.5 },
  { name: "Contractors", amount: 480_000, deltaPct: -8.0 },
  { name: "SaaS tools", amount: 310_000, deltaPct: 5.4 },
  { name: "Office & admin", amount: 180_000, deltaPct: 0.0 },
  { name: "Vercel", amount: 92_000, deltaPct: 0, isNew: true },
];

export interface Record { id: string; date: string; party: string; type: "invoice" | "bill"; amount: number; status: "paid" | "due" | "overdue"; }
export const records: Record[] = [
  { id: "INV-2041", date: "2026-12-11", party: "Acme Retail", type: "invoice", amount: 1_250_000, status: "due" },
  { id: "BILL-7782", date: "2026-12-10", party: "AWS", type: "bill", amount: 650_000, status: "paid" },
  { id: "INV-2040", date: "2026-12-08", party: "Finserv Co", type: "invoice", amount: 880_000, status: "paid" },
  { id: "BILL-7781", date: "2026-12-07", party: "Razorpay fees", type: "bill", amount: 38_400, status: "paid" },
  { id: "INV-2039", date: "2026-12-02", party: "Globex", type: "invoice", amount: 2_100_000, status: "overdue" },
  { id: "BILL-7780", date: "2026-12-01", party: "Payroll run", type: "bill", amount: 4_200_000, status: "paid" },
];

export interface Ticker { label: string; value: string; deltaPct?: number; }
