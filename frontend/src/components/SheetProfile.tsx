import type { WorkbookProfile } from "../types";

interface Props {
  profile: WorkbookProfile;
  activeSheet: string;
  onSelectSheet: (sheet: string) => void;
}

export function SheetProfile({ profile, activeSheet, onSelectSheet }: Props) {
  const sheet = profile.sheets[activeSheet];

  return (
    <div className="profile">
      <div className="sheet-tabs">
        {profile.sheet_names.map((name) => (
          <button
            key={name}
            className={name === activeSheet ? "tab active" : "tab"}
            onClick={() => onSelectSheet(name)}
          >
            {name}
          </button>
        ))}
      </div>

      <div className="sheet-meta">
        <span>{sheet.rows} rows</span>
        <span>{sheet.columns_count} columns</span>
        <span>{sheet.duplicate_rows} duplicate rows</span>
        <span>Quality: {sheet.quality_score}/100</span>
      </div>

      <table className="columns">
        <thead>
          <tr>
            <th>Column</th>
            <th>Role</th>
            <th>Type</th>
            <th>Missing</th>
            <th>Unique</th>
          </tr>
        </thead>
        <tbody>
          {sheet.columns.map((c) => (
            <tr key={c.name}>
              <td>{c.name}</td>
              <td>
                <span className={`role role-${c.role}`}>{c.role}</span>
              </td>
              <td>{c.dtype}</td>
              <td>
                {c.missing} ({c.missing_pct}%)
              </td>
              <td>{c.unique}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
