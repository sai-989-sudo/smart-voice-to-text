# Voice to Case

Say a patient's case aloud and get a structured record to check and save.

![The app after a dictation](docs/app.png)

A React page records speech. NVIDIA's pretrained **Parakeet** model turns it into text. A **Flask** API pulls out
the name, age, gender, symptoms and medicines, using a custom **spaCy** model plus pattern rules. Risky medicines appear
under **Check these first**, with the words that caused the question. After you answer them, a **Node.js** API saves the
record in **MongoDB**.

## Built with

| Part | Used |
|---|---|
| Languages | Python, JavaScript (React), HTML, CSS |
| Speech model | NVIDIA Parakeet TDT 0.6b v2, run on your computer with sherpa-onnx |
| Text model | Custom spaCy model that finds conditions and medicines, trained on public medical text |
| Servers and storage | Flask, Node.js with Express, MongoDB with Mongoose |
| Tests | pytest, Vitest, the Node.js test runner |

## Run it

You need Python 3.10 to 3.14 and Node.js 22. MongoDB does not have to be installed.

```bash
./start.sh
```

Open <http://localhost:3000> and choose **Start recording**, or **Use the sample**. The first start takes a few minutes
because it downloads the speech model (about 480 MB) and a temporary MongoDB.

Records are deleted when you stop the app. To keep them, use your own MongoDB:

```bash
MONGO_URL=mongodb://127.0.0.1:27017/voice_to_case ./start.sh
```

## How a record is built

| Step | Where | What it does |
|---|---|---|
| Speech to text | `backend/speech.py` | Reads any browser audio format and splits recordings over 28 seconds at quiet moments |
| Medicine names | `backend/drug_names.py` | Fixes misspelled names ("azifromycin") and lists each fix to check. For other names it suggests up to three that sound alike, and you choose |
| Conditions and medicines | `backend/ner/`, `backend/vocabulary.py` | Custom spaCy model, backed by a list of everyday terms |
| Denied symptoms | `backend/nlp_pipeline.py` | "No fever but has a cough" records the cough only |
| Medicines | `backend/safety/` | Finds each medicine with its dose and status: prescribed, already taken, stopped, taken back, allergy or a relative's |
| Safety checks | `backend/safety/guard.py` | Asks about allergies, the same medicine twice, unlikely doses, unclear corrections and words that may be a misheard medicine |
| Storage | `database/` | Validates and saves the record |

## Results

### Speech, on real voices

300 recordings from 25 doctors and students in India, 53 minutes, each naming a medicine. None of these speakers was used
to choose the model (`python evaluation/evaluate_audio.py`, and `--model sherpa-onnx-whisper-base` for the old one):

| | Whisper base, before | Parakeet, now |
|---|---|---|
| Words wrong | 19.9% | 13.8% |
| Medicine names heard | 134 of 395 (34%) | 203 of 395 (51%) |
| After spelling repair | 134 of 395 | 204 of 395 (52%) |
| Work for one minute of speech, on an M1 Mac | 8.0 s | 4.7 s |

**What this does not show.** About half of the medicine names are still misheard, so every medicine must be checked. Many
recordings are a single brand name, which is harder than a full sentence. This counts words, not finished records.

### Medicines, on new dictations

36 dictations were written before the milestone 1 code, and run once when it was finished
(`python evaluation/fresh_milestone_1.py`):

| | First result |
|---|---|
| Every medicine, dose and warning right | 33 of 36 |
| Expected warnings raised | 17 of 17 |
| False warnings | 2, in 2 dictations |

The three failures: "Crocin 500" and "Calpol 500" lost their strength, and "Prescribed paracetamol instead" asks an
unneeded question. The first two were fixed afterwards, for every medicine said without "mg". The table keeps the first
result, because a test that has been fixed for is no longer a fair one.

**What this does not show.** The same author wrote the sentences and the code, and had read the safety code first. They
are typed text with invented patients. Two safety reviews with other sentences found serious mistakes that this test
would have missed. Those were fixed, so more must be expected.

### The whole record

Measured on 24 short dictations in `backend/evaluation/dictations.py`:

| Field | Result |
|---|---|
| Name, age, gender | 24 of 24 correct for each |
| Symptoms | precision 0.98, recall 0.94, F1 0.96 |
| Prescribed medicines | precision 0.83, recall 1.00, F1 0.91 |

Precision for medicines was 1.00 before milestone 1. "Continue X" and "Increase X" now count as prescribed, while this
older file expects the opposite.

**What these numbers do not show.** The dictations were written for this project, by the same author as the term list,
and scored as typed text. Real clinical speech will do worse.

### The spaCy model on its own

It learned from the team's 30 passages, 1,000 medical abstracts, sentences read by doctors and students, and invented
introductions and appointments. F1 on text it was not trained on (`python ner/train.py --evaluate`):

| | Conditions, before | now | Medicines, before | now |
|---|---|---|---|---|
| Spoken medical sentences, new speakers | 0.17 | 0.74 | 0.13 | 0.81 |
| Medical abstracts | 0.13 | 0.78 | 0.22 | 0.86 |

**What this does not show.** The model was retrained three times after the first score, to stop it listing names and
appointments as symptoms, so this test is no longer untouched. The first score was 0.72 and 0.80 on the spoken sentences. It still
lists a town as a symptom sometimes.

### Medicine safety checks, on conversations

One known error at a time was planted in 264 public conversations with their
real notes:

| Planted error | Caught |
|---|---|
| Wrong medicine | 218 of 218 |
| Wrong dose | 73 of 73 |
| Taken-back treatment recorded as active | 263 of 264 |
| Old dose kept after a correction | 263 of 264 |
| Examination written for a phone visit | 243 of 243 |
| Medicine swapped for a similar-sounding one | 40 of 44 |

The rules were tuned on the same conversations, and the planted errors use fixed phrases, so new data will score lower.
No clinician has reviewed it. Method and failures: [safety evaluation](backend/evaluation/SAFETY_EVALUATION.md).

## Develop it

[START_HERE.md](START_HERE.md) explains how to set up and work on this project. [ROADMAP.md](ROADMAP.md) lists what comes
next.

## Tests

```bash
cd backend && ../.venv/bin/python -m pytest      # includes audio to finished record
cd database && npm test                          # against a real temporary MongoDB
cd frontend && npm test
```

## Limits

- It still makes serious mistakes. "Her mother has diabetes" is recorded as the patient's diabetes, and only 9 of 17
  deliberately difficult sentences pass. Eight of them are the medicine sentences. See [known issues](docs/KNOWN_ISSUES.md).
- English only. About half of the medicine names in real recordings are misheard.
- Terms outside the list depend on the small spaCy model. It sometimes lists a town or a surname as a symptom.
- There is no login or encryption. This is a student project, not for real patient data.

The two sample recordings use a synthetic voice and invented patients.
