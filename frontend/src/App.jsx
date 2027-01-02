import { Fragment, useEffect, useRef, useState } from "react";
import { checkMedicines, deletePatient, listPatients, listen, savePatient, transcribe } from "./api";
import RecordForm from "./RecordForm.jsx";
import SavedRecord from "./SavedRecord.jsx";
import Transcript from "./Transcript.jsx";
import useRecorder from "./useRecorder";

const clock = (s) => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;

const medicines = (patient, status) =>
  patient.medications
    .filter((m) => m.status === status)
    .map((m) => [m.name, m.dose, m.unit].filter(Boolean).join(" "))
    .join(", ") || "–";

const allergies = (patient) => {
  const named = medicines(patient, "allergy");
  return named === "–" ? patient.background?.find((b) => b.topic === "Allergies")?.answer ?? "Not asked" : named;
};

const STEPS = ["Speak", "Check", "Save"];

export default function App() {
  const [result, setResult] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [patients, setPatients] = useState([]);
  const [opened, setOpened] = useState(null);
  const [savedName, setSavedName] = useState("");
  const [shown, setShown] = useState(""); // the words behind a question, marked in the transcript
  const [live, setLive] = useState("");
  const [sound, setSound] = useState(null);
  const sending = useRef(false);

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

  useEffect(() => () => sound && URL.revokeObjectURL?.(sound), [sound]);

  async function process(blob) {
    setBusy(true);
    setSavedName("");
    setResult(null);
    setShown("");
    setSound(URL.createObjectURL?.(blob) ?? null);
    await attempt(async () => setResult({ ...(await transcribe(blob)), key: Date.now() }));
    setBusy(false);
  }

  // Transcribes while the person speaks, so that little is left to do after Stop. If it fails, Stop does all of it.
  async function follow(blob) {
    if (sending.current) return;
    sending.current = true;
    try {
      setLive((await listen(blob)).transcript);
    } catch {
      // the finished recording is sent anyway
    } finally {
      sending.current = false;
    }
  }

  const recorder = useRecorder(process, setError, follow);
  const step = result ? 1 : savedName ? 2 : 0;

  // Returns new questions about medicines the person changed. The record is saved only when there are none.
  const save = async (record, alreadyAsked) => {
    let questions = [];
    await attempt(async () => {
      questions = (await checkMedicines(record.medications)).filter((check) => !alreadyAsked(check));
      if (questions.length) return;
      await savePatient(record);
      setResult(null);
      setSound(null);
      setSavedName(record.name);
      await refresh();
    });
    return questions;
  };

  return (
    <>
      <header>
        <h1>Voice to Case</h1>
        <ol className="steps">
          {STEPS.map((name, i) => <li key={name} aria-current={i === step ? "step" : undefined}>{name}</li>)}
        </ol>
      </header>

      {error && <p role="alert" className="error">{error}</p>}

      <main className={result ? "checking" : undefined}>
        <section aria-label="Dictation" className="dictation">
          <h2>Dictation</h2>
          {/* two buttons, so that a double click on Start cannot also stop the recording */}
          <div className="record">
            <button
              disabled={busy || recorder.recording}
              onClick={async () => {
                if (!mayReplace()) return;
                setLive("");
                if (!(await recorder.start())) return; // the record on the page stays when the microphone fails
                setResult(null);
                setSavedName("");
              }}
            >
              Start recording
            </button>
            <button className="stop" disabled={!recorder.recording} onClick={recorder.stop}>
              {recorder.recording ? `Stop (${clock(recorder.seconds)})` : "Stop"}
            </button>
          </div>
          <p className="mic" role="status">
            {recorder.recording ? "The microphone is on." : "The microphone is off. It turns on only when you press Start recording."}
          </p>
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
          {busy && <Waiting />}
          {recorder.recording && live && <p className="transcript">{live} …</p>}
          {!result && !busy && (
            <div className="say">
              <h3>What to say</h3>
              <ul>
                <li>Name, age, and male or female</li>
                <li>The problem, and since when</li>
                <li>Allergies, and medicines taken now</li>
                <li>Past illness, and illness in the family</li>
                <li>What you prescribe: dose, how often, how long</li>
              </ul>
            </div>
          )}
          {result && (
            <>
              <h3>What was heard</h3>
              {sound && <audio controls src={sound} aria-label="Listen to the recording" />}
              <Transcript text={result.transcript} insights={result.insights} shown={shown} />
            </>
          )}
        </section>

        <section aria-label="Patient record">
          <h2>Patient record</h2>
          {result ? (
            <RecordForm key={result.key} result={result} onSave={save} onShow={setShown} />
          ) : (
            <p className="empty">Record a case, and it is filled in here for you to check.</p>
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
                    <td>{allergies(p)}</td>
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

function Waiting() {
  const [seconds, setSeconds] = useState(0);
  useEffect(() => {
    const timer = setInterval(() => setSeconds((s) => s + 1), 1000);
    return () => clearInterval(timer);
  }, []);
  return (
    <div className="waiting">
      <p role="status">Writing down what was said…</p>
      <progress aria-label="Writing down what was said" />
      {seconds > 1 && <small>{seconds} seconds</small>}
    </div>
  );
}
