# Data, licences and fair testing

## What is used

| Data | What it is | Licence | In this repository? |
|---|---|---|---|
| `backend/ner/Corona2.json` | 30 encyclopedia passages with 263 labels, used by the team to train the spaCy model | Origin to be confirmed by the team | yes |
| [Indian Medicine Dataset](https://github.com/junioralive/Indian-Medicine-Dataset) | About 250,000 Indian medicine products | MIT | the word list built from it |
| [openFDA drug labels](https://open.fda.gov/apis/drug/label/) | Official US labels: what a medicine is for and who must not take it | CC0, except items marked otherwise | 157 labels in `backend/safety/data/facts.db` |
| [Eka medical speech](https://huggingface.co/datasets/ekacare/eka-medical-asr-evaluation-dataset) | Medical sentences and medicine names in English, read by doctors and students in India | MIT | no, download |
| [BC5CDR](https://huggingface.co/datasets/bigbio/bc5cdr) | 1,500 medical abstracts with diseases and chemicals labelled by experts | Public domain, according to this copy | no, download |
| [Symptom Ontology](https://github.com/DiseaseOntology/SymptomOntology) and [Human Disease Ontology](https://github.com/DiseaseOntology/HumanDiseaseOntology) | Names of symptoms and diseases | CC0 | the list built from them, `backend/conditions.txt` |
| [Parakeet TDT 0.6b v2](https://huggingface.co/nvidia/parakeet-tdt-0.6b-v2) | NVIDIA's pretrained speech model | CC BY 4.0 | no, downloaded on first start |
| [ACI-Bench](https://github.com/wyim/aci-bench) | 207 doctor and patient conversations with notes | CC BY 4.0, cite the paper | no, download |
| [PriMock57](https://github.com/babylonhealth/primock57) | 57 acted consultations: recordings, transcripts and notes | CC BY 4.0, cite the paper | no, download |
| `samples/*.wav` | Two invented cases in a synthetic voice | made for this project | yes |

Download the conversations, and the recordings if you need them (about 2 GB, needs [Git LFS](https://git-lfs.com)):

```bash
cd backend
./evaluation/get_data.sh
./evaluation/get_data.sh --audio
./evaluation/get_data.sh --speech   # Eka and BC5CDR, about 260 MB
./evaluation/get_data.sh --terms    # the two ontologies, 8 MB
```

They go into `backend/data`, which Git ignores.

## How to test fairly

The easiest way to fool yourself is to test on examples you already fixed.

| File | Purpose | May you look at it while building? |
|---|---|---|
| `evaluation/hard_cases.py` | To-do list | Yes. Add to it freely. Never publish its score as accuracy |
| `evaluation/dictations.py` | The first published score | No longer new. Frozen, so later versions can be compared |
| `evaluation/fresh_<milestone>.py` | The honest score for a milestone | No. Written before the code, scored once. Those of milestones 1 and 2 have been scored, so they are no longer new |

The Eka recordings are split by speaker in `evaluation/eka.py`. The "dev" half is for choosing and training. The "test" half
has other people and other sentences. Its speech score was taken once for each model. Its text was scored four
times while the spaCy model was retrained, so a new text score needs new data. The speaker column holds email addresses:
never print or publish it.

Mistakes on PriMock57 days 1 and 2 may be studied. Days 3 to 5 have now been scored with the medicine name list, and a rule was made from
their result, so they are no longer untouched. `docs/VOLUNTEERS.md` covers recordings made by volunteers.

1. Write the new cases and their correct answers **before** the code.
2. Commit them, so the date proves the order.
3. Build. Do not run the new cases while building.
4. Run them once. Publish that number, even if it is disappointing.
5. If you fix mistakes they reveal, report the new number separately and call it "after fixes".

Cases written by a person who has not read the code are better than cases written by anyone who worked on it.

## Adding data

- Only public data with a clear licence, or recordings whose speakers gave written permission.
- Never real patients, even with names removed.
- Add a row to the table above in the same commit.
