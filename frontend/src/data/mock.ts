// What's left of the original placeholder data. KPIs, the cashflow trend,
// spend by category and receivables aging now come from the real metric
// store (see lib/api.ts::getDashboardMetrics) — only the pieces with no
// backing metric yet (company identity, alerts, the agent-action card) still
// live here as illustrative placeholders.

export const company = { name: "Acme Corp", user: "RA", period: "Q2–Q3 FY26" };

export interface FlowPoint { month: string; inflow: number; outflow: number; }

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

export const agentAction = {
  heading: "Action Recommendation",
  body: "Renegotiate AWS reservation or terminate 4 idle dev instances to save ₹1.12L/mo. Auto-drafted email ready.",
  meta: "Generated 8m ago · Terminate idles",
};
