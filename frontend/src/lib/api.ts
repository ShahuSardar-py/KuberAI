export interface AgentReply { agent: string; content: string; }
export interface ChatResponse {
  thread_id: string;
  replies: AgentReply[];
  dashboard_ops: Array<Record<string, unknown>>;
}

let threadId: string | null = null;

/** Send a message through the KuberAI agent graph. Keeps one conversation thread. */
export async function chat(message: string): Promise<ChatResponse> {
  const res = await fetch("/api/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ message, thread_id: threadId }),
  });
  if (!res.ok) throw new Error(`Agent error ${res.status}: ${await res.text()}`);
  const data = (await res.json()) as ChatResponse;
  threadId = data.thread_id;
  return data;
}

export interface Health {
  status: string;
  version: string;
  llm_mode: string;
  models: Record<string, string>;
}

export async function health(): Promise<Health> {
  const res = await fetch("/health");
  if (!res.ok) throw new Error(`health ${res.status}`);
  return res.json();
}

// ---------------------------------------------------------------- Ingestion --

export interface FieldSpec {
  name: string;
  label: string;
  required: boolean;
  kind: "date" | "text" | "enum" | "amount";
  enum_values: string[];
  in_template: boolean;
}

export async function getIngestionSchema(): Promise<FieldSpec[]> {
  const res = await fetch("/api/ingestion/schema");
  if (!res.ok) throw new Error(`schema ${res.status}`);
  return res.json();
}

export type RowMapping = Record<string, string>; // schema field -> uploaded header

export interface UploadResponse {
  headers: string[];
  rows: Record<string, string>[];
  suggested_mapping: RowMapping;
  row_count: number;
  truncated: boolean;
}

export async function uploadFile(file: File): Promise<UploadResponse> {
  const fd = new FormData();
  fd.append("file", file);
  const res = await fetch("/api/ingestion/upload", { method: "POST", body: fd });
  if (!res.ok) throw new Error((await safeDetail(res)) ?? `upload ${res.status}`);
  return res.json();
}

export interface TransformedRow {
  index: number;
  ok: boolean;
  data: Record<string, string | null> | null;
  errors: Record<string, string>;
  raw: Record<string, string>; // the uploaded row as received; sent back on commit
}

export interface TransformResponse {
  rows: TransformedRow[];
  valid_count: number;
  error_count: number;
}

// Row index -> field name -> user-typed value. Lets the preview table fix a
// single bad cell (e.g. a missing date) instead of the whole row being skipped.
export type Overrides = Record<number, Record<string, string>>;

export async function transformRows(
  rows: Record<string, string>[],
  mapping: RowMapping,
  overrides: Overrides = {},
): Promise<TransformResponse> {
  const res = await fetch("/api/ingestion/transform", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ rows, mapping, overrides: toStringKeys(overrides) }),
  });
  if (!res.ok) throw new Error((await safeDetail(res)) ?? `transform ${res.status}`);
  return res.json();
}

function toStringKeys(overrides: Overrides): Record<string, Record<string, string>> {
  const out: Record<string, Record<string, string>> = {};
  for (const [k, v] of Object.entries(overrides)) out[String(k)] = v;
  return out;
}

export interface CommitResult { ingested: number; added: number; merged: number; duplicates: number; }

export async function commitRows(
  rows: { data: Record<string, string | null>; raw: Record<string, string> }[],
  defaultAccount: string,
  filename: string | null,
): Promise<CommitResult> {
  const res = await fetch("/api/ingestion/commit", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ rows, default_account: defaultAccount, filename }),
  });
  if (!res.ok) throw new Error((await safeDetail(res)) ?? `commit ${res.status}`);
  return res.json();
}

export function downloadReformatted(rows: Record<string, string>[], mapping: RowMapping) {
  return postAndDownload("/api/ingestion/reformat", { rows, mapping }, "kuberai_reformatted.csv");
}

async function safeDetail(res: Response): Promise<string | null> {
  try {
    const j = await res.json();
    return j.detail ?? null;
  } catch {
    return null;
  }
}

async function postAndDownload(url: string, body: unknown, filename: string) {
  const res = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) throw new Error((await safeDetail(res)) ?? `${url} ${res.status}`);
  const blob = await res.blob();
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = filename;
  a.click();
  URL.revokeObjectURL(a.href);
}

export function downloadTemplate(kind: "csv" | "xlsx") {
  const a = document.createElement("a");
  a.href = `/api/ingestion/template.${kind}`;
  a.click();
}

// ---------------------------------------------------------------- Metrics ----
// The single source of truth for every number the dashboard shows. Backed by
// a snapshot cache (see backend kuberai/metrics/) — `computed_at` is the
// oldest of the component snapshots, an honest "as of", not "right now".

export interface KpiSet {
  cash_position: number;
  burn_this_month: number;
  burn_last_month: number;
  runway_months: number | null;
  revenue_this_month: number;
  revenue_last_month: number;
  receivables_outstanding: number;
  expenses_this_month: number;
  expenses_last_month: number;
  fy_revenue: number; // money in since the financial year began
  fy_expenses: number;
  gst_output: number; // charged on invoices issued this month
  gst_input: number; // paid on money-out records this month
  gst_net_payable: number; // negative = credit to carry forward
}

export interface CashflowMonth { month: string; inflow: number; outflow: number; }

export interface DashboardMetrics {
  kpis: KpiSet;
  cashflow_trend: { months: CashflowMonth[] };
  spend_by_category: { categories: import("../panels/SpendByCategory").SpendCategoryRow[] };
  receivables_aging: {
    rows: import("../panels/ReceivablesAging").ReceivableRow[];
    overdue_total: number; overdue_count: number;
  };
  computed_at: string;
}

export async function getDashboardMetrics(): Promise<DashboardMetrics> {
  const res = await fetch("/api/metrics/dashboard");
  if (!res.ok) throw new Error((await safeDetail(res)) ?? `metrics ${res.status}`);
  return res.json();
}

// ---------------------------------------------------------------- Accounts --
// Real, correctable balances behind the dashboard's cash-position KPI. See
// backend kuberai/accounts/ — opening_balance is user-entered, current_balance
// is always recomputed from opening_balance + paid records, never hand-edited.

export type AccountKind = "current" | "savings" | "credit_card" | "cash" | "other";

export interface Account {
  id: string;
  name: string;
  currency: string;
  kind: AccountKind;
  bank_name: string | null;
  account_last4: string | null;
  archived: boolean;
  opening_balance: number;
  opening_balance_date: string | null;
  current_balance: number;
  balance_updated_at: string | null;
}

export async function getAccounts(): Promise<Account[]> {
  const res = await fetch("/api/accounts");
  if (!res.ok) throw new Error((await safeDetail(res)) ?? `accounts ${res.status}`);
  return res.json();
}

export async function createAccount(body: {
  name: string; currency?: string; kind?: AccountKind; bank_name?: string | null;
  account_last4?: string | null; opening_balance?: number; opening_balance_date?: string | null;
}): Promise<Account[]> {
  const res = await fetch("/api/accounts", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) throw new Error((await safeDetail(res)) ?? `create account ${res.status}`);
  return res.json();
}

export async function updateOpeningBalance(
  accountId: string,
  body: { opening_balance: number; opening_balance_date?: string | null },
): Promise<Account[]> {
  const res = await fetch(`/api/accounts/${accountId}/opening-balance`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) throw new Error((await safeDetail(res)) ?? `update opening balance ${res.status}`);
  return res.json();
}

export async function updateAccount(
  accountId: string,
  body: { name?: string; kind?: AccountKind; bank_name?: string | null;
          account_last4?: string | null; currency?: string },
): Promise<Account[]> {
  return json<Account[]>(`/api/accounts/${accountId}`, {
    method: "PATCH", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
  });
}
export const archiveAccount = (id: string, unarchive = false) =>
  json<Account[]>(`/api/accounts/${id}/archive?unarchive=${unarchive}`, { method: "POST" });
export const deleteAccount = (id: string) =>
  json<Account[]>(`/api/accounts/${id}`, { method: "DELETE" });

// -------------------------------------------------- Business settings ------

export const CURRENCIES = ["INR", "USD", "EUR", "GBP", "AED", "SGD", "AUD", "CAD"] as const;
export type Currency = typeof CURRENCIES[number];
export const CURRENCY_SYMBOLS: Record<Currency, string> = {
  INR: "₹", USD: "$", EUR: "€", GBP: "£", AED: "AED", SGD: "S$", AUD: "A$", CAD: "C$",
};

export interface Settings {
  business_name: string;
  base_currency: string;
  gstin: string | null;
  fy_start_month: number; // 1 = January ... 12 = December
  // derived by the server from fy_start_month and today
  financial_year: string;
  financial_year_start: string;
  financial_year_end: string;
}
export type SettingsUpdate = Partial<Pick<Settings, "business_name" | "base_currency" | "gstin" | "fy_start_month">>;

export const getSettings = () => json<Settings>("/api/settings");
export const updateSettings = (body: SettingsUpdate) =>
  json<Settings>("/api/settings", {
    method: "PATCH", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
  });

// ---------------------------------------------------------------- Clients --

export interface Client {
  id: string;
  name: string;
  email: string | null;
  phone: string | null;
  gstin: string | null;
  billing_address: string | null;
  notes: string | null;
  created_at: string;
}

export async function getClients(): Promise<Client[]> {
  const res = await fetch("/api/clients");
  if (!res.ok) throw new Error((await safeDetail(res)) ?? `clients ${res.status}`);
  return res.json();
}

export async function createClient(body: {
  name: string; email?: string | null; phone?: string | null;
  gstin?: string | null; billing_address?: string | null; notes?: string | null;
}): Promise<Client[]> {
  const res = await fetch("/api/clients", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) throw new Error((await safeDetail(res)) ?? `create client ${res.status}`);
  return res.json();
}

// --------------------------------------------------------------- Invoices --
// An invoice always belongs to a client (enforced by the backend, not just
// here) and mirrors into the ledger, so it feeds the same metric store as an
// ingested record. "overdue" is derived server-side from due_date, never set
// directly — see InvoiceStatus below.

export type InvoiceStatus = "due" | "overdue" | "paid" | "cancelled";

export interface Invoice {
  id: string;
  client_id: string;
  client_name: string;
  invoice_number: string;
  issue_date: string;
  due_date: string;
  category: string;
  amount: number;
  gst_amount: number | null;
  tds_amount: number | null;
  currency: string;
  status: InvoiceStatus;
  paid_amount: number;
  outstanding: number;
  linkable: number;
  paid_date: string | null;
  account: string | null;
  notes: string | null;
  created_at: string;
}

export async function getInvoices(): Promise<Invoice[]> {
  const res = await fetch("/api/invoices");
  if (!res.ok) throw new Error((await safeDetail(res)) ?? `invoices ${res.status}`);
  return res.json();
}

export async function createInvoice(body: {
  client_id: string; invoice_number?: string | null; issue_date: string; due_date: string;
  category?: string; amount: number; gst_amount?: number | null; tds_amount?: number | null;
  currency?: string; notes?: string | null;
}): Promise<Invoice[]> {
  const res = await fetch("/api/invoices", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) throw new Error((await safeDetail(res)) ?? `create invoice ${res.status}`);
  return res.json();
}

export async function setInvoiceStatus(
  invoiceId: string,
  body: { status: "paid" | "cancelled" | "due"; paid_date?: string | null; account?: string | null },
): Promise<Invoice[]> {
  const res = await fetch(`/api/invoices/${invoiceId}/status`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) throw new Error((await safeDetail(res)) ?? `set invoice status ${res.status}`);
  return res.json();
}

export interface Installment {
  transaction_id: string;
  allocation_amount: number;
  date: string;
  direction: "credit" | "debit";
  full_amount: number;
  tds_amount: number | null;
  account: string;
  reference: string | null;
  notes: string | null;
}
export interface PaymentIn {
  date: string; amount: number; account: string;
  tds_amount?: number | null; reference?: string | null; notes?: string | null;
}

export const getInvoiceInstallments = (id: string) =>
  json<Installment[]>(`/api/invoices/${id}/installments`);
export const recordInvoicePayment = (id: string, body: PaymentIn) =>
  json<Invoice[]>(`/api/invoices/${id}/payments`, {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
  });

// ------------------------------------------------------------------ Bills --
// Vendor invoices. Same shape as Invoice but for money-out, with a vendor bill number and
// `itc_eligible` marking GST that can be claimed back against output GST.

export type BillStatus = InvoiceStatus;

export interface Bill {
  id: string;
  party_id: string;
  party_name: string;
  bill_number: string;
  issue_date: string;
  due_date: string;
  category: string;
  amount: number;
  gst_amount: number | null;
  tds_amount: number | null;
  itc_eligible: boolean;
  currency: string;
  status: BillStatus;
  paid_amount: number;
  outstanding: number;
  linkable: number;
  paid_date: string | null;
  account: string | null;
  notes: string | null;
  created_at: string;
}
export interface BillIn {
  party_id: string; bill_number: string; issue_date: string; due_date: string;
  category?: string; amount: number; gst_amount?: number | null; tds_amount?: number | null;
  itc_eligible?: boolean; currency?: string; notes?: string | null;
}

export const getBills = () => json<Bill[]>("/api/bills");
export const createBill = (body: BillIn) =>
  json<Bill[]>("/api/bills", {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
  });
export const setBillStatus = (
  id: string, body: { status: BillStatus; paid_date?: string | null; account?: string | null },
) => json<Bill[]>(`/api/bills/${id}/status`, {
  method: "PATCH", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
});
export const getBillInstallments = (id: string) =>
  json<Installment[]>(`/api/bills/${id}/installments`);
export const recordBillPayment = (id: string, body: PaymentIn) =>
  json<Bill[]>(`/api/bills/${id}/payments`, {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
  });

// ------------------------------------------------------------- Dashboard widgets --
// The agent-added half of the dashboard: fixed panels (KPIs, cashflow, spend,
// receivables) are plain components with no backing row here. A widget only
// exists once something — right now, a newly-seen spend category — triggers
// kuberai.dashboard.service.propose_category_widgets server-side.

export interface CategoryTrendData {
  category: string;
  months: { month: string; amount: number }[];
}

export interface DashboardWidget {
  id: string;
  kind: "chart" | "kpi" | "table" | "feed";
  title: string;
  chart_type: "line" | "bar" | "area" | "pie" | "sparkline" | null;
  source: string;
  params: Record<string, unknown>;
  reason: string;
  created_at: string;
  data: CategoryTrendData | PanelData | Record<string, never>;
}

export async function getDashboardWidgets(): Promise<DashboardWidget[]> {
  const res = await fetch("/api/dashboard/widgets");
  if (!res.ok) throw new Error((await safeDetail(res)) ?? `dashboard widgets ${res.status}`);
  return res.json();
}

export async function dismissDashboardWidget(widgetId: string): Promise<DashboardWidget[]> {
  const res = await fetch(`/api/dashboard/widgets/${widgetId}`, { method: "DELETE" });
  if (!res.ok) throw new Error((await safeDetail(res)) ?? `dismiss widget ${res.status}`);
  return res.json();
}

export interface SuggestWidgetResult {
  widget: DashboardWidget | null;
  message: string;
}

// query: a free-text request like "spend on legal" for the ADD PANEL command,
// or null for the "Suggest panels" button (always the largest uncovered category).
export async function suggestDashboardWidget(query: string | null): Promise<SuggestWidgetResult> {
  const res = await fetch("/api/dashboard/suggest", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ query }),
  });
  if (!res.ok) throw new Error((await safeDetail(res)) ?? `suggest widget ${res.status}`);
  return res.json();
}

// -------------------------------------------------------------- Panel Spinner --

export type PanelChartType = "bar" | "line" | "pie" | "kpi" | "table";

export interface PanelSpec {
  title: string;
  chart: PanelChartType;
  group_by: "month" | "category" | "party" | "account" | "none";
  [key: string]: unknown;
}

export interface PanelData {
  points: { label: string; value: number }[];
  total: number;
  unit: "inr" | "count";
}

export interface SpinResult {
  message: string; // how the request was read, or why it couldn't be built
  spec: PanelSpec | null;
  data: PanelData | null;
}

export async function spinPanel(request: string, previous: PanelSpec | null): Promise<SpinResult> {
  const res = await fetch("/api/dashboard/spin", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ request, previous }),
  });
  if (!res.ok) throw new Error((await safeDetail(res)) ?? `spin ${res.status}`);
  return res.json();
}

export async function previewPanel(spec: PanelSpec): Promise<SpinResult> {
  const res = await fetch("/api/dashboard/preview", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(spec),
  });
  if (!res.ok) throw new Error((await safeDetail(res)) ?? `preview ${res.status}`);
  return res.json();
}

export async function pinPanel(spec: PanelSpec): Promise<DashboardWidget[]> {
  const res = await fetch("/api/dashboard/widgets", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(spec),
  });
  if (!res.ok) throw new Error((await safeDetail(res)) ?? `pin panel ${res.status}`);
  return res.json();
}

// ------------------------------------------------------------- Transactions --

export interface Transaction {
  id: string;
  date: string;
  amount: number; // signed
  account: string;
  party: string | null;
  notes: string | null;
  category: string | null;
  reference: string | null;
  gst_amount: number | null;
  tds_amount: number | null;
  origin: "statement" | "manual"; // uploaded | typed by hand
  invoices: string[];
  bills: string[];
  unlinked: number;
}

export interface NewTransaction {
  date: string;
  direction: "credit" | "debit";
  amount: number;
  account: string;
  description: string; // saved as the record's notes
  party: string | null;
  category: string | null;
  reference: string | null;
  gst_amount: number | null;
  tds_amount: number | null;
  invoice_id: string | null;
  bill_id: string | null;
}

async function json<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, init);
  if (!res.ok) throw new Error((await safeDetail(res)) ?? `${url} ${res.status}`);
  return res.json();
}

const postJson = (body: unknown): RequestInit => ({
  method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body),
});

export const getTransactions = () => json<Transaction[]>("/api/transactions");
export const createTransaction = (body: NewTransaction) => json<Transaction[]>("/api/transactions", postJson(body));
export const linkTransaction = (id: string, invoice_id: string) =>
  json<Transaction[]>(`/api/transactions/${id}/link`, postJson({ invoice_id }));
export const deleteTransaction = (id: string) =>
  json<Transaction[]>(`/api/transactions/${id}`, { method: "DELETE" });

// --- compliance and anomaly alerts -----------------------------------------

export type AlertSeverity = "low" | "medium" | "high";
export type AlertStatus = "open" | "acknowledged" | "dismissed";
export interface Alert {
  id: string; transaction_id: string; rule: string; severity: AlertSeverity; title: string;
  evidence: Record<string, unknown>; status: AlertStatus; analysis: string | null;
  analysis_status: "none" | "pending" | "done" | "failed"; created_at: string;
  date: string; direction: "credit" | "debit"; amount: number; party: string | null;
  account: string | null; category: string | null;
}
export interface AlertSummary { open: number; high: number; analysing: number; }

export const getAlerts = () => json<Alert[]>("/api/alerts");
export const getAlertSummary = () => json<AlertSummary>("/api/alerts/summary");
export const setAlertStatus = (id: string, status: AlertStatus) =>
  json<Alert>(`/api/alerts/${id}`, { method: "PATCH", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ status }) });
export const analyzeAlert = (id: string) => json<Alert>(`/api/alerts/${id}/analyze`, { method: "POST" });
export const scanAlerts = (all = false) =>
  json<{ new_alerts: number }>(`/api/alerts/scan?all=${all}`, { method: "POST" });
