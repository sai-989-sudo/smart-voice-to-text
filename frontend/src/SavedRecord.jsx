import { LISTS, STATUSES } from "./RecordForm.jsx";

// Everything that was saved, to read only
export default function SavedRecord({ patient }) {
  const answered = patient.checks.filter((check) => check.answer);
  return (
    <div className="opened">
      <dl>
        {Object.entries(LISTS).map(([field, label]) => (
          <div key={field}><dt>{label}</dt><dd>{(patient[field] ?? []).join(", ") || "–"}</dd></div>
        ))}
        <div><dt>Saved</dt><dd>{new Date(patient.createdAt).toLocaleString()}</dd></div>
      </dl>
      <h3>Medicines</h3>
      {patient.medications.length === 0 && <p>None</p>}
      <ul>
        {patient.medications.map((m, i) => (
          <li key={i}>
            {STATUSES[m.status]}: {[m.name, m.dose, m.unit, m.frequency, m.duration].filter(Boolean).join(" ")}
          </li>
        ))}
      </ul>
      {answered.length > 0 && <h3>Checked before saving</h3>}
      <ul>{answered.map((check, i) => <li key={i}>{check.message} <strong>{check.answer}</strong></li>)}</ul>
      <h3>Transcript</h3>
      <p>{patient.transcript}</p>
    </div>
  );
}
