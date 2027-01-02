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
because it downloads the speech model (about 480 MB) and MongoDB.

Saved records stay on your computer, in `database/records`. They are not encrypted and Git ignores them. To remove them all,
stop the app and delete that folder. To use your own MongoDB instead:

```bash
MONGO_URL=mongodb://127.0.0.1:27017/voice_to_case ./start.sh
```

## How a record is built

| Step | Where | What it does |
|---|---|---|
| Speech to text | `backend/speech.py` | Reads any browser audio format and splits recordings over 28 seconds at quiet moments |
| Medicine names | `backend/drug_names.py` | Fixes misspelled names ("azifromycin") and lists each fix to check. For other names it suggests up to three that sound alike, and you choose |
| Conditions | `backend/ner/`, `backend/vocabulary.py`, `backend/conditions.txt` | Custom spaCy model, backed by everyday terms and about 20,000 names from two public lists |
| Status of each condition | `backend/symptom_status.py` | Present, not certain, denied, past or a relative's. "If the fever comes back" is not recorded |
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

### Speech, on long natural visits

57 acted visits from PriMock57, each with the doctor and the patient recorded apart: 114 recordings and about 85,000 words
(`python evaluation/evaluate_visits.py`):

| | Doctors | Patients | Both |
|---|---|---|---|
| Words wrong | 9.1% | 14.0% | 11.1% |
| Medicines heard | 61 of 74 | 46 of 68 | 107 of 142 (75%) |

Work for one minute of audio on an M1 Mac: 4.7 s.

Do not compare this table with the one above. There, every "um" and every spelling, such as "ok" for "okay", counts as a
mistake. Counted that way, 16.8% of the words in these visits are wrong, against 13.8% above. Medicines are matched
differently too. The first scoring gave 13.8% and 101 of 142, before spellings and "thyroxine" for levothyroxine were treated fairly.

Six medicines were heard that are not in that recording's transcript. The most common differences: the → a (22), 's → is (19), ten → 10 (14), a → the (14), yep → yeah (13), k → okay (10),
a and e → ae (9), fit and → fitting (8), you → we (8), it's → is (8). None of them is a medicine, so a good word score can
hide a wrong medicine: ibuprofen was missed 6 times, and lisinopril and clindamycin 3 times each.

**What this does not show.** The visits are acted, in Britain, with mostly common medicines and one speaker for each
recording. The 142 medicines are those the app's own rules find in the typed transcript, so one the rules do not know is never
counted as missed. In 2,173 places the typists could not make out the words, and anything heard there counts as wrong.
Finished records were not scored.

### Finished records, from speech

`python evaluation/volunteers.py` scores the whole record when people read 20 invented cases aloud
([how to take part](docs/VOLUNTEERS.md)). **No person has read them yet**, so there is no result to publish.

### Symptoms and the person, on new dictations

48 dictations, each with every symptom's status, were written before the milestone 2 code and run once when it was
finished (`python evaluation/fresh_milestone_2.py`):

| | Before milestone 2 | First result |
|---|---|---|
| Everything right | 2 of 48 | 19 of 48 |
| Present symptoms | 78 of 102 | 84 of 102 |
| Denied | 42 of 58 | 50 of 58 |
| Past | 0 of 12 | 10 of 12 |
| Not certain | 0 of 11 | 9 of 11 |
| A relative's | 0 of 16 | 15 of 16 |
| Wrongly recorded as present | 50 | 12 |
| Name, age, gender | 32, 30 and 48 of 48 | 40, 47 and 47 of 48 |

Six present symptoms were filed under a relative. In four, "on the left side" or "on the right side" was read as a side of
the family. After fixing five of the six and some name patterns, 26 of 48 are right and 9 are wrongly present. The test is no longer new, so the
first result is the one to trust. Most other mistakes are a missing word or a lost detail, such as "swelling" for "ankle
swelling", which this test counts as both a miss and a wrong entry.

**What this does not show.** An AI helper that had not opened the code wrote the cases. No doctor has checked the answers.
They are typed text with invented patients, and speech adds its own mistakes.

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
| Symptoms | precision 1.00, recall 0.91, F1 0.96 |
| Prescribed medicines | precision 0.83, recall 1.00, F1 0.91 |

Precision for medicines was 1.00 before milestone 1. "Continue X" and "Increase X" now count as prescribed, while this
older file expects the opposite. It also expects "likely pneumonia" among the symptoms, which the app now lists as not
certain.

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
cd database && npm test                          # against a real MongoDB with test data
cd frontend && npm test
```

## Limits

- It still makes serious mistakes. A patient's symptom can be filed under a relative when a relative gives the history.
  See [known issues](docs/KNOWN_ISSUES.md).
- English only. About half of the medicine names in real recordings are misheard.
- Terms outside the list depend on the small spaCy model. It sometimes lists a town or a surname as a symptom.
- There is no login or encryption. This is a student project, not for real patient data.

The two sample recordings use a synthetic voice and invented patients.
