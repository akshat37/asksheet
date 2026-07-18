import { ChartView } from "./ChartView";
import type { StreamEvent } from "../types";

type Result = Extract<StreamEvent, { type: "result" }>;

export interface Turn {
  id: string;
  prompt: string;
  busy: boolean;
  logs: string[];
  code: string | null;
  result: Result | null;
  answer: string | null;
  insight: string | null;
  error: string | null;
}

export function ConversationTurn({ turn }: { turn: Turn }) {
  return (
    <div className="turn">
      <div className="turn-prompt">
        <span className="turn-prompt-label">You</span>
        <p>{turn.prompt}</p>
      </div>

      <div className="turn-response">
        {turn.busy && turn.logs.length === 0 && (
          <div className="turn-status">
            <span className="spinner" aria-hidden="true" />
            Thinking…
          </div>
        )}

        {turn.logs.length > 0 && (
          <ul className="logs">
            {turn.logs.map((l, i) => (
              <li key={i}>{l}</li>
            ))}
          </ul>
        )}

        {turn.error && <p className="error">{turn.error}</p>}

        {turn.answer && <p className="answer-text">{turn.answer}</p>}

        <ChartView result={turn.result} />

        {turn.insight && (
          <div className="insight-box">
            <span className="insight-label">Insight</span>
            <p>{turn.insight}</p>
          </div>
        )}

        {turn.code && (
          <details className="code-block">
            <summary>Generated Python</summary>
            <pre>{turn.code}</pre>
          </details>
        )}
      </div>
    </div>
  );
}
