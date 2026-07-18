import { useEffect, useRef } from "react";
// plotly.js-dist-min ships without types; treat as any.
// @ts-expect-error no type declarations for the dist bundle
import Plotly from "plotly.js-dist-min";
import type { StreamEvent } from "../types";

interface Props {
  result: Extract<StreamEvent, { type: "result" }> | null;
}

export function ChartView({ result }: Props) {
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const el = ref.current;
    if (!el || !result) return;

    if (result.format === "plotly") {
      Plotly.react(el, result.data.data, result.data.layout, {
        responsive: true,
        displaylogo: false,
      });
      return () => Plotly.purge(el);
    }
  }, [result]);

  if (!result) return null;

  if (result.format === "image") {
    // Static fallback: image retains browser zoom/pan.
    return (
      <div className="chart-view">
        <img className="static-chart" src={result.data} alt="Static chart fallback" />
      </div>
    );
  }

  return <div className="chart-view" ref={ref} />;
}
