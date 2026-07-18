import { useState } from "react";
import { getLocalDiagnostics } from "../api/ndjson";
import type { LocalModelDiagnostics } from "../types";

interface Props {
  modelPath: string;
}

export function LocalLlmDiagnostics({ modelPath }: Props) {
  const [result, setResult] = useState<LocalModelDiagnostics | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function check() {
    setBusy(true);
    setError(null);
    try {
      setResult(await getLocalDiagnostics(modelPath));
    } catch (e) {
      setError(e instanceof Error ? e.message : String(e));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="local-diagnostics">
      <button type="button" onClick={check} disabled={busy}>
        {busy ? "Checking…" : "Check readiness"}
      </button>

      {error && <p className="error">{error}</p>}

      {result && (
        <ul className="diagnostics-list">
          <li>
            llama-cpp-python: {result.llama_cpp_installed ? "installed" : "not installed"}
          </li>
          <li>Detected GPU backend: {result.gpu_backend}</li>
          <li>Model file: {result.model_exists ? "found" : "not found"}</li>
          {result.model_size_gb !== null && <li>Model size: {result.model_size_gb} GB</li>}
          {result.total_ram_gb !== null && <li>Total system RAM: {result.total_ram_gb} GB</li>}
          {result.quantization_hint && <li>Quantization: {result.quantization_hint}</li>}
        </ul>
      )}
      {result?.sizing_warning && <p className="hint warning">{result.sizing_warning}</p>}
    </div>
  );
}
