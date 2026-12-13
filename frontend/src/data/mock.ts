// Placeholder data for a ~20-person software/IT firm (INR). Shapes here are the
// contract the panels expect; the data stage swaps these for live backend queries.

export const company = { name: "Acme Corp", user: "RA", period: "Q2–Q3 FY26" };

// --- KPI row ---------------------------------------------------------------
export interface Kpi { label: string; value: string; sub: string; tone?: "pos" | "neg"; link?: string; }
export const kpis: Kpi[] = [
  { label: "Runway", value: "7.2 months", sub: "+0.4m vs last month", tone: "pos" },
  { label: "Monthly burn", value: "₹4.8L", sub: "−₹0.3L vs avg", tone: "pos" },
  { label: "Cash balance", value: "₹34.6L", sub: "+₹2.1L", tone: "pos" },
  { label: "Anomalies", value: "2 anomalies", sub: "View logs", tone: "neg", link: "View logs" },
];

// --- Cashflow: 12-month trend + forecast -----------------------------------
export interface FlowPoint { month: string; inflow: number; outflow: number; }
// Values in ₹ lakh. forecastFrom = first forecasted index (dashed, with band).
export const cashflow: { points: FlowPoint[]; forecastFrom: number } = {
  forecastFrom: 9,
  points: [
    { month: "Jul 2025", inflow: 6.2, outflow: 4.8 },
    { month: "Aug 2025", inflow: 7.0, outflow: 5.1 },
    { month: "Sep 2025", inflow: 6.5, outflow: 4.6 },
    { month: "Oct 2025", inflow: 8.1, outflow: 5.5 },
    { month: "Nov 2025", inflow: 7.6, outflow: 5.2 },
    { month: "Dec 2025", inflow: 9.2, outflow: 6.0 },
    { month: "Jan 2026", inflow: 10.1, outflow: 6.4 },
    { month: "Feb 2026", inflow: 9.4, outflow: 6.1 },
    { month: "Mar 2026", inflow: 11.0, outflow: 7.0 },
    { month: "Apr 2026", inflow: 12.1, outflow: 7.6 },
    { month: "May 2026", inflow: 13.0, outflow: 8.3 },
    { month: "Jun 2026", inflow: 14.2, outflow: 9.4 },
  ],
};

// --- Spend by category -----------------------------------------------------
export interface SpendCat { name: string; amount: number; sharePct: number; isNew?: boolean; }
export const spendByCategory: SpendCat[] = [
  { name: "Salaries", amount: 1_840_000, sharePct: 48 },
  { name: "Cloud", amount: 520_000, sharePct: 14 },
  { name: "SaaS tools", amount: 310_000, sharePct: 8 },
  { name: "Rent", amount: 250_000, sharePct: 7 },
  { name: "Marketing", amount: 210_000, sharePct: 6 },
];

// --- Receivables aging -----------------------------------------------------
export interface Receivable { customer: string; due: string; amount: number; status: "Overdue" | "Current" | "Pending"; age: string; }
export const receivables: Receivable[] = [
  { customer: "Vortex Tech", due: "12 Dec", amount: 342000, status: "Overdue", age: "14 days" },
  { customer: "Hedge Co", due: "18 Dec", amount: 185000, status: "Current", age: "4 days" },
  { customer: "BluePeak Ltd", due: "28 Dec", amount: 510000, status: "Current", age: "—" },
  { customer: "Zephyr Inc", due: "05 Jan", amount: 220000, status: "Pending", age: "—" },
];

// --- Alerts & insights -----------------------------------------------------
export interface Alert { title: string; delta?: string; body: string; action?: string; }
export const alerts: Alert[] = [
  {
    title: "Cloud spend", delta: "+38% vs last month",
    body: "AWS EC2 instances rose by ₹1.43L in us-east-1. Reason: Unused test clusters.",
    action: "Investigate",
  },
  { title: "SaaS Subscription", body: "Duplicate charge detected on Slack (₹18,400)." },
  { title: "Tax Due Reminder", body: "GST Q3 payment due in 4 days." },
];

// --- Agent recommendation card ---------------------------------------------
export const agentAction = {
  heading: "Action Recommendation",
  body: "Renegotiate AWS reservation or terminate 4 idle dev instances to save ₹1.12L/mo. Auto-drafted email ready.",
  meta: "Generated 8m ago · Terminate idles",
};
