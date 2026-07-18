import type { Relationship } from "../types";

interface Props {
  relationships: Relationship[];
}

const CARDINALITY_LABEL: Record<Relationship["cardinality"], string> = {
  one_to_one: "1 : 1",
  one_to_many: "1 : many",
  many_to_one: "many : 1",
  many_to_many: "many : many",
};

export function RelationshipsView({ relationships }: Props) {
  if (relationships.length === 0) return null;

  return (
    <div className="relationships">
      <h3>Detected relationships</h3>
      <p className="hint">
        Heuristic joins inferred from column names and overlapping values. Review the
        confidence and overlap before relying on a join in a generated chart.
      </p>
      <table className="relationships-table">
        <thead>
          <tr>
            <th>Left</th>
            <th>Right</th>
            <th>Cardinality</th>
            <th>Confidence</th>
            <th>Overlap</th>
          </tr>
        </thead>
        <tbody>
          {relationships.map((r, i) => (
            <tr key={i}>
              <td>
                {r.left_sheet}.{r.left_column}
              </td>
              <td>
                {r.right_sheet}.{r.right_column}
              </td>
              <td>{CARDINALITY_LABEL[r.cardinality]}</td>
              <td>{Math.round(r.confidence * 100)}%</td>
              <td>
                {Math.round(r.overlap * 100)}% ({r.overlap_count})
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
