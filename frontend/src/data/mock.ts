// What's left of the original placeholder data. KPIs, the cashflow trend,
// spend by category and receivables aging now come from the real metric
// store (see lib/api.ts::getDashboardMetrics) — only the pieces with no
// backing metric yet (company identity, the agent-action card) still
// live here as illustrative placeholders.

export const company = { name: "Acme Corp", user: "RA", period: "Q2–Q3 FY26" };

export interface FlowPoint { month: string; inflow: number; outflow: number; }
