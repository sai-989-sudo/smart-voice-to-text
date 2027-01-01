# Medication safety layer: evaluation on real conversations

Encounters: ACI-Bench 207, PriMock57 57. Notes and transcripts are real; each test injects one known error.

## Detection of injected errors

| Test | Cases | Caught | Rate |
|---|---|---|---|
| swap drug | 218 | 218 | 100.0% |
| retraction | 264 | 263 | 99.6% |
| retraction control clean | 264 | 264 | 100.0% |
| self correction | 264 | 263 | 99.6% |
| self correction control clean | 264 | 264 | 100.0% |
| remote exam | 243 | 243 | 100.0% |
| sound alike swap | 44 | 40 | 90.9% |
| dose change | 73 | 73 | 100.0% |

Rows ending in *control clean* are matched controls: the rate is the share left correctly unflagged.

## Findings on clean, unmodified note-transcript pairs

264 pairs; 29 (11.0%) had at least one finding. These are either false alarms or real differences between note and visit.

| Finding | Count |
|---|---|
| unsupported_drug | 20 |
| dose_mismatch | 6 |
| omitted_drug | 5 |
| transcript_mishearing | 4 |

## Findings when checking the conversations themselves

264 conversations.

| Finding | Count |
|---|---|
| possible_mishearing | 9 |
| retracted | 9 |
| unusual_strength | 7 |
| duplicate_ingredient | 2 |
