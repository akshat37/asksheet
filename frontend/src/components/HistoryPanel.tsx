import { useEffect, useState } from "react";
import { getHistory } from "../api/ndjson";
import type { HistoryEntry, StreamEvent } from "../types";
import { ChartView } from "./ChartView";

type Result = Extract<StreamEvent, { type: "result" }>;

interface Props {
  sessionId: string;
  onClose: () => void;
}

function badge(entry: HistoryEntry): { label: string; className: string } {
  if (entry.error) return { label: "error", className: "history-badge-error" };
  if (entry.answer) return { label: "answer", className: "history-badge-answer" };
  if (entry.result) return { label: "chart", className: "history-badge-chart" };
  return { label: "…", className: "" };
}

function toChartResult(entry: HistoryEntry): Result | null {
  if (!entry.result) return null;
  if (entry.result.format === "plotly") {
    return {
      type: "result",
      format: "plotly",
      data: entry.result.data as { data: unknown[]; layout: object },
    };
  }
  return { type: "result", format: "image", data: entry.result.data as string };
}

export function HistoryPanel({ sessionId, onClose }: Props) {
  const [entries, setEntries] = useState<HistoryEntry[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [expandedId, setExpandedId] = useState<string | null>(null);

  useEffect(() => {
    getHistory(sessionId)
      .then(setEntries)
      .catch((e) => setError(e instanceof Error ? e.message : String(e)));
  }, [sessionId]);

  return (
    <div className="settings-panel history-panel">
      <div className="settings-header">
        <h3>Session history</h3>
        <button onClick={onClose}>Close</button>
      </div>

      {error && <p className="error">{error}</p>}
      {entries === null && !error && <p className="hint">Loading…</p>}
      {entries && entries.length === 0 && <p className="hint">No questions asked yet.</p>}

      {entries && entries.length > 0 && (
        <ul className="history-list">
          {entries
            .slice()
            .reverse()
            .map((entry) => {
              const b = badge(entry);
              const isOpen = expandedId === entry.id;
              return (
                <li key={entry.id} className="history-item">
                  <button
                    className="history-item-header"
                    onClick={() => setExpandedId(isOpen ? null : entry.id)}
                  >
                    <span className={`kind-badge ${b.className}`}>{b.label}</span>
                    <span className="history-prompt">{entry.prompt}</span>
                  </button>

                  {isOpen && (
                    <div className="history-item-body">
                      {entry.error && <p className="error">{entry.error}</p>}
                      {entry.answer && <p className="answer-text">{entry.answer}</p>}
                      {entry.result && <ChartView result={toChartResult(entry)} />}
                      {entry.insight && (
                        <div className="insight-box">
                          <span className="insight-label">Insight</span>
                          <p>{entry.insight}</p>
                        </div>
                      )}
                    </div>
                  )}
                </li>
              );
            })}
        </ul>
      )}
    </div>
  );
}
