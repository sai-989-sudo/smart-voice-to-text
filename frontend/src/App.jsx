import { Fragment, useEffect, useState } from "react";
import { checkMedicines, deletePatient, listPatients, savePatient, transcribe } from "./api";
import RecordForm from "./RecordForm.jsx";
import SavedRecord from "./SavedRecord.jsx";
import useRecorder from "./useRecorder";

const clock = (s) => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;

const medicines = (patient, status) =>
  patient.medications
    .filter((m) => m.status === status)
    .map((m) => [m.name, m.dose, m.unit].filter(Boolean).join(" "))
    .join(", ") || "–";

export default function App() {
  const [result, setResult] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [patients, setPatients] = useState([]);
  const [opened, setOpened] = useState(null);
  const [savedName, setSavedName] = useState("");

  const attempt = async (action) => {
    setError("");
    try {
      await action();
      return true;
    } catch (err) {
      setError(err.message);
      return false;
    }
  };
  const refresh = async () => setPatients(await listPatients());

  useEffect(() => {
    attempt(refresh);
  }, []);

  // Closing or reloading the page would lose a record that is not saved yet
  useEffect(() => {
    if (!result) return;
    const warn = (event) => event.preventDefault();
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [result]);
  const mayReplace = () => !result || window.confirm("The record on the page is not saved. Replace it with a new one?");

  async function process(blob) {
    setBusy(true);
    setSavedName("");
    setResult(null);
    await attempt(async () => setResult({ ...(await transcribe(blob)), key: Date.now() }));
    setBusy(false);
  }

  const recorder = useRecorder(process, setError);

  // Returns new questions about medicines the person changed. The record is saved only when there are none.
  const save = async (record, alreadyAsked) => {
    let questions = [];
    await attempt(async () => {
      questions = (await checkMedicines(record.medications)).filter((check) => !alreadyAsked(check));
      if (questions.length) return;
      await savePatient(record);
      setResult(null);
      setSavedName(record.name);
      await refresh();
    });
    return questions;
  };

  return (
    <>
      <header>
        <h1>Voice to Case</h1>
        <p>Say the case aloud. Check the record. Save it.</p>
      </header>

      {error && <p role="alert" className="error">{error}</p>}

      <main>
        <section aria-label="Dictation">
          <h2>Dictation</h2>
          <button
            className={recorder.recording ? "record live" : "record"}
            disabled={busy}
            onClick={() => (recorder.recording ? recorder.stop() : mayReplace() && recorder.start())}
          >
            {recorder.recording ? `Stop (${clock(recorder.seconds)})` : "Start recording"}
          </button>
          <div className="alternatives">
            <label className="link">
              Choose an audio file
              <input
                type="file"
                accept="audio/*,video/webm"
                disabled={busy || recorder.recording}
                onChange={(e) => {
                  if (e.target.files[0] && mayReplace()) process(e.target.files[0]);
                  e.target.value = "";
                }}
              />
            </label>
            <button
              className="link"
              disabled={busy || recorder.recording}
              onClick={async () => mayReplace() && process(await (await fetch("/samples/dictation.wav")).blob())}
            >
              Use the sample
            </button>
          </div>
          {busy && <p role="status">Transcribing…</p>}
          {result && (
            <>
              <h3>Transcript</h3>
              <p className="transcript">{result.transcript}</p>
            </>
          )}
        </section>

        <section aria-label="Patient record">
          <h2>Patient record</h2>
          {result ? (
            <RecordForm key={result.key} result={result} onSave={save} />
          ) : (
            <p className="empty">The record appears here after a dictation.</p>
          )}
        </section>
      </main>

      <section aria-label="Saved records" className="saved">
        <h2>Saved records</h2>
        {savedName && <p role="status">Saved the record for {savedName}.</p>}
        {patients.length === 0 ? (
          <p className="empty">No records saved yet.</p>
        ) : (
          <div className="scroll">
            <table>
              <thead>
                <tr>
                  <th>Name</th><th>Age</th><th>Gender</th><th>Symptoms</th><th>Prescribed</th><th>Allergies</th><th></th>
                </tr>
              </thead>
              <tbody>
                {patients.map((p) => (
                  <Fragment key={p._id}>
                  <tr>
                    <td>
                      <button className="link" aria-expanded={opened === p._id}
                        onClick={() => setOpened(opened === p._id ? null : p._id)}>
                        {p.name}
                      </button>
                    </td>
                    <td>{p.age ?? "–"}</td>
                    <td>{p.gender ?? "–"}</td>
                    <td>{p.symptoms.join(", ") || "–"}</td>
                    <td>{medicines(p, "plan")}</td>
                    <td>{medicines(p, "allergy")}</td>
                    <td>
                      <button
                        className="link"
                        aria-label={`Delete ${p.name}`}
                        onClick={() =>
                          window.confirm(`Delete the record for ${p.name}?`) &&
                          attempt(async () => {
                            await deletePatient(p._id);
                            setSavedName("");
                            await refresh();
                          })
                        }
                      >
                        Delete
                      </button>
                    </td>
                  </tr>
                  {opened === p._id && <tr><td colSpan="7"><SavedRecord patient={p} /></td></tr>}
                  </Fragment>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
      <footer>Student project. Not for real patient data or medical decisions.</footer>
    </>
  );
}
