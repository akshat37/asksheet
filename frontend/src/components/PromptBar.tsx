interface Props {
  value: string;
  onChange: (value: string) => void;
  onSubmit: (prompt: string) => void;
  busy: boolean;
}

export function PromptBar({ value, onChange, onSubmit, busy }: Props) {
  function submit() {
    const prompt = value.trim();
    if (prompt && !busy) onSubmit(prompt);
  }

  return (
    <div className="prompt-bar">
      <input
        type="text"
        placeholder="Describe the chart you want, e.g. bar chart of total sales by region"
        value={value}
        disabled={busy}
        onChange={(e) => onChange(e.target.value)}
        onKeyDown={(e) => e.key === "Enter" && submit()}
      />
      <button onClick={submit} disabled={busy || !value.trim()}>
        {busy ? "Generating…" : "Generate"}
      </button>
    </div>
  );
}
