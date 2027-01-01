# Medication safety layer: how it was tested and what it found

**Bottom line.** On 264 real doctor–patient conversations with their real clinical notes, the
auditor caught 99–100% of injected wrong drugs, wrong doses, retracted treatments written as
active, pre-correction doses and invented remote-visit exams, and never flagged the matched
correct controls. On the untouched notes it raised 36 findings; on manual review, 31 were real
differences between the note and the conversation and 5 were errors of the tool.

## Data

| Dataset | What it is | Used |
|---|---|---|
| [ACI-Bench](https://github.com/wyim/aci-bench) (Yim et al., *Scientific Data* 2023, CC BY 4.0) | Doctor–patient conversation transcripts with clinician-validated visit notes | All 207 encounters |
| [PriMock57](https://github.com/babylonhealth/primock57) (Papadopoulos Korfiatis et al., ACL 2022, CC BY 4.0) | Mock primary-care consultations: manual transcripts and the consulting clinician's own note | All 57 consultations |
| [Indian Medicine Dataset](https://github.com/junioralive/Indian-Medicine-Dataset) (MIT) | ~250k Indian products with composition and strength | Drug lexicon: 1,780 generics, 208k brand keys, plus 100 common US brands |

## Method: controlled error injection

Each test copies one real encounter, injects one known error and checks that the auditor raises
the matching finding for that drug. Every injection that edits the conversation has a matched
control that makes the same edit correctly and must not be flagged.

| Test | Injected error | Expected finding |
|---|---|---|
| Swap drug | A note drug replaced by a real drug never said in the visit | unsupported_drug |
| Sound-alike swap | A note drug replaced by a look-alike / sound-alike drug | unsupported_drug |
| Dose change | A note dose changed from what was said | dose_mismatch |
| Retraction | Visit: drug proposed, then taken back (5 phrasings); note lists it | contradicts_conversation |
| Self-correction | Visit: "A milligrams, sorry, B milligrams"; note keeps A | pre_correction_dose |
| Remote exam | Remote visit; note contains exam findings never said | exam_in_remote_visit |

## Results

| Test | Cases | Caught | Rate |
|---|---|---|---|
| Swap drug | 218 | 218 | 100.0% |
| Dose change | 73 | 73 | 100.0% |
| Remote exam | 243 | 243 | 100.0% |
| Retraction | 264 | 263 | 99.6% |
| Self-correction | 264 | 263 | 99.6% |
| Sound-alike swap | 44 | 40 | 90.9% |
| Retraction control (must stay clean) | 264 | 264 clean | 100.0% |
| Self-correction control (must stay clean) | 264 | 264 clean | 100.0% |

Raw output: [`safety_results.md`](safety_results.md).

## Findings on the untouched notes

29 of 264 notes (11.0%) had at least one finding, 36 findings in total. Each was reviewed against
the transcript (by the developer, not by a clinician):

| Judgement | Count | Examples |
|---|---|---|
| Drug in the note never said in the visit | 20 | Chemotherapy agents, inhalers and contraception listed from the chart, not discussed |
| Dose in the note differs from the transcript | 3 | Transcript "meloxicam **fifty** milligrams" vs note 15 mg; "lasix at **four** milligrams" vs 40 mg; vitamin D3 5,000 vs 50,000 units |
| Planned drug missing from the note | 4 | Trimethoprim prescribed in the visit; the note says only "Abx" |
| Transcript misspelling resolved | 4 | "ranititine" → ranitidine, "lucentes" → Lucentis (reported as low severity, not as an error) |
| **Tool errors** | **5** | A combined "20/25 mg" tablet; a patient *asking* for 175 mg read as the dose; a question without a question mark; a disfluent "three hundred, twenty phil- 25" |

The conversation checker separately flagged 9 words as possible mishearings; all 9 were real
misspellings in the transcripts ("lisonopril", "laxepro", "paracetemol", "norvasta" → Norvasc).

## Limitations

* **The rules were refined while inspecting these same datasets.** Expect lower performance on new data. The next step is a fresh, untouched test set.
* **Injected errors use template phrasing.** Real retractions and corrections vary more than the 5 templates tested.
* **No audio yet.** End-to-end speech → record testing (PriMock57 audio, EkaCare Indian clinical recordings) runs on a local machine.
* **Strengths come from the Indian product list,** so US doses such as aspirin 81 mg are reported as unusual (low severity).
* **Look-alike / sound-alike pairs:** 18 well-known pairs are built in. The full ISMP list is copyrighted; users can add it locally as `safety/data/confused_pairs.csv`.
* **Reviewed by the developer, not a clinician.** This is a research prototype, not a medical device.

## Reproduce

```bash
cd backend
./evaluation/get_data.sh
../.venv/bin/pip install -r requirements-dev.txt
../.venv/bin/python evaluation/safety_eval.py --aci data/aci-bench --primock data/primock57   # about 2 minutes
../.venv/bin/python -m pytest -q tests/test_safety.py
```
