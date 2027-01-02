# Design: photos of medicines, step 1 (attach)

Status: step 1 is built, and was tried with made-up packs only.

## Why

What a patient says about medicines is often incomplete, and names are misheard. A photo of the strip, box or bottle stays with the
record, so anyone who opens it can read the real name and strength. Used at the clinic, by the doctor or staff, on this computer.

## What the person sees

```
metformin                         Already takes
Dose 500    Unit mg    How often twice daily
Last taken  [ this morning      ]
[photo x]  [photo x]   + Add photo
How is it known  [ Only told, not checked ]
```

- **Add photo** on every medicine and allergy: choose one or more pictures already on the Mac. Up to 3 for each medicine, 12 for a record.
- A small picture appears. Click it to see it large. The x removes it, until the record is saved.
- The saved record shows the same pictures beside the medicine.
- **Last taken** on every medicine the patient already takes. Empty is saved as "Not asked". A photo shows that the pack exists, not that the
  patient takes it.
- Adding a photo does not change "How is it known". The person chooses that after reading the pack.

## Rules

- Photos stay on this computer. Each is made smaller (longest side 1600 pixels) and saved again as JPEG, which leaves out the place and
  time hidden in it.
- Photos of a removed medicine are not saved. Deleting a record deletes its photos.
- If a photo cannot be saved, the record is not saved either, and the page says why. Nothing is lost from the page.
- A file that is not a readable picture is refused with a plain message. Chrome cannot open iPhone HEIC pictures, so the message says to
  send them as JPEG.
- Invented patients only. No pack with a patient's name on it. The page says so beside the button.

## Ways considered for keeping the photos

| Way | Good | Bad |
|---|---|---|
| **In the same database, apart from the record (chosen)** | One folder to keep or delete, and the list of records stays fast | A little more code |
| Inside the record itself | Least code | Every photo is loaded each time the list opens |
| As files in a folder | Easy to look at | Photos and records can be separated or left behind |

## What changes

- `database/app.js`: a photo collection, photos saved and deleted with their record, one address to read a photo, and `last_taken`.
- `RecordForm.jsx`, `SavedRecord.jsx`, `api.js`, `styles.css`: the button, the small pictures and "Last taken".
- Tests: save, open and delete with photos; too many, too large and broken files; a record that fails leaves no photos behind.
- By hand, at computer and phone width, with pictures of packs made for the test.

## Not in this step

- Reading the photo and comparing it with what was said (step 2, after measuring how well strips can be read).
- Taking the picture with the Mac's own camera, patients adding photos at home, sign-in, encryption.
- Adding photos to a record that is already saved, because saved records cannot be edited yet.
