# Decisions

One short entry for each lasting choice. Add new ones at the top.

**2027-01-02. Facts about medicines are looked up in official labels, never written by a model.** A model can invent a dose, and nobody
can see where it came from. The labels are kept in one read-only SQLite file, so no medicine name leaves the computer. The words are
never shortened. What is missing is called missing, never safe.

**2027-01-01. Photos of medicines are kept in the database, apart from the record.** They are deleted with it, and the list of records
stays fast. Every photo is drawn again as a smaller JPEG, which leaves out the place and time hidden in it. A photo never changes
"How is it known" by itself: it shows that a pack exists, not that the patient takes it. So "Last taken" is asked.

**2027-01-01. The records service answers only this computer.** Before, another device on the same network could read or delete
saved records. Using the app from a second device would need a sign-in first.

**2027-01-01. The record says how a fact is known, because the app cannot prove it.** Medicines taken now, before or stopped, and
allergies, start as "only told". A person changes that after seeing it in writing or in records. An allergy also has room for
what happened, because many people who say they are allergic to penicillin are not.

**2027-01-01. Silence is never saved as "none".** What was not mentioned is asked. Only allergies block saving, and "not asked" is an
allowed answer. More blocking questions would teach people to click without reading.

**2027-01-01. Speech is transcribed while the person speaks.** Finished 28-second pieces are kept in memory until Stop. The text is the
same as when everything is transcribed at the end, so the published scores still apply. The models load when the app starts.

**2027-01-01. The speech model listens for 27,000 medicine names, at strength 1.5.** Chosen on recordings set aside for learning. It
hears more medicines and also invents more, so a rare brand is questioned whatever its status. From 2.5 it invents many more.

**2027-01-01. Records are kept by default, in `database/records`.** They used to be deleted when the app stopped, which a person who
pressed Save would not expect. The app still starts its own MongoDB, so there is nothing to install. This replaces the
temporary database of 2026-12-29.

**2027-01-01. Long speech is scored with spelling differences removed, and the stricter number beside it.** "Ok" for "okay" was the most
common "mistake". Medicines are counted with the same rules on both sides, because "thyroxine" was first counted as missed
when it was heard. Both changes were made after seeing the first scores (13.8% of words, 101 of 142 medicines).

**2027-01-01. A condition has a status, decided by rules.** Present, not certain, denied, past or a relative's. Rules can be
explained and tested, as for medicines. A condition that is only a possibility is not recorded.

**2027-01-01. The record keeps the words spoken for a condition.** The public lists call kidney stones "nephrolithiasis".
Writing that would change what was said. Only the short everyday list still uses standard names, such as fatigue for tired.

**2027-01-01. Condition names come from two public ontologies, not from missed test cases.** Both are CC0. Abbreviations are
left out, because COLD and ARTS are diseases there and ordinary words when spoken.

**2027-01-01. Parakeet replaces Whisper base.** On 120 real recordings meant for choosing, it heard 48% of medicine names
against 24%, and was faster. Its version 3 heard 46%. Whisper "turbo" needed about as long as the speech itself on this
M1 Mac, so it was stopped unscored. Whisper "small" was not tried.

**2027-01-01. Sound-alike medicines are suggested, never written in.** Repairing automatically from the full medicine list
was tried on 500 real recordings. It was right 54 times and wrong 17 times at a strict setting, and far worse at looser ones.
So the app offers up to three names and the person chooses.

**2027-01-01. The spaCy model is trained on public medical text.** With real abstracts and spoken sentences alone it listed
surnames as symptoms, so invented introductions and appointments, with names and towns, were added.

**2027-01-01. "Two fifty mg tablets" is asked about.** It can mean 250 mg, or two tablets of 50 mg. "Two 50 mg
tablets" used to be recorded as 2 mg. It is now 50 mg, with the same question about the count.

**2026-12-31. A correctly heard medicine is never replaced.** The spelling repair used to turn prednisolone into
prednisone, and 9 other real medicines into similar ones. Any known generic name is now left alone.

**2026-12-31. Nothing about a medicine is dropped quietly.** A dose with no medicine, and a medicine named for no clear
reason, each raise a question. "He is a legic to penicillin" used to lose the allergy.

**2026-12-31. Short recordings fill Whisper's whole 30-second window.** Without this, four clear computer recordings
came back as nonsense such as "158." It made no difference to the number of medicines heard.

**2026-12-30. A dose said without a unit takes the unit it is sold in.** "Metformin 850" is recorded as 850 mg because that
strength is sold. A number that fits no strength, or two units, keeps no unit and the person is asked.

**2026-12-30. A dose is unlikely when it is five times away from the middle strength sold.** The largest and smallest
strengths in the product list contain typing mistakes, so they are not used.

**2026-12-30. An unclear change is asked about, not solved with more phrases.** After "sorry", "cancel" or "make that",
the person is asked, unless the rules are sure what changed.

**2026-12-30. An uncertain "scratch that" is asked, not guessed.** When something unrecognised was said between a medicine
and "scratch that", the medicine stays, all its checks run, and the person is asked. A spoken test had cancelled the wrong
medicine and hidden its allergy warning.

**2026-12-30. A rare brand name needs a second reason.** The list has 200,000 brands, so misheard words often match one.
A brand with fewer than five products is accepted only if the strength said is sold under it. Otherwise the person is asked.

**2026-12-30. "Continue X" counts as prescribed today.** The owner chose this. `dictations.py` was written with the
opposite answer in three cases and is frozen, so its precision for medicines is lower than before.

**2026-12-30. High-risk checks block saving, in the page and in the database.** Every answer is stored with the record.

**2026-12-30. A medicine that is not in the medicine list is flagged, not removed.** The trained model can guess a word
that is not a medicine. The app keeps the word and asks the person to correct or remove it. In the same way, words after "prescribed" or "taking" that
gave no medicine are shown, not guessed.

**2026-12-30. Safety code recovered and kept separate until milestone 1.** The medication checks from 2 December were
brought back unchanged. Their 41 tests pass, and the evaluation on 264 conversations gives the same results as before.

**2026-12-30. Order of work: connect safety, correct the record, then measure real speech.** Connecting finished code
gives the most value first. Speech is measured before it is improved, so that improvement can be proved.

**2026-12-29. Whisper runs through `sherpa-onnx`.** Same pretrained weights, no PyTorch, no FFmpeg to install, and it
runs on an ordinary laptop. Tested with the "base" size.

**2026-12-29. A term list backs up the trained model.** The spaCy model learned from only 30 passages and scores 0.28
(F1) on text it has not seen. It stays because it still finds terms that the list lacks.

**2026-12-29. Suspected mishearings are shown, never hidden.** The app may repair "azifromycin", but it always says so.

**2026-12-29. A temporary MongoDB by default.** The app starts with nothing to install. `MONGO_URL` connects a real one.

**2026-12-02. Rules for safety, not a language model.** Every warning must name the words that caused it, give the same
answer each time, and work without internet.

**2026-11-28. Focus on medicine safety and taken-back treatments.** A review of existing products found multilingual
notes, patient summaries and offline use already well covered. It found no product offering a fix for retracted
treatments, or a review limited to the risky items.
