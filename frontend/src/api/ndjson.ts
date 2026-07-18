import type {
  HealthResponse,
  HistoryEntry,
  LlmSettings,
  LocalModelDiagnostics,
  StreamEvent,
  UploadResponse,
} from "../types";

export async function uploadFile(file: File): Promise<UploadResponse> {
  const form = new FormData();
  form.append("file", file);
  const res = await fetch("/api/upload", { method: "POST", body: form });
  if (!res.ok) {
    const detail = await res.json().catch(() => ({}));
    throw new Error(detail.detail || `Upload failed (${res.status})`);
  }
  return res.json();
}

export async function getHealth(): Promise<HealthResponse> {
  const res = await fetch("/api/health");
  if (!res.ok) throw new Error(`Health check failed (${res.status})`);
  return res.json();
}

export async function getLocalDiagnostics(modelPath?: string): Promise<LocalModelDiagnostics> {
  const url = new URL("/api/local/diagnostics", window.location.origin);
  if (modelPath !== undefined) url.searchParams.set("model_path", modelPath);
  const res = await fetch(url.pathname + url.search);
  if (!res.ok) throw new Error(`Local diagnostics check failed (${res.status})`);
  return res.json();
}

export async function getHistory(sessionId: string): Promise<HistoryEntry[]> {
  const res = await fetch(`/api/history/${sessionId}`);
  if (!res.ok) throw new Error(`History fetch failed (${res.status})`);
  const body = await res.json();
  return body.history;
}

/**
 * POST /api/generate and invoke `onEvent` for each NDJSON line as it streams.
 * `llmSettings` carries the browser's per-request provider override (Settings
 * tab); in "server" mode only the mode flag is sent and the backend uses its
 * own environment configuration.
 */
export async function generate(
  sessionId: string,
  prompt: string,
  activeSheet: string,
  llmSettings: LlmSettings,
  onEvent: (event: StreamEvent) => void
): Promise<void> {
  const body: Record<string, unknown> = {
    session_id: sessionId,
    prompt,
    active_sheet: activeSheet,
    llm_mode: llmSettings.mode,
  };
  if (llmSettings.mode === "browser") {
    body.llm_settings = {
      provider: llmSettings.provider,
      model: llmSettings.model || undefined,
      base_url: llmSettings.baseUrl || undefined,
      api_key: llmSettings.apiKey || undefined,
    };
  }

  const res = await fetch("/api/generate", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok || !res.body) {
    const detail = await res.json().catch(() => ({}));
    throw new Error(detail.detail || `Generate failed (${res.status})`);
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    let newline;
    while ((newline = buffer.indexOf("\n")) >= 0) {
      const line = buffer.slice(0, newline).trim();
      buffer = buffer.slice(newline + 1);
      if (line) onEvent(JSON.parse(line) as StreamEvent);
    }
  }
  if (buffer.trim()) onEvent(JSON.parse(buffer.trim()) as StreamEvent);
}
