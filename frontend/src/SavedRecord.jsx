import Facts from "./Facts.jsx";
import Photos from "./Photos.jsx";
import { LISTS, SOURCES, STATUSES } from "./RecordForm.jsx";

// Everything that was saved, to read only
export default function SavedRecord({ patient }) {
  const answered = patient.checks.filter((check) => check.answer);
  const notAsked = new Set((patient.background ?? []).filter((b) => b.answer === null).map((b) => b.topic));
  return (
    <div className="opened">
      <dl>
        {Object.entries(LISTS).map(([field, label]) => (
          <div key={field}><dt>{label}</dt><dd>{(patient[field] ?? []).join(", ") || (notAsked.has(label) ? "Not asked" : "–")}</dd></div>
        ))}
        {(patient.background ?? []).filter(({ topic }) => !Object.values(LISTS).includes(topic)).map(({ topic, answer }) => (
          <div key={topic}><dt>{topic}</dt><dd>{answer ?? "Not asked"}</dd></div>
        ))}
        <div><dt>Saved</dt><dd>{new Date(patient.createdAt).toLocaleString()}</dd></div>
      </dl>
      <h3>Medicines</h3>
      {patient.medications.length === 0 && <p>None</p>}
      <ul>
        {patient.medications.map((m, i) => (
          <li key={i}>
            {STATUSES[m.status]}: {[m.name, m.dose, m.unit, m.frequency, m.duration].filter(Boolean).join(" ")}
            {m.reaction && `, ${m.reaction}`}
            {m.last_taken !== undefined && `, last taken: ${m.last_taken ?? "not asked"}`}
            {m.source && <small> {SOURCES[m.source]}</small>}
            {m.photos?.length > 0 && <Photos sources={m.photos.map((id) => `/api/photos/${id}`)} name={m.name} />}
            <Facts name={m.name} dose={m.dose} />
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
