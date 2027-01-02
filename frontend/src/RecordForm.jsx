import { useState } from "react";
import Facts from "./Facts.jsx";
import Photos, { PHOTOS_ALL, PHOTOS_EACH, shrink } from "./Photos.jsx";
import { places } from "./Transcript.jsx";

export const LISTS = {
  symptoms: "Symptoms",
  uncertain_symptoms: "Not certain",
  denied_symptoms: "Symptoms denied",
  past_symptoms: "In the past",
  family_history: "Family history",
};
export const STATUSES = {
  plan: "Prescribed",
  current: "Already takes",
  stopped: "Stopped",
  historical: "Taken in the past",
  retracted: "Taken back",
  allergy: "Allergy",
  negated: "Does not take",
  hypothetical: "Only if needed, or discussed",
  family: "A relative's",
  mentioned: "Mentioned only",
};
const NOT_TAKEN = ["allergy", "family"];
// A patient's word cannot be proved here. The record can say how each fact is known
export const SOURCES = {
  told: "Only told, not checked",
  seen: "Seen in writing: strip, bottle or prescription",
  records: "Found in clinic or pharmacy records",
};
export const TOLD = ["current", "stopped", "historical", "allergy"];
const toList = (text) => text.split(",").map((item) => item.trim()).filter(Boolean);
// "5 to 10 mg" and "5-10 mg" give no dose: the person types which one
const heardDose = (text = "") => {
  const [, before, dose = "", unit = ""] = text.match(/(?:^|(\S+)\s+)(\d[\d,]*(?:\.\d+)?)\s*(mg|mcg|g|ml|units)$/i) ?? [];
  return /^(to|or|and|point|-|–|\/)$|^\d/i.test(before) ? {} : { dose: dose.replaceAll(",", ""), unit: unit.toLowerCase() };
};
const empty = { dose: "", unit: "", frequency: "", duration: "", reaction: "", source: "told", photos: [] };

export default function RecordForm({ result, onSave, onShow }) {
  const { insights, transcript, questions = [] } = result;
  const [checks, setChecks] = useState(result.checks);
  const [saving, setSaving] = useState(false);
  const [adding, setAdding] = useState(0); // photos still being made smaller
  const [answers, setAnswers] = useState({});
  const [name, setName] = useState(insights.name ?? "");
  // `said` keeps the first name, so a question still finds its medicine after the name is edited
  const [rows, setRows] = useState(() =>
    insights.medications.map((m, id) => ({ source: "told", photos: [], ...m, id, said: m.name, removed: false })));

  const change = (id, values) => setRows((all) => all.map((r) => (r.id === id ? { ...r, ...values } : r)));
  const add = (name, status, heard) => {
    const id = rows.length;
    setRows([...rows, { ...empty, ...heardDose(heard), id, name, status, removed: false }]);
    return id;
  };
  async function addPhotos(id, files) {
    const row = rows.find((r) => r.id === id);
    const all = rows.reduce((sum, r) => sum + (r.removed ? 0 : r.photos.length), 0);
    const room = Math.min(PHOTOS_EACH - row.photos.length, PHOTOS_ALL - all);
    const problems = files.length > room ? [`Only ${room} more could be added: ${PHOTOS_EACH} for a medicine, ${PHOTOS_ALL} for a record.`] : [];
    setAdding((n) => n + 1);
    const added = [];
    for (const file of files.slice(0, room)) {
      try {
        added.push(await shrink(file));
      } catch {
        problems.push(`${file.name} could not be opened. Use a JPEG or PNG picture.`);
      }
    }
    setRows((now) => now.map((r) => (r.id === id ? { ...r, photos: [...new Set([...r.photos, ...added])], photoProblem: problems.join(" ") } : r)));
    setAdding((n) => n - 1);
  }
  const answer = (index, value) => setAnswers((all) => ({ ...all, [index]: value }));

  const rowFor = (name) => {
    const same = rows.filter((r) => r.said === name || r.name.trim().toLowerCase() === name);
    return same.find((r) => !NOT_TAKEN.includes(r.status)) ?? same[0];
  };
  // An answer is given with a button, or by removing the medicine that the question is about
  const answerTo = (check, index) => {
    if (check.code === "name_check" && name.trim() && name.trim() !== insights.name) {
      return { text: `Changed to ${name.trim()}`, undo: () => setName(insights.name) };
    }
    const allergy = check.code === "allergy_check" && rows.find((r) => r.status === "allergy" && !r.removed && r.name.trim());
    if (allergy) return { text: `Allergy: ${allergy.name}`, undo: () => change(allergy.id, { removed: true }) };
    const gone = (check.names ?? []).map(rowFor).find((r) => r?.removed);
    if (gone) return { text: `Removed ${gone.said}`, undo: () => change(gone.id, { removed: false }) };
    const given = answers[index];
    if (!given || rows[given.row]?.removed) return null;
    return {
      text: given.row === undefined ? given.text : `Added ${rows[given.row].name}`,
      undo: () => {
        answer(index, undefined);
        if (given.row !== undefined) change(given.row, { removed: true });
      },
    };
  };

  const items = checks.map((check, index) => ({ check, index, answer: answerTo(check, index) }));
  const risky = items.filter(({ check }) => check.severity === "high");
  const sound = items.filter(({ check }) => check.code === "sound_problem");
  const notes = items.filter((item) => item.check.severity !== "high" && !sound.includes(item));
  const open = risky.filter((item) => !item.answer).length;
  const unsaid = new Set(questions.map((q) => q.field));
  const extra = questions.filter((q) => !q.field);
  const unchecked = rows.filter((r) => !r.removed && TOLD.includes(r.status) && r.source === "told").length;

  async function submit(event) {
    event.preventDefault();
    if (open || adding) return;
    const form = new FormData(event.target);
    const hasAllergy = rows.some((r) => r.status === "allergy" && !r.removed);
    const record = {
      name: form.get("name"),
      age: form.get("age") === "" ? null : Number(form.get("age")),
      gender: form.get("gender") || null,
      transcript,
      medications: rows.filter((r) => !r.removed).map(({ name, dose, unit, frequency, duration, status, source, reaction, last_taken, photos }) => ({
        name, dose: dose === "" || dose === null ? null : Number(dose), unit, frequency, duration, status,
        source: TOLD.includes(status) ? source : null, reaction: status === "allergy" ? reaction : undefined,
        last_taken: status === "current" ? last_taken?.trim() || null : undefined,
        photos: photos.map((photo) => photo.split(",")[1]), // without "data:image/jpeg;base64"
      })),
      background: [
        // never beside a recorded allergy, which the person can also add by hand
        ...items.filter(({ check }) => !hasAllergy && ["allergy_check", "no_allergy"].includes(check.code))
          .map(({ check, answer: given }) => ({
            topic: "Allergies", answer: check.code === "no_allergy" ? "None known" : given.text === "Not asked" ? null : given.text,
          })),
        ...questions.map(({ topic, field }) => ({ topic, answer: form.get(field ?? `asked ${topic}`).trim() || null })),
      ],
      checks: items.map(({ check, answer: given }) => ({
        code: check.code, severity: check.severity, message: check.message, evidence: check.evidence, answer: given?.text,
      })),
    };
    for (const field of Object.keys(LISTS)) record[field] = toList(form.get(field));
    // The same question about the same medicines as they are named now is not asked twice
    const key = (check) => [check.code, ...(check.names ?? []).map((n) => rowFor(n)?.name.trim().toLowerCase() ?? n).sort()].join("|");
    const asked = new Set(checks.map(key));
    setSaving(true);
    const more = await onSave(record, (check) => asked.has(key(check)));
    setChecks((all) => [...all, ...more]);
    setSaving(false);
  }

  return (
    <form onSubmit={submit}>
      {items.length > 0 && (
        <section className="check wide" aria-label="Check these first">
          {sound.map(({ check, index }) => <p key={index}><strong>{check.message}</strong></p>)}
          {risky.length > 0 && <h3>Check these first</h3>}
          <ul>
            {risky.map(({ check, index, answer: given }) => (
              <li key={index}>
                <Question check={check} transcript={transcript} onShow={onShow} />
                {given ? (
                  <p className="answer">
                    {given.text} <button type="button" className="link" onClick={given.undo}>Undo</button>
                  </p>
                ) : check.code === "name_check" ? (
                  <div className="choices">
                    <button type="button" onClick={() => answer(index, { text: "Name is correct" })}>Name is correct</button>
                    <span>or correct it in the Name field below.</span>
                  </div>
                ) : check.code === "allergy_check" ? (
                  <Allergy onAdd={(name) => add(name, "allergy")} onAnswer={(text) => answer(index, { text })} />
                ) : check.names ? (
                  <div className="choices">
                    <button type="button" onClick={() => answer(index, { text: "Correct, kept" })}>Correct, keep it</button>
                    {check.names.map((name) => rowFor(name) && (
                      <button type="button" className="remove" key={name}
                        onClick={() => change(rowFor(name).id, { removed: true })}>
                        Remove {name}
                      </button>
                    ))}
                  </div>
                ) : (
                  <Missing
                    close={check.close ?? []}
                    onAdd={(name) => answer(index, { row: add(name, check.status ?? "mentioned", check.evidence) })}
                    onDismiss={() => answer(index, { text: "Not a medicine" })}
                  />
                )}
              </li>
            ))}
          </ul>
          {notes.length > 0 && <h3>Also noted</h3>}
          <ul>
            {notes.map(({ check, index }) => <li key={index}><Question check={check} transcript={transcript} onShow={onShow} /></li>)}
          </ul>
        </section>
      )}
      <label className="wide">
        Name
        <input name="name" required value={name} onChange={(e) => setName(e.target.value)} />
      </label>
      <label>
        Age
        <input name="age" type="number" min="0" max="120" defaultValue={insights.age ?? ""} />
      </label>
      <label>
        Gender
        <select name="gender" defaultValue={insights.gender ?? ""}>
          <option value="">Not stated</option>
          <option value="female">Female</option>
          <option value="male">Male</option>
          <option value="other">Other</option>
        </select>
      </label>
      {Object.entries(LISTS).map(([field, label]) => (
        <label key={field} className="wide">
          {label}
          <input name={field} defaultValue={(insights[field] ?? []).join(", ")}
            placeholder={unsaid.has(field) ? "Not mentioned yet" : undefined} />
        </label>
      ))}
      <h3 className="wide">Medicines</h3>
      {unchecked > 0 && (
        <p className="wide hint">
          {unchecked === 1 ? "1 medicine or allergy is" : `${unchecked} medicines or allergies are`} known only from what was
          said. Ask to see the strip, bottle or old prescription, then change “How is it known”.
        </p>
      )}
      {rows.some((r) => !r.removed) && (
        <p className="wide hint">Photos stay on this computer. Do not add one that shows a patient’s name.</p>
      )}
      {rows.filter((r) => !r.removed).map((row) => (
        <Medicine key={row.id} row={row} busy={adding > 0} onChange={(values) => change(row.id, values)}
          onPhotos={(files) => addPhotos(row.id, files)} />
      ))}
      <button type="button" className="link wide" onClick={() => add("", "plan")}>Add a medicine</button>
      {extra.length > 0 && (
        <section className="wide ask" aria-label="Not mentioned yet">
          <h3>Not mentioned yet</h3>
          <p className="hint">Ask if it matters for this patient. An empty answer is saved as “Not asked”.</p>
          {extra.map(({ topic, question }) => (
            <label key={topic}>{question}<input name={`asked ${topic}`} placeholder="Not asked" /></label>
          ))}
        </section>
      )}
      <div className="wide finish">
      {open > 0 && (
        <p className="answer" id="blocked">
          Answer {open} {open === 1 ? "item" : "items"} under “Check these first” to save.
        </p>
      )}
      <button disabled={saving || adding > 0 || open > 0} aria-describedby={open ? "blocked" : undefined}>Save record</button>
      </div>
    </form>
  );
}

function Question({ check, transcript, onShow }) {
  const found = check.evidence && places(transcript, [check.evidence]).length > 0;
  return (
    <p>
      {check.message}
      {check.evidence && !check.message.includes(check.evidence) && <small> Heard: “{check.evidence}”</small>}
      {found && <> <button type="button" className="link" onClick={() => onShow(check.evidence)}>Show the words</button></>}
    </p>
  );
}

function Allergy({ onAdd, onAnswer }) {
  const [name, setName] = useState("");
  return (
    <div className="choices">
      <button type="button" onClick={() => onAnswer("None known, asked")}>Asked: none known</button>
      <input aria-label="Allergic to" placeholder="Allergic to…" value={name}
        onChange={(e) => setName(e.target.value)} onKeyDown={(e) => e.key === "Enter" && e.preventDefault()} />
      <button type="button" disabled={!name.trim()} onClick={() => onAdd(name.trim())}>Add allergy</button>
      <button type="button" className="quiet" onClick={() => onAnswer("Not asked")}>Not asked</button>
    </div>
  );
}

function Missing({ close, onAdd, onDismiss }) {
  const [name, setName] = useState("");
  return (
    <div className="choices">
      {close.map((option) => (
        <button type="button" key={option} onClick={() => onAdd(option)}>It was {option}</button>
      ))}
      <input aria-label="Correct medicine name" placeholder="Correct medicine name" value={name}
        onChange={(e) => setName(e.target.value)} onKeyDown={(e) => e.key === "Enter" && e.preventDefault()} />
      <button type="button" disabled={!name.trim()} onClick={() => onAdd(name.trim())}>Add it</button>
      <button type="button" className="remove" onClick={onDismiss}>Not a medicine</button>
    </div>
  );
}

function Medicine({ row, busy, onChange, onPhotos }) {
  const notSaid = [["dose", "dose"], ["frequency", "how often"], ["duration", "how long"]]
    .filter(([key]) => !row[key]).map(([, label]) => label);
  const field = (key, label, props) => (
    <label>
      {label}
      <input value={row[key] ?? ""} onChange={(e) => onChange({ [key]: e.target.value })} {...props} />
    </label>
  );
  return (
    <fieldset className={`wide medicine ${row.status === "allergy" ? "allergy" : ""}`}>
      <legend>{row.name || "New medicine"}{row.contains?.length > 0 && ` (may contain ${row.contains.join(", ")})`}</legend>
      {field("name", "Medicine", { required: true })}
      <label>
        Status
        <select value={row.status} onChange={(e) => onChange({ status: e.target.value })}>
          {Object.entries(STATUSES).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
        </select>
      </label>
      {row.status === "allergy" ? (
        field("reaction", "What happened", { placeholder: "Rash, swelling…" })
      ) : (
        <>
          {field("dose", "Dose", { type: "number", min: 0, step: "any" })}
          {field("unit", "Unit")}
          {field("frequency", "How often")}
          {field("duration", "How long")}
          {row.status === "current" && field("last_taken", "Last taken", { placeholder: "Not asked" })}
        </>
      )}
      {TOLD.includes(row.status) && (
        <label className={["allergy", "current"].includes(row.status) ? undefined : "wide"}>
          How is it known
          <select value={row.source} onChange={(e) => onChange({ source: e.target.value })}>
            {Object.entries(SOURCES).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </select>
        </label>
      )}
      {row.status === "plan" && notSaid.length > 0 && <p className="wide hint">Not said: {notSaid.join(", ")}</p>}
      <div className="wide">
        <Photos sources={row.photos} name={row.name} onRemove={(src) => onChange({ photos: row.photos.filter((p) => p !== src) })} />
        {row.photos.length < PHOTOS_EACH && (
          <label className="link">
            Add photo
            <input type="file" accept="image/*" multiple disabled={busy} aria-label={`Add photo of ${row.name || "the medicine"}`}
              onChange={(e) => {
                const files = [...e.target.files];
                e.target.value = "";
                if (files.length) onPhotos(files);
              }} />
          </label>
        )}
        {row.photoProblem && <p role="alert" className="problem">{row.photoProblem}</p>}
      </div>
      {row.name.trim() && <Facts key={`${row.name} ${row.dose}`} name={row.name.trim()} dose={row.dose} />}
      <button type="button" className="link" onClick={() => onChange({ removed: true })}>Remove {row.name}</button>
    </fieldset>
  );
}
