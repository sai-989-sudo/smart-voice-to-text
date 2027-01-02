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

## What other tools do, and what this one does about it

Read on 1 January 2027. Abstracts or first pages were read, not whole papers.

| What was found | What this app does | What it still cannot do |
|---|---|---|
| Three commercial tools, the same 142 visits: 31% of 565 notes had a confirmed mistake, mostly in allergies and medicines, an invented identity, or a treatment the doctor took back ([audit, 2026](https://arxiv.org/abs/2608.31017), a preprint) | Asks about allergies, medicines and the name. Tracks what was taken back | Hear about a third of the medicine names |
| Leaving things out was the most common mistake: 18% of 356 notes, against 11.5% with something invented. 14.9% of 960 notes were not edited at all ([UC Davis, 2026](https://medinform.jmir.org/2026/1/e86474)) | Asks about what was not mentioned. Highlights the words that are in the record. Blocks saving until risky items are answered | Notice everything, or make a person read carefully |
| Doctors using Abridge and other tools in a large US hospital system: medicine mistakes were the largest group of safety complaints, 18.5% ([feedback study, 2025](https://arxiv.org/html/2512.04118v1), from the few who wrote) | Suggests names, and asks about rare brands and doses not sold | Know that a correct-looking medicine was misheard |
| 100 acted medicine histories: 98% right when a camera saw the packets, 81% from sound alone ([2026](https://www.nature.com/articles/s41746-026-02494-9)) | Records whether a medicine was only told, seen in writing, or found in records | Read the packet itself. The best next idea |
| No public test of these tools on real Indian visits exists, and each company measures itself ([2026](https://arxiv.org/abs/2609.17355)) | Publishes its scores on Indian speakers, with the failures | Hindi, Telugu and mixed speech |
| About 10% of patients in the United States report a penicillin allergy, and less than 1% are truly allergic ([CDC](https://www.cdc.gov/antibiotic-use/hcp/clinical-signs/index.html)) | Asks what happened, and how the allergy is known | Decide whether it is a real allergy |

### The products

What the companies or comparison sites say. **No independent test was found that compares them on medicines.**

| Product | Said to offer | This app |
|---|---|---|
| Abridge | Conversation to note. Each part of the note links to its words and sound | Words behind each question, and replay of the whole recording |
| Microsoft Dragon Copilot (was Nuance DAX) | Conversation to note inside hospital systems | No hospital connection |
| Suki, Heidi, Nabla | Conversation to note, voice commands, free or paid plans | Dictation only so far |
| EkaScribe, Patient Square | Indian clinics, 20 or more Indian languages, draft prescriptions | English only so far |
| Augnito | Dictation, and a separate product that listens to visits | Also dictation, and it questions what it heard |

These companies are ahead on languages, conversations and hospital systems. This project is about one thing: showing what may be
wrong. It works without internet and is free.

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

The app records this correctly since milestone 2, as typed text:

| | Record |
|---|---|
| Age | 45 |
| Prescribed | Azithromycin 500 mg, once a day, 3 days |
| Taken back | Augmentin 625 |
| Allergy | Penicillin |
| Symptoms | none |
| Denied | fever |
| Family history | mother: diabetes |
| Also noted | Dose changed from 250 to 500. Augmentin was taken back |

## How success is measured

| Question | Measure | Today |
|---|---|---|
| Did it hear the medicine? | Medicine-name recall on real voices | 64%, see README |
| Does it catch medicine errors? | Planted errors caught in 264 conversations | 91% to 100% by type. Now used by the app |
| Does it cry wolf? | False warnings per record | not measured in the app |
| Is the record right? | Fair test on new dictations, by field | see README |
| Does it save effort? | Review time, and planted errors a person finds | not measured |

## Limits that must always be stated

It is a student project tested on public and invented data. It is not a medical device, no clinician has reviewed it, and
it must not be used for real patients.
