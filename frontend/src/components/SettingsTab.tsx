import { useEffect, useState } from "react";
import { getHealth } from "../api/ndjson";
import { KNOWN_PROVIDERS, type HealthResponse, type LlmSettings } from "../types";
import { LocalLlmDiagnostics } from "./LocalLlmDiagnostics";

interface Props {
  settings: LlmSettings;
  onChange: (patch: Partial<LlmSettings>) => void;
  onClose: () => void;
}

const PROVIDER_LABELS: Record<string, string> = {
  anthropic: "Anthropic (Claude)",
  openai: "OpenAI",
  gemini: "Gemini",
  groq: "Groq",
  deepseek: "DeepSeek",
  dify: "Dify",
  openai_compatible: "OpenAI-compatible endpoint",
  local: "Local (llama.cpp)",
};

export function SettingsTab({ settings, onChange, onClose }: Props) {
  const [health, setHealth] = useState<HealthResponse | null>(null);

  useEffect(() => {
    getHealth()
      .then(setHealth)
      .catch(() => setHealth(null));
  }, []);

  const isLocal = settings.provider === "local";
  const needsBaseUrl = settings.provider === "dify" || settings.provider === "openai_compatible";

  return (
    <div className="settings-panel">
      <div className="settings-header">
        <h3>LLM settings</h3>
        <button onClick={onClose}>Close</button>
      </div>

      {health && (
        <p className="hint">
          Server default: <strong>{health.provider}</strong>
          {health.model && ` / ${health.model}`} —{" "}
          {health.llm_configured ? "configured" : "no key set on server"}
        </p>
      )}

      <div className="settings-mode">
        <label>
          <input
            type="radio"
            name="llm-mode"
            checked={settings.mode === "server"}
            onChange={() => onChange({ mode: "server" })}
          />
          Server configuration (use backend .env only)
        </label>
        <label>
          <input
            type="radio"
            name="llm-mode"
            checked={settings.mode === "browser"}
            onChange={() => onChange({ mode: "browser" })}
          />
          Browser configuration (use the settings below)
        </label>
      </div>

      {settings.mode === "browser" && (
        <div className="settings-fields">
          <label>
            Provider
            <select
              value={settings.provider}
              onChange={(e) => onChange({ provider: e.target.value as LlmSettings["provider"] })}
            >
              {KNOWN_PROVIDERS.map((p) => (
                <option key={p} value={p}>
                  {PROVIDER_LABELS[p] ?? p}
                </option>
              ))}
            </select>
          </label>

          <label>
            {isLocal ? "Local model path (.gguf file)" : "Model (optional — uses the provider's default if blank)"}
            <input
              type="text"
              value={settings.model}
              placeholder={isLocal ? "C:\\models\\llama-3-8b-Q4_K_M.gguf" : "e.g. claude-opus-4-8"}
              onChange={(e) => onChange({ model: e.target.value })}
            />
          </label>

          {isLocal && <LocalLlmDiagnostics modelPath={settings.model} />}

          {!isLocal && (
            <>
              <label>
                Base URL {needsBaseUrl ? "(required for this provider)" : "(optional)"}
                <input
                  type="text"
                  value={settings.baseUrl}
                  placeholder={needsBaseUrl ? "https://..." : "leave blank for the default endpoint"}
                  onChange={(e) => onChange({ baseUrl: e.target.value })}
                />
              </label>

              <label>
                API key
                <input
                  type="password"
                  value={settings.apiKey}
                  placeholder="stored only in this browser"
                  onChange={(e) => onChange({ apiKey: e.target.value })}
                />
              </label>

              <p className="hint">
                If you leave the API key blank and the server has a key configured for this
                provider, the server's key is used. If neither is set, requests fall back to the
                server's own default provider.
              </p>
            </>
          )}
        </div>
      )}
    </div>
  );
}
