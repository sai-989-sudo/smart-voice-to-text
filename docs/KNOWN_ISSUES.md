# What it gets wrong today

Found by trying realistic sentences. `cd backend && ../.venv/bin/python evaluation/hard_cases.py` runs 17 difficult ones.
**All 17 pass** since milestone 2. They were used while building, so that is not a measure of accuracy. The fair tests in
README.md are.

## Medicines

All eight difficult medicine sentences pass since milestone 1. Still wrong:

| Someone says | The app does | It should |
|---|---|---|
| Cancel that. Prescribed paracetamol instead | Asks whether paracetamol is still right | No question |
| Augmentin gave him severe diarrhoea | "Mentioned" | Ask whether it is an intolerance |
| Double the dose of bisoprolol 2.5 mg | "Mentioned", 2.5 mg | Ask for the new dose |
| Prescribed piperacillin tazobactam | Asks about tazobactam | Know it |
| Start ferrous sulphate | Records "ferrous" | Record the full name |

The first one comes from the fair test. The rules
follow fixed wording, so an unusual way of saying something can still be recorded wrongly without a question.

## Symptoms and the person

| Someone says | The app does | It should |
|---|---|---|
| Her father is 78 and has had memory loss (the daughter speaks, he is the patient) | Father's memory loss, no name | The patient's |
| Do you have asthma? No, but my brother does | Denied only | Also the brother's |
| Her mother has diabetes. She also has asthma | Patient has asthma | Ask who "she" is |
| Ankle swelling | "Swelling" | Keep the place |
| Pain behind the eyes | "Pain" | Keep the place |
| No diabetes, hypertension in his mother | Diabetes denied, mother has hypertension | Ask, because it can mean two things |
| No family history of diabetes | Nothing recorded | Say that it was asked |

- A condition mentioned only as a possibility ("come back if there is fever") is left out without a note. The transcript
  still shows it.
- The rules follow fixed wording, so an unusual sentence can still put a symptom in the wrong list without a question.
- Everyday wordings that are in no list are missed, such as "light bothers her eyes".

## Speech (milestones 3 and 4)

- On real voices about a third of the medicine names are misheard (see README.md). Parakeet replaced Whisper base on 1 January 2027.
- On 91 recordings by computer voices, 61 records are right and 30 have at least one question (43 and 48 before the medicine name
  list). None is wrong with no question at all. The question is not always about the mistake. Real voices are harder, and
  finished records have not been scored on them.
- Three computer voices read the 20 volunteer cases, 60 recordings. 37 records are right (29 before), 8 wrong with a question, 10 have only
  the patient's name wrong, and 5 are wrong with no question ("loose motions" heard as "lose motions"). Both sets were used while
  building, so this is a trial and not a fair score.
- Patient names are often misheard ("Leela Nambiar" became "Lila Numbiar"). The app asks about every spoken name.
- Listening for medicine names can make the model hear a brand that nobody said, mostly in ordinary conversation. Brands with five
  or more products, such as "Neurovin" for Nurofen, are not questioned when they were only mentioned or taken before.
- The noise warning is based on 25 recordings damaged on purpose. Talking in the background was not tested.
- The speech model often writes commas instead of full stops. Rules tested only on typed sentences can fail on that. One did:
  "Augmentin, no, scratch that, prescribed azithromycin" took back azithromycin. That wording and a few like it are fixed; others may not be.
- The suggested names can all be wrong. In 105 short real recordings with a misheard medicine from the list, the right
  name was among the three suggestions 60 times. The order was tuned on the same recordings, so expect less.
- When a misheard medicine is added from a question, its dose is filled in but "once daily" and "for five days" are not.
- A town or surname is sometimes listed as a symptom ("Ahmedabad").

The notes below are from Whisper base, the earlier speech model:

- Whisper base turned "paracetamol" into "paris etymol" and "dizziness" into "disinus" in the synthetic samples. The
  first is repaired by `drug_names.py`. The second is not.
- Compressed audio, which is what browsers record, may be heard less well. In the one sample tested, WAV was correct, but as webm
  or m4a "azithromycin" became "as a pharmacine". The app now flags "pharmacine" as not a known medicine, and it
  reports words after "prescribed" or "taking" that gave no medicine. "Started on" and a spoken
  dose are covered too. After other words, a misheard medicine can still be missed silently.
- In 9 recordings of 3 invented cases by 3 Mac voices, 8 had a medicine misheard or left out. Names and symptoms did better.
- On 31 December 2026, 91 more recordings by 12 Mac voices (13 invented cases) were played through the app. Most still had a medicine
  misheard, so Whisper base was the weakest part of the app. Eleven recordings lost a medicine, an allergy or the whole case
  without a question about it. Those causes are fixed: a dose with no medicine, and a medicine named for no clear
  reason, are now asked about. The same recordings were used to fix it, so this is not a fair score.
- A dose can be misheard. "400" heard as "for 100" is asked about. Others may not be.
- An allergy can be given the dose of a misheard medicine that follows it ("aspirin, 50 mg").
- A person's name is sometimes listed as a medicine ("Reddy", "White", "Grace"). These are flagged too.

## Questions about what was not said

- They look for fixed words, so a question can be asked although the answer was said in another way, or left out when a word was
  used for something else. "No smoke from the kitchen" counts as an answer about tobacco.
- "How is it known" is what the person chooses. The app cannot check that they really saw the strip.
- The facts card uses US labels. Common Indian medicines such as aceclofenac and domperidone have no card, and Indian advice can differ.
  No doctor or pharmacist has read the cards. The file does not update itself.
- The brand list keeps two ingredients for each product and five mixes for each brand. So a product with three ingredients can look
  as if it has two, and the card asks the person to read the pack.
- The app does not read the medicine photos. A photo of the wrong pack, or one that shows a patient's name, is saved without a warning.
- Chrome cannot open iPhone HEIC photos. They must be sent to this computer as JPEG.
- Photos cannot be added to a record that is already saved.
- The highlighting shows words that are in the record. It does not show whether they are in the right list.

## Safety layer

- Its rules were tuned on the same 264 conversations that produced its published score, so new data will score lower.
- It misses 4 of 44 swaps between similar-sounding medicines.
- An unlikely dose is judged against the strengths sold in India, not against a list of safe doses.

## Before anyone else uses it

- Saved records stay in `database/records` without encryption. Anyone who can use this account on the computer can read them.
- A saved record can be read but not changed.
- There is no sign-in and no encryption. Records are readable by anyone who can reach the database.
