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

export async function commitRows(rows: Record<string, string | null>[]): Promise<{ ingested: number }> {
  const res = await fetch("/api/ingestion/commit", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ rows }),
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

// ---------------------------------------------------------------- Records ----

export interface LedgerRecord {
  id: string;
  date: string;
  type: string;
  party: string;
  category: string;
  amount: string;
  gst_amount: string | null;
  tds_amount: string | null;
  currency: string;
  status: string | null;
  due_date: string | null;
  paid_date: string | null;
  account: string | null;
  reference: string | null;
  notes: string | null;
  source: string;
  created_at: string;
}

export async function listRecords(): Promise<LedgerRecord[]> {
  const res = await fetch("/api/records");
  if (!res.ok) throw new Error(`records ${res.status}`);
  return res.json();
}
