# Design: medicine facts card

Status: built. No doctor or pharmacist has read the cards yet.

What changed while building: 157 of the 200 ingredients have a card, not about 165. Our brand list keeps at most five mixes for a
brand, and for Telma it leaves out plain telmisartan. Such a brand gets a list of possible ingredients and "Read the pack".
The making and the reading of the file are both in `backend/safety/facts.py`. A part that is only a heading counts as missing.

## Why

The app knows the names and strengths of medicines, but not what they are for or who must not take them. A doctor should be able to read that beside
the record, from an official source, without searching the internet.

## What the person sees

Every medicine gets a **Facts** link. It opens under the medicine, and also in a saved record.

```
telma                                Already takes
...
Facts v
  telma: telmisartan
  SERIOUS WARNING    Fetal toxicity ...
  What it is for     Treatment of hypertension, to lower ...
  Who must not take it   Known hypersensitivity ... Do not co-administer aliskiren ...
  > Warnings    > Other medicines    > Pregnancy
  Official US label for tablets taken by mouth, 22 December 2026. Open the original.
  Indian advice can differ. This does not replace a doctor's decision.
```

## Rules

- The words are the label's own. They are never shortened or rewritten, because a cut warning can say the opposite. Long parts start closed.
- Every card shows its source, its date, the form of the medicine, and a link to the original.
- When the US name is different, both are shown: "paracetamol, called acetaminophen in the US".
- A brand with two ingredients shows a card for each, and says that no facts about the combination are shown.
- When a brand name is sold with different ingredients, the app lists them and the person chooses. It does not guess.
- With no trusted source, the card says "No trusted information found for nimesulide". An empty card is never shown as "no warnings".
- The card never changes the record, never suggests a medicine or a dose, and never stops a save.
- It works offline. The names of a patient's medicines are not sent anywhere.

## Which label is used

There are 263 US labels for metformin alone. The rule is fixed, so it can be explained:

1. Only labels with this one ingredient.
2. Taken by mouth, if there is such a label. Otherwise another form, and the card says which.
3. Prescription before over-the-counter, because it says more.
4. It must have both "what it is for" and "who must not take it". For an over-the-counter label, "do not use" counts.
5. It is approved, or made under an official US rule. This leaves out homeopathic products.
6. Of those, the newest.

## Ways considered

| Way | Good | Bad |
|---|---|---|
| **A file made once from the official labels (chosen)** | Offline, private, the same answer every time | Gets old, so the date is shown and the file must be made again, every few months |
| Ask the US website each time | Always new | Sends the medicine names out, and stops without internet |
| Let a language model explain the medicine | Short and friendly | It can invent a dose or miss a warning, and nobody can see where it came from |

## What is built

- `backend/safety/facts.py`: makes the file from openFDA for the 200 ingredients most common in our Indian brand list, and reads it.
- `backend/safety/data/facts.db`: the file, in SQLite, a few MB. `NOTICE.txt` names the source and its CC0 terms.
- `backend/app.py`: one new address that returns the facts for a name.
- `frontend/src/Facts.jsx`, used by `RecordForm.jsx` and `SavedRecord.jsx`.

## How it is checked

- Tests: brand to ingredient, two ingredients, different US name, unknown medicine, and a brand with more than one meaning.
- A test that every card in the file has a source, a date, "what it is for" and "who must not take it".
- 20 cards are compared word for word with the original label.
- By hand at computer and phone width, with the internet off.
- A doctor or pharmacist should read the 20 most used cards before anyone relies on them.

## Not in this step

- Indian sources. The National Formulary of India needs permission first. Until then, common Indian medicines such as aceclofenac and domperidone
  have no card.
- The WHO list. Its website has an export button but no fixed address was found, so it is added by hand later.
- Warnings when two medicines do not go together. The labels contain this text, so it is a good next step.
- Simple words or other languages. That belongs to the patient slip, with a person checking each translation.
