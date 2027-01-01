# The product

**In one sentence:** speak a patient's case, and get a record that points out its own doubtful parts before you save it.

## The problem

Tools that turn a medical visit into a note already exist, and large companies make them. Published reviews show they
still make risky mistakes:

- A [2026 audit of three commercial tools](https://neurips.cc/virtual/2026/177237) found mistakes concentrated in
  allergies and medicines. It also described a new kind: a treatment the doctor took back is recorded as given.
- A [hospital pilot](https://escholarship.org/uc/item/9r89g3sp) found missing and invented content, and some notes were
  accepted with no changes at all.
- A [study of Indian clinical speech](https://arxiv.org/html/2512.10967v1) found that speech tools struggle when
  languages are mixed.

So the unsolved part is not writing more of the note. It is **knowing when the note is wrong**.

*These summaries come from a research review made in November 2026, partly from search excerpts. Read the source before
quoting any of them.*

## Who it is for

A doctor in a small clinic, with a few minutes per patient, an ordinary laptop and unreliable internet.

## What makes it different

1. **Medicine checks.** Was the name heard correctly? Does it clash with an allergy? Was it prescribed twice? Was the
   dose corrected?
2. **Retraction awareness.** "Let's start prednisone. Actually, scratch that." must not become a prescription.
3. **Only the risky items.** The user answers two or three questions and does not reread everything.
4. **Open results.** Every score can be reproduced from this repository, including the failures.
5. **Private.** Speech and text never leave the computer.

Many languages, patient summaries and working offline are useful, but other products already offer them. They support the
idea and are not the reason to choose it.

## An example

> "John is 45. He's allergic to penicillin. Start Augmentin 625 twice a day. Actually no, hold off on that. Give him
> azithromycin 250, sorry, 500 milligrams once a day for three days. No fever. His mother has diabetes."

| | Today | Goal |
|---|---|---|
| Age | missed | 45 |
| Prescribed | Azithromycin 500 mg, once daily, three days | Azithromycin 500 mg, once a day, 3 days |
| Taken back | Augmentin 625 | Augmentin 625 |
| Allergy | penicillin | Penicillin |
| Symptoms | diabetes | none |
| Denied | fever | fever |
| Family history | not shown | mother: diabetes |
| Check these first | Dose changed from 250 to 500. Augmentin was taken back | Dose changed from 250 to 500. Augmentin was taken back |

## How success is measured

| Question | Measure | Today |
|---|---|---|
| Did it hear the medicine? | Medicine-name recall on real voices | not measured |
| Does it catch medicine errors? | Planted errors caught in 264 conversations | 91% to 100% by type. Now used by the app |
| Does it cry wolf? | False warnings per record | not measured in the app |
| Is the record right? | Fair test on new dictations, by field | see README |
| Does it save effort? | Review time, and planted errors a person finds | not measured |

## Limits that must always be stated

It is a student project tested on public and invented data. It is not a medical device, no clinician has reviewed it, and
it must not be used for real patients.
