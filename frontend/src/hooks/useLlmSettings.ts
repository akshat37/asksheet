import { useCallback, useEffect, useState } from "react";
import type { LlmSettings } from "../types";

const STORAGE_KEY = "asksheet:llmSettings";

const DEFAULT_SETTINGS: LlmSettings = {
  mode: "server",
  provider: "anthropic",
  model: "",
  baseUrl: "",
  apiKey: "",
};

function load(): LlmSettings {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return DEFAULT_SETTINGS;
    return { ...DEFAULT_SETTINGS, ...JSON.parse(raw) };
  } catch {
    return DEFAULT_SETTINGS;
  }
}

/**
 * Per-browser LLM provider settings (the "Settings tab" from the spec).
 * Persisted to localStorage only — never sent anywhere except as part of the
 * /api/generate request body for this browser's own requests.
 */
export function useLlmSettings() {
  const [settings, setSettings] = useState<LlmSettings>(load);

  useEffect(() => {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(settings));
  }, [settings]);

  const update = useCallback((patch: Partial<LlmSettings>) => {
    setSettings((prev) => ({ ...prev, ...patch }));
  }, []);

  return { settings, update };
}
