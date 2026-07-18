import type { ChartRecommendation } from "../types";

interface Props {
  recommendations: ChartRecommendation[];
  onPick: (recommendation: ChartRecommendation) => void;
}

export function RecommendedCharts({ recommendations, onPick }: Props) {
  if (recommendations.length === 0) return null;

  return (
    <div className="recommendations">
      <h3>Suggested charts</h3>
      <p className="hint">Click a suggestion to load it into the prompt, then edit or generate.</p>
      <ul className="recommendation-list">
        {recommendations.map((rec, i) => (
          <li key={i}>
            <button className="recommendation" onClick={() => onPick(rec)}>
              <span className={`kind-badge kind-${rec.kind}`}>
                {rec.kind === "cross" ? "cross-sheet" : rec.sheet}
              </span>
              {rec.prompt}
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}
