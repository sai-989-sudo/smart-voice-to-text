# Roadmap

Eight milestones, each useful on its own. Do them in order, one at a time, each on its own branch.

A milestone is finished only when all five are true:

1. Its checks below pass, and every earlier test still passes.
2. README.md shows the new result, including what the result does not prove.
3. The app was tried by hand with a real voice.
4. The owner can explain the change without looking at the code.
5. Every button, error message and saved record was tried in the running app, at computer and phone width.

| | Milestone | Size | What a user notices |
|---|---|---|---|
| 0 | Working app | done | Speak, check, save |
| 1 | Connect the safety checks | built, tried with computer voices only; needs a real voice | "Check these first" appears above the record |
| 2 | Get the record right | built, tried with a computer voice only; needs a real voice | Far fewer wrong entries |
| 3 | Measure real speech | scored on 25 real speakers and 57 acted visits; finished records still need three volunteers (docs/VOLUNTEERS.md) | An honest score on real voices |
| 4 | Hear better | built, scored on recordings set aside; needs a real voice by hand | Fewer misheard medicines, and no long wait after Stop |
| 5 | Show the evidence | started: words highlighted, whole recording can be replayed, source of each medicine | Click any entry to see and hear the source |
| 6 | Doctor and patient conversations | large | Record a whole visit, get a checked visit note |
| 7 | Hindi and Telugu, and a patient summary | large | Works in the languages a clinic uses |
| 8 | Ready to show | medium | A public demo and a short report |

---

## 1. Connect the safety checks

**Why.** The strongest part of this project is already written in `backend/safety/`, but the app does not use it.

**Build**
- Make one path from transcript to record. `safety/` decides everything about medicines, and `nlp_pipeline.py` keeps
  name, age, gender and symptoms.
- Teach `safety/extract.py` dictation without speaker tags: "Prescribed X", "Start X", "Take X" from one speaker is a plan.
- Give each medicine its dose, unit, frequency, duration and status. Update the record form and the database with it.
- Add a **Check these first** panel above the form: high-risk items first, one plain sentence each, with **Correct** and
  **Remove** buttons. Saving is blocked until each high-risk item is answered. Save the answers with the record.
- Raise "sound-alike" warnings only with a second reason, because today they appear on correct medicines.

**Check**
- The eight medicine cases in `evaluation/hard_cases.py` pass.
- `evaluation/safety_eval.py` is no worse than `evaluation/safety_results.md`.
- A new fair test ([how](docs/DATA.md)) of at least 30 dictations reports warnings caught and false warnings.

**Be able to explain:** how the app tells "stop", "start" and "actually, scratch that" apart, and why rules were chosen
over a language model.

## 2. Get the record right

**Why.** "Her mother has diabetes" is recorded as the patient's diabetes. One such mistake ends trust in the whole record.

**Build**
- Give every symptom a status: present, denied, past, uncertain or family. Only present ones go under Symptoms. Show the
  others in their own place.
- Settle a question by the answer that follows it.
- Fix the name and age patterns that miss.
- Widen the symptom list from a public source with a clear licence, not by hand. Keep the source in `docs/DATA.md`.

**Check**
- All of `evaluation/hard_cases.py` passes.
- `evaluation/evaluate.py` does not drop.
- A new fair test of at least 40 dictations, reported for each status.

**Be able to explain:** precision against recall, and which one matters more here.

## 3. Measure real speech

**Why.** Most scores still come from typed text. Nobody should trust a voice product tested on typing.

**Build**
- `evaluation/evaluate_audio.py`: word error rate, medicine-name recall, and correctness of the final record.
- Set A: PriMock57, 57 acted consultations with real voices (`docs/DATA.md` says how to download them).
- Set B: at least 20 dictations of invented cases, recorded by three or more people, including Indian accents. Ask each
  person for written permission, and do not publish the recordings without it.
- Report speed: seconds of work for each minute of audio.

**Check**
- README.md shows results for both sets, with the ten most common mishearings.

**Be able to explain:** why word error rate can look good while the medicine name is wrong.

## 4. Hear better

**Why.** The sample recording already turns "paracetamol" into "paris etymol".

**Build**
- Compare Whisper base, small and a larger model on the milestone 3 sets, for accuracy and speed. Choose with data.
- Extend `drug_names.py` from 72 names to the 1,780 generic names and the brands in `safety/`, without new false fixes.
- Warn before transcribing when the audio is too quiet, clipped or noisy.
- Optional: run a second speech model and flag medicines on which the two disagree.

**Check**
- Medicine-name recall improves on both sets, and false corrections on ordinary English stay at zero on the test text.

**Be able to explain:** the trade between model size, speed and accuracy.

## 5. Show the evidence

**Why.** A person can check an entry in a second if they can see the words and hear the moment.

**Build**
- Keep the transcript position, and the time in the audio, of every entry.
- Selecting an entry highlights its words and plays about three seconds of audio.
- Store for each field: suggested by the app, changed by the user, or confirmed, with the time.

**Check**
- A test proves every entry in every sample points to text that contains it.
- Five people each review three records. Report the time taken and how many planted errors they find.

**Be able to explain:** why evidence for each entry is safer than one overall confidence score.

## 6. Doctor and patient conversations

**Why.** Most visits are conversations. This is also where the research shows other tools fail.

**Build**
- Separate the doctor from the patient, first with one recording each, then from a single recording.
- Draft a short visit note where every sentence is tied to the transcript.
- Run `audit_note` on that note: medicines never mentioned, old doses, retracted treatments, and an examination that
  could not have happened on a phone call.

**Check**
- Results on a held-out part of ACI-Bench and PriMock57 that was not used to write the rules.

**Be able to explain:** what a retracted treatment is, and how the app avoids recording it as given.

## 7. Hindi and Telugu, and a patient summary

**Why.** Many clinics speak in two languages in one sentence, with English medicine names.

**Build**
- Speech and record rules for Hindi and Telugu, including mixed sentences. A native speaker checks every word list.
- A plain summary for the patient in their own language, made only from confirmed entries.
- Teach-back: the patient repeats the plan and the app points out differences (`safety/teachback.py`).

**Check**
- Separate results for each language. A language is offered in the app only when its results are published.

**Be able to explain:** why results in one language say nothing about another.

## 8. Ready to show

**Build**
- One Docker command, and a public demo that uses sample audio and stores nothing.
- Sign-in and encryption before anyone can store a record.
- A two-minute video, and a four-page report: problem, method, results, failures.

**Check**
- Someone who has never seen the project runs it from the README in under ten minutes, without help.
- A language check: no claim of clinical safety anywhere.

---

## Not planned

Diagnosis or treatment advice, billing codes, hospital system integration, and use with real patients. The last one would
need clinical testing, privacy review and regulatory approval first.
