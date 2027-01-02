# How it fits together

```mermaid
flowchart LR
  A[Speech] --> B[Text]
  B --> C[Person, age, symptoms<br/>nlp_pipeline.py]
  B --> D[Medicines, doses, status<br/>safety/extract.py]
  D --> E[Checks<br/>safety/guard.py]
  C --> F[Record]
  D --> F
  E --> G[Check these first]
  G --> H[Person decides]
  F --> H
  H --> I[(MongoDB<br/>record and decisions)]
```

## Files

| File | Job |
|---|---|
| `frontend/src/App.jsx` | The page: record, transcript, saved records |
| `frontend/src/RecordForm.jsx` | The form a person checks |
| `frontend/src/Facts.jsx` | The card with facts about a medicine |
| `frontend/src/Photos.jsx` | Medicine photos: makes them smaller and shows them |
| `frontend/src/Transcript.jsx` | What was heard, with the words of the record highlighted |
| `frontend/src/useRecorder.js` | The microphone. Hands over the sound every 5 seconds |
| `frontend/src/SavedRecord.jsx` | A saved record, opened to read |
| `backend/app.py` | Web addresses: `/transcribe`, `/listen` (while speaking), `/extract`, `/check`, `/facts`, `/health` |
| `backend/speech.py` | Audio to text, in pieces of up to 28 seconds |
| `backend/missing.py` | Questions about what the dictation never mentioned |
| `backend/drug_names.py` | Repairs misheard medicine names and reports each repair |
| `backend/nlp_pipeline.py`, `vocabulary.py` | Text to record and checks. Person, age and symptoms are decided here |
| `backend/symptom_status.py` | Decides if a symptom is present, not certain, denied, past or a relative's |
| `backend/conditions.txt`, `build_conditions.py` | About 20,000 condition names, and how the list was made |
| `backend/ner/` | The team's trained spaCy model, its data and training script |
| `backend/safety/lexicon.py` | 1,780 generic names, 208,000 Indian brand names and 100 US brands |
| `backend/safety/extract.py` | Finds each medicine with dose, frequency, duration and status |
| `backend/safety/dictation.py` | Decides the status of a medicine in dictation without speaker tags |
| `backend/safety/guard.py` | The checks, and `audit_note` for comparing a note with a conversation |
| `backend/safety/facts.py` | What a medicine is for, from its official label. Also makes the file: `python -m safety.facts build` |
| `backend/safety/teachback.py` | Compares what a patient repeats with the plan |
| `database/app.js` | Checks and stores records, and their photos |

## What `safety/` returns

`nlp_pipeline.analyse(text)` returns the record and its checks, and is what the app uses. A check has a `code`, a
`severity`, a `message`, the `evidence` (the words that caused it) and the `names` of the medicines it is about. High
ones must be answered before saving, in the page and again in `database/app.js`.

`analyse_visit(text)` returns `medications`, `plan`, `review` and `teach_back_questions`.

Medicine status: `plan`, `current`, `mentioned`, `allergy`, `negated`, `stopped`, `historical`, `hypothetical`,
`retracted`, and in dictation also `family`.

| Warning | Level | Meaning |
|---|---|---|
| `allergy_conflict`, `allergy_class_conflict` | high | The patient is allergic to this medicine, or to its family |
| `duplicate_ingredient` | high | The same ingredient is prescribed twice, such as Dolo and paracetamol |
| `possible_mishearing` | high | A medicine was expected here, but none was recognised |
| `name_corrected` | high | `drug_names.py` repaired a misheard name |
| `rare_brand` | high | Matches a brand few products use, without a strength sold under it. Often a misheard word |
| `retraction_unclear` | high | "Scratch that" may be about another, unrecognised medicine |
| `dose_conflict` | high | Two different doses were said for one medicine |
| `dose_unit_missing` | high | A number was said after the medicine that fits no strength it is sold in |
| `dose_unclear` | high | "Ibuprofen for 100 mg" may be 400 mg |
| `name_check` | high | Is the patient's name right? Asked after speech only |
| `allergy_check` | high | No allergy was mentioned |
| `sound_problem` | low | The recording is noisy, distorted or almost silent |
| `dose_corrected` | low | The speaker changed the dose |
| `retracted` | low | The medicine was suggested, then taken back |
| `unusual_strength` | low | This strength is not sold for this medicine |
| `sound_alike` | high | The dose is not sold for this medicine, but is for one with a similar name |

## Glossary

- **Transcript:** the text made from speech.
- **NER (named entity recognition):** a model that marks words such as medicines and conditions.
- **Precision:** of what it wrote down, how much was right. **Recall:** of what it should have written, how much it
  found. **F1:** one number that combines both.
- **Word error rate:** the share of words heard wrongly.
- **Retraction:** the speaker takes something back.
- **Development set:** examples you may look at while building. **Held-out set:** examples nobody has looked at, used
  once to measure honestly.
- **API:** the web addresses through which the page and the programs talk.
