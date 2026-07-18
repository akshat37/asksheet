export interface ColumnProfile {
  name: string;
  dtype: string;
  role: "numeric" | "categorical" | "datetime" | "id";
  missing: number;
  missing_pct: number;
  unique: number;
  sample: unknown[];
}

export interface SheetProfile {
  rows: number;
  columns_count: number;
  columns: ColumnProfile[];
  duplicate_rows: number;
  quality_score: number;
}

export interface Relationship {
  left_sheet: string;
  left_column: string;
  right_sheet: string;
  right_column: string;
  cardinality: "one_to_one" | "one_to_many" | "many_to_one" | "many_to_many";
  confidence: number;
  overlap: number;
  overlap_count: number;
}

export interface ChartRecommendation {
  kind: "single" | "cross";
  sheet: string | null;
  prompt: string;
  relationship?: Relationship;
}

export interface WorkbookProfile {
  active_sheet: string;
  sheet_names: string[];
  sheets: Record<string, SheetProfile>;
  relationships: Relationship[];
  recommended_charts: ChartRecommendation[];
}

export interface UploadResponse {
  session_id: string;
  profile: WorkbookProfile;
}

export type StreamEvent =
  | { type: "log"; message: string }
  | { type: "code"; code: string }
  | { type: "result"; format: "plotly"; data: { data: unknown[]; layout: object } }
  | { type: "result"; format: "image"; data: string }
  | { type: "answer"; text: string }
  | { type: "insight"; text: string }
  | { type: "error"; message: string }
  | { type: "done" };

// Known provider names the backend implements.
export const KNOWN_PROVIDERS = [
  "anthropic",
  "openai",
  "gemini",
  "groq",
  "deepseek",
  "dify",
  "openai_compatible",
  "local",
] as const;
export type ProviderName = (typeof KNOWN_PROVIDERS)[number];

export interface LlmSettings {
  mode: "server" | "browser";
  provider: ProviderName;
  model: string;
  baseUrl: string;
  apiKey: string;
}

export interface HealthResponse {
  status: string;
  provider: string;
  model: string;
  llm_configured: boolean;
}

export interface LocalModelDiagnostics {
  llama_cpp_installed: boolean;
  gpu_backend: "cuda" | "metal" | "cpu";
  model_path: string;
  model_exists: boolean;
  model_size_gb: number | null;
  total_ram_gb: number | null;
  sizing_warning: string | null;
  quantization_hint: string | null;
}

export interface HistoryEntry {
  id: string;
  prompt: string;
  active_sheet: string;
  created_at: string;
  code: string | null;
  result: { format: "plotly" | "image"; data: unknown } | null;
  answer: string | null;
  insight: string | null;
  error: string | null;
}
