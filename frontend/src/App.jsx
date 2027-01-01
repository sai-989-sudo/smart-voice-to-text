import { useEffect, useState } from "react";
import { checkMedicines, deletePatient, listPatients, savePatient, transcribe } from "./api";
import RecordForm from "./RecordForm.jsx";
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

  async function process(blob) {
    setBusy(true);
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
            onClick={recorder.recording ? recorder.stop : recorder.start}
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
                  if (e.target.files[0]) process(e.target.files[0]);
                  e.target.value = "";
                }}
              />
            </label>
            <button
              className="link"
              disabled={busy || recorder.recording}
              onClick={async () => process(await (await fetch("/samples/dictation.wav")).blob())}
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
                  <tr key={p._id}>
                    <td>{p.name}</td>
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
                            await refresh();
                          })
                        }
                      >
                        Delete
                      </button>
                    </td>
                  </tr>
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
