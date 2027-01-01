# Testing with real voices

The app needs at least three people to read the 20 invented cases below. It takes each person about ten minutes.
Include people with Indian accents, and a mix of ages if you can.

## For each person

1. Ask them to read and agree to the permission text. Keep the signed copy yourself, outside this project.
2. Give them a code: `p1`, `p2`, `p3`. Never use their name in a file or folder.
3. They record each case on a phone or computer, one file per case, in a quiet room. They speak as they normally would,
   and may restart a file if they stumble.
4. Save the files as `backend/data/volunteers/p1/1.m4a` up to `20.m4a`. The number is the number of the case. `wav`, `mp3` and
   `webm` also work.

Git ignores that folder, so recordings stay on this computer.

Then run:

```bash
cd backend && ../.venv/bin/python evaluation/volunteers.py
```

It counts four things for every person. **Right**: the record is fully right. **Wrong but asked**: saving is blocked until a
person answers a question. **Only the name wrong**: nothing asks about a misheard patient name yet. **Wrong and silent**: the dangerous kind, nobody is told.

Run it once and publish that first result, even if it is disappointing.

**What the score means.** It shows how much is lost between typing and speaking. It is not the accuracy of the app on new cases:
these 20 were used while building it, and were chosen because they come out right when typed. "Wrong but asked" means that some
question blocked saving. The question may be about something else than the mistake.

## Permission text

> I agree to read invented patient cases aloud for a student project called Voice to Case. My recordings will be used only to
> measure how well the app understands speech. They stay on the project owner's computer and will not be published or
> shared unless I say yes below. Only scores are published, without my name. I can ask for my recordings to be deleted at any time.
>
> I am 18 or older.
>
> I also allow my recordings to be published: yes / no
>
> Name, date, signature:

## The cases

All patients are invented. The app gets every one of these right when the text is typed, so each mistake comes from speech.

1. Patient Meena Joshi, 34 year old female, has a sore throat. Prescribed cefixime 200 mg twice a day for five days.
2. Known diabetic, currently on metformin 500 mg twice a day. Sugar is still high. Adding glimepiride 1 mg before breakfast.
3. He is already taking Ecosprin 75. Prescribed Crocin 500 for the fever.
4. Patient has an allergy to penicillin. Prescribed ampicillin 500 mg four times a day.
5. Allergic to ibuprofen. Prescribed Brufen 400 after food.
6. Prescribed prednisolone 20 mg, no sorry, 10 mg once a day for five days.
7. I will give ciprofloxacin 500 mg. Actually, let's use nitrofurantoin 100 mg twice a day.
8. She used to take atenolol but came off it last year. Prescribed ramipril 5 mg daily.
9. Prescribed paracetamol 650 mg three times a day, cetirizine 10 mg at night and pantoprazole 40 mg in the morning.
10. Allergic to penicillin. Start Augmentin 625 twice a day. No, scratch that. Prescribed azithromycin 250, sorry, 500 mg once a day for three days.
11. Patient is Ramesh Kulkarni, 54 years old, male. He has come with burning feet and increased thirst for the last two months. He has diabetes and takes metformin twice a day. No chest pain and no blurred vision.
12. Mrs. Lakshmi Narayanan, aged 61, fever since two days with body pain and chills. She denies cough. No vomiting.
13. I am seeing Imran Sheikh today, he is twenty eight. Loose motions since yesterday night, about seven times, with stomach cramps. There is no blood in stool and no fever.
14. The patient, Farzana Begum, is a 36 year old woman with burning urination and frequent urination for four days. No back pain. No fever.
15. Seventy year old Mr. Gopal Iyer is here for review. Osteoarthritis of both knees, knee pain is worse on climbing stairs, and there is morning stiffness. No swelling. His blood pressure today is 130 over 80.
16. Mahesh Joshi, age 52, office clerk. He has piles with bleeding while passing stool, and constipation on and off. No abdominal pain, no weight loss. An uncle had colon cancer.
17. Irfan Siddiqui, 30 years male. He was treated for typhoid in June and for malaria the year before, both fully cured. At present he only has a toothache.
18. Abdul Mujawar, 38 years. His wife has a cough and a cold, but he has only a headache and a blocked nose. This may be sinusitis.
19. Patient is Leela Nambiar, 32 years. Her son has eczema, while she herself has a fungal infection between the toes. She has no nosebleeds.
20. Any chest pain or swelling in the legs? No, doctor, only breathlessness when I climb stairs. Have you had tuberculosis before? Yes, ten years ago, I finished the full treatment and was cured.
