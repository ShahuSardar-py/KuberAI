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
