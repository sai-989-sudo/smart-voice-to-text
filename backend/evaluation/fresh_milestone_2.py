"""Fair test for milestone 2: python evaluation/fresh_milestone_2.py

Written before the milestone code by a helper that had not opened the code, only a short summary of the project. Do not
run it or read the cases
while building. Run it once at the end and publish that first result. Every patient is invented.

symptoms  each symptom or condition and its status: present, denied, past, uncertain or family. Names that are also
          right follow a bar
never     only mentioned as a possibility, so it must not be in the record at all
"""
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))

# Invented dictations with expected answers. No real patients.
CASES = [
    # everyday dictations
    dict(id="ramesh-sugar", text="Patient is Ramesh Kulkarni, 54 years old, male. He has come with burning feet and increased thirst for the last two months. He has diabetes and takes metformin twice a day. No chest pain and no blurred vision.",
         symptoms={"burning feet|burning foot|burning in feet|burning sensation in feet": "present", "increased thirst|thirst|excessive thirst|polydipsia": "present", "diabetes|diabetes mellitus": "present", "chest pain": "denied", "blurred vision|blurring of vision": "denied"},
         never=[], name="Ramesh Kulkarni", age=54, gender="male"),
    dict(id="lakshmi-fever", text="Mrs. Lakshmi Narayanan, aged 61, fever since two days with body pain and chills. She denies cough. No vomiting.",
         symptoms={"fever": "present", "body pain|body ache|body aches|myalgia": "present", "chills|chill": "present", "cough": "denied", "vomiting": "denied"},
         never=[], name="Lakshmi Narayanan", age=61, gender="female"),
    dict(id="loose-motions", text="I am seeing Imran Sheikh today, he is twenty eight. Loose motions since yesterday night, about seven times, with stomach cramps. There is no blood in stool and no fever.",
         symptoms={"loose motions|loose motion|diarrhoea|diarrhea|loose stools": "present", "stomach cramps|stomach cramp|abdominal cramps|abdominal cramp": "present", "blood in stool|bloody stool": "denied", "fever": "denied"},
         never=[], name="Imran Sheikh", age=28, gender="male"),
    dict(id="gout-toe", text="Joseph Fernandes, a 47 year old man with gout, came in with a swollen big toe and severe toe pain that started last night. No fever, no injury.",
         symptoms={"gout": "present", "swollen big toe|swollen toe|toe swelling": "present", "toe pain|pain in toe": "present", "fever": "denied", "injury|trauma": "denied"},
         never=[], name="Joseph Fernandes", age=47, gender="male"),
    dict(id="migraine-teacher", text="Name is Ananya Bose, age 33, school teacher. She gets migraine about twice a month and today she has a throbbing headache with nausea. Light bothers her eyes. No weakness in the limbs.",
         symptoms={"migraine": "present", "headache|throbbing headache": "present", "nausea": "present", "light bothers her eyes|photophobia|sensitivity to light|light sensitivity": "present", "weakness in the limbs|limb weakness|weakness": "denied"},
         never=[], name="Ananya Bose", age=33, gender="female"),
    dict(id="asthma-wheeze", text="Nineteen year old college student Kabir Anand, he has asthma. Wheezing and tightness in the chest since this morning after cleaning his room. No fever and no sore throat.",
         symptoms={"asthma": "present", "wheezing|wheeze": "present", "tightness in the chest|chest tightness": "present", "fever": "denied", "sore throat": "denied"},
         never=[], name="Kabir Anand", age=19, gender="male"),
    dict(id="back-pain-driver", text="Male patient, 42 years, auto driver by occupation. Complains of low back pain for 3 weeks, worse after long drives, with tingling in the left leg. No difficulty passing urine. He had jaundice in 2015 and recovered fully.",
         symptoms={"low back pain|lower back pain|back pain": "present", "tingling in the left leg|tingling in left leg|leg tingling|tingling": "present", "difficulty passing urine|difficulty urinating": "denied", "jaundice": "past"},
         never=[], name=None, age=42, gender="male"),
    dict(id="uti-woman", text="The patient, Farzana Begum, is a 36 year old woman with burning urination and frequent urination for four days. No back pain. No fever.",
         symptoms={"burning urination|burning micturition|painful urination|dysuria": "present", "frequent urination|urinary frequency": "present", "back pain": "denied", "fever": "denied"},
         never=[], name="Farzana Begum", age=36, gender="female"),
    dict(id="knee-arthritis", text="Seventy year old Mr. Gopal Iyer is here for review. Osteoarthritis of both knees, knee pain is worse on climbing stairs, and there is morning stiffness. No swelling. His blood pressure today is 130 over 80.",
         symptoms={"osteoarthritis|osteoarthritis of both knees|knee osteoarthritis": "present", "knee pain": "present", "morning stiffness|stiffness": "present", "swelling|knee swelling": "denied"},
         never=[], name="Gopal Iyer", age=70, gender="male"),
    dict(id="psoriasis-elbows", text="Seeing David Mathew, 39. He has psoriasis with itching over both elbows, worse in winter. No joint pain.",
         symptoms={"psoriasis": "present", "itching|itching over both elbows|itchy elbows": "present", "joint pain": "denied"},
         never=[], name="David Mathew", age=39, gender="male"),
    dict(id="vertigo-bed", text="Sunita Deshpande, 58 years, housewife. She has vertigo when turning in bed since Monday, along with vomiting. Hearing is normal, no ringing in the ears.",
         symptoms={"vertigo": "present", "vomiting": "present", "ringing in the ears|tinnitus": "denied"},
         never=[], name="Sunita Deshpande", age=58, gender="female"),
    dict(id="child-ear", text="This little girl is Meera Pillai, 4 years old. Mother says she has ear pain on the right side and a runny nose since yesterday. No ear discharge.",
         symptoms={"ear pain|earache": "present", "runny nose": "present", "ear discharge": "denied"},
         never=[], name="Meera Pillai", age=4, gender="female"),
    dict(id="thyroid-tired", text="Next patient, Grace Thomas, she is 45. Hypothyroidism for six years. She feels tired all day, with constipation and hair fall. No palpitations. Her sister has vitiligo.",
         symptoms={"hypothyroidism": "present", "tired|tiredness|fatigue": "present", "constipation": "present", "hair fall|hair loss": "present", "palpitations|palpitation": "denied", "vitiligo": "family"},
         never=[], name="Grace Thomas", age=45, gender="female"),
    dict(id="acidity-heartburn", text="Mr. Suresh Patil, 50, comes with heartburn and bloating after meals for one month. No weight loss, no black stools, no difficulty swallowing.",
         symptoms={"heartburn|acid reflux": "present", "bloating": "present", "weight loss": "denied", "black stools|black stool|melena|melaena": "denied", "difficulty swallowing|dysphagia": "denied"},
         never=[], name="Suresh Patil", age=50, gender="male"),
    dict(id="nosebleeds-boy", text="Arjun Vemula is a nine year old boy with nosebleeds three times this week. He has no bruising and no bleeding gums.",
         symptoms={"nosebleeds|nosebleed|epistaxis|nose bleeds|nose bleed": "present", "bruising": "denied", "bleeding gums|bleeding gum|gum bleeding": "denied"},
         never=[], name="Arjun Vemula", age=9, gender="male"),
    dict(id="heart-breathless", text="Patient name Harbhajan Gill, 67 year old gentleman, known case of hypertension. Shortness of breath on walking and swelling of both feet for 10 days. Denies chest pain. He had a heart attack in 2019.",
         symptoms={"hypertension|high blood pressure": "present", "shortness of breath|breathlessness|short of breath|dyspnea|dyspnoea": "present", "swelling of both feet|swollen feet|pedal edema|pedal oedema|feet swelling|swelling": "present", "chest pain": "denied", "heart attack|myocardial infarction": "past"},
         never=[], name="Harbhajan Gill", age=67, gender="male"),
    dict(id="period-pain", text="22 year old female, Nisha Verma, has painful periods since last year, with heavy bleeding on the first two days. No fever and no vaginal discharge.",
         symptoms={"painful periods|painful period|period pain|dysmenorrhea|dysmenorrhoea": "present", "heavy bleeding|heavy menstrual bleeding|menorrhagia": "present", "fever": "denied", "vaginal discharge": "denied"},
         never=[], name="Nisha Verma", age=22, gender="female"),
    dict(id="sleep-anxiety", text="Peter Lobo is thirty one and works night shifts. He reports insomnia and anxiety for the past six weeks. Appetite is good. His father has hypertension.",
         symptoms={"insomnia": "present", "anxiety": "present", "hypertension|high blood pressure": "family"},
         never=[], name="Peter Lobo", age=31, gender="male"),
    dict(id="rash-new-soap", text="Good morning, this is a note for Zoya Khan, age 26 years, she has an itchy rash on both forearms since she changed her soap. No lip swelling, no breathlessness.",
         symptoms={"itchy rash|rash": "present", "lip swelling|swelling of lips|swollen lips": "denied", "breathlessness|shortness of breath|short of breath|difficulty breathing": "denied"},
         never=[], name="Zoya Khan", age=26, gender="female"),
    dict(id="flank-pain", text="Vikram Chauhan, 35 years old. He has severe flank pain on the left side since 4 in the morning with vomiting. There is blood in the urine. No fever.",
         symptoms={"flank pain|severe flank pain": "present", "vomiting": "present", "blood in the urine|blood in urine|hematuria|haematuria": "present", "fever": "denied"},
         never=[], name="Vikram Chauhan", age=35, gender="male"),
    dict(id="giddiness-old", text="Kamala Devi, she is about 73 years old. Giddiness on standing up since one week, and poor appetite. No fall and no fainting. She has high blood pressure for which she takes amlodipine.",
         symptoms={"giddiness|dizziness|light-headedness|lightheadedness": "present", "poor appetite|loss of appetite|reduced appetite": "present", "fall|falls": "denied", "fainting|syncope": "denied", "high blood pressure|hypertension": "present"},
         never=[], name="Kamala Devi", age=73, gender="female"),
    dict(id="throat-singer", text="The patient is Rohan Das, he is 24 years of age. Sore throat and hoarseness for five days. He had a fever at the start but that settled three days ago. No cough.",
         symptoms={"sore throat": "present", "hoarseness|hoarse voice": "present", "fever": "past", "cough": "denied"},
         never=[], name="Rohan Das", age=24, gender="male"),
    dict(id="red-eye", text="Ms. Teresa D'Souza, 29, has a red eye on the left with watering and itching since yesterday. No eye pain. Vision is normal.",
         symptoms={"red eye|eye redness|redness of eye": "present", "watering|watering eye|watery eye|watering of eyes": "present", "itching|eye itching|itchy eye": "present", "eye pain": "denied"},
         never=[], name="Teresa D'Souza", age=29, gender="female"),
    dict(id="piles-clerk", text="Mahesh Joshi, age 52, office clerk. He has piles with bleeding while passing stool, and constipation on and off. No abdominal pain, no weight loss. An uncle had colon cancer.",
         symptoms={"piles|haemorrhoids|hemorrhoids": "present", "bleeding while passing stool|bleeding|rectal bleeding": "present", "constipation": "present", "abdominal pain": "denied", "weight loss": "denied", "colon cancer|bowel cancer": "family"},
         never=[], name="Mahesh Joshi", age=52, gender="male"),
    dict(id="frozen-shoulder", text="Follow up of Helen Varghese, a 56 year old lady with diabetes. Right shoulder pain and shoulder stiffness for three months, she cannot comb her hair. No neck pain, no numbness in the hand.",
         symptoms={"diabetes|diabetes mellitus": "present", "shoulder pain|right shoulder pain": "present", "shoulder stiffness|stiff shoulder": "present", "neck pain": "denied", "numbness in the hand|numbness in hand|hand numbness|numbness": "denied"},
         never=[], name="Helen Varghese", age=56, gender="female"),
    # harder dictations
    dict(id="dengue-suspected", text="Salman Qureshi, 27 years old man, high fever for four days with joint pain and pain behind the eyes. I suspect dengue, so I am sending a blood test. No rash so far.",
         symptoms={"high fever|fever": "present", "joint pain": "present", "pain behind the eyes|retro-orbital pain|eye pain": "present", "dengue|dengue fever": "uncertain", "rash": "denied"},
         never=[], name="Salman Qureshi", age=27, gender="male"),
    dict(id="family-many", text="Deepa Menon is 40 and has come for a routine check. Her father had a stroke at 62, her mother has diabetes, and her elder brother has high cholesterol. She herself has no complaints except mild knee pain.",
         symptoms={"stroke": "family", "diabetes|diabetes mellitus": "family", "high cholesterol|hypercholesterolemia|hyperlipidemia": "family", "knee pain|mild knee pain": "present"},
         never=[], name="Deepa Menon", age=40, gender="female"),
    dict(id="qa-chest", text="Any chest pain or swelling in the legs? No, doctor, only breathlessness when I climb stairs. Have you had tuberculosis before? Yes, ten years ago, I finished the full treatment and was cured.",
         symptoms={"chest pain": "denied", "breathlessness|shortness of breath|short of breath": "present", "swelling in the legs|leg swelling|swollen legs|swelling": "denied", "tuberculosis|tb": "past"},
         never=[], name=None, age=None, gender=None),
    dict(id="safety-net-child", text="Six year old Aarav Mishra, he has a mild fever and a cough since last evening. He is drinking well. I told the parents to bring him back at once if he gets a fit or any trouble breathing.",
         symptoms={"fever|mild fever": "present", "cough": "present"},
         never=["fit|fits|seizure|seizures", "trouble breathing|difficulty breathing|breathlessness|shortness of breath"], name="Aarav Mishra", age=6, gender="male"),
    dict(id="denied-list", text="Padma Rao, 48 years old lady, here for tiredness. She denies fever, night sweats, weight loss, cough or heavy periods. Could be anaemia, we will check her haemoglobin.",
         symptoms={"tiredness|tired|fatigue": "present", "fever": "denied", "night sweats|night sweat": "denied", "weight loss": "denied", "cough": "denied", "heavy periods|heavy period|heavy menstrual bleeding|menorrhagia": "denied", "anaemia|anemia": "uncertain"},
         never=[], name="Padma Rao", age=48, gender="female"),
    dict(id="no-improvement", text="Review of Mr. Stephen Kurian, 63. There is no improvement in his cough and no change in the wheezing even after the inhaler. The fever has gone completely. He has COPD.",
         symptoms={"cough": "present", "wheezing|wheeze": "present", "fever": "past", "copd|chronic obstructive pulmonary disease": "present"},
         never=[], name="Stephen Kurian", age=63, gender="male"),
    dict(id="denial-then-present", text="There is no vomiting but he does have severe abdominal pain on the right side since morning. Possible appendicitis, so I am referring him to the surgeon. Patient is Nikhil Saxena, 17 years.",
         symptoms={"vomiting": "denied", "abdominal pain|severe abdominal pain": "present", "appendicitis": "uncertain"},
         never=[], name="Nikhil Saxena", age=17, gender="male"),
    dict(id="wife-vs-patient", text="Abdul Mujawar, 38 years. His wife has a cough and a cold, but he has only a headache and a blocked nose. This may be sinusitis.",
         symptoms={"cough": "family", "cold|common cold": "family", "headache": "present", "blocked nose|nasal congestion|stuffy nose": "present", "sinusitis": "uncertain"},
         never=[], name="Abdul Mujawar", age=38, gender="male"),
    dict(id="mother-speaks", text="My son Ishaan has been scratching his head all week and he has a skin rash on the neck. He is 7. His sister Tara had head lice last month. He does not have any fever.",
         symptoms={"scratching his head|itchy scalp|scalp itching|itching|itchy head": "present", "skin rash|rash|rash on the neck": "present", "head lice|lice": "family", "fever": "denied"},
         never=[], name="Ishaan", age=7, gender="male"),
    dict(id="epilepsy-grandfather", text="Young woman of 21, Ritika Mondal, has been having fainting spells almost every week, the latest one today. No tongue bite and no loss of bladder control. Epilepsy is there in her paternal grandfather.",
         symptoms={"fainting spells|fainting spell|fainting|syncope": "present", "tongue bite|tongue biting": "denied", "loss of bladder control|urinary incontinence|incontinence": "denied", "epilepsy": "family"},
         never=[], name="Ritika Mondal", age=21, gender="female"),
    dict(id="baby-months", text="Baby Vihaan Shetty is 8 months old, he has loose stools and a nappy rash since three days. No vomiting. I have explained to the mother to watch for dehydration.",
         symptoms={"loose stools|loose stool|loose motions|diarrhoea|diarrhea": "present", "nappy rash|diaper rash": "present", "vomiting": "denied"},
         never=["dehydration"], name="Vihaan Shetty", age=None, gender="male"),
    dict(id="childhood-asthma", text="Patient is Maria Gomes, a 34 year old woman. She had asthma as a child but has been free of it since the age of twelve. Now she has a dry cough for three weeks, query whooping cough.",
         symptoms={"asthma": "past", "dry cough|cough": "present", "whooping cough|pertussis": "uncertain"},
         never=[], name="Maria Gomes", age=34, gender="female"),
    dict(id="steroid-advice", text="Balwinder Singh, 59 years old gentleman, has rheumatoid arthritis with swollen fingers. I am starting prednisolone. I warned him that it can cause stomach ulcers and weight gain, and he should take it after food.",
         symptoms={"rheumatoid arthritis": "present", "swollen fingers|finger swelling|swollen finger": "present"},
         never=["stomach ulcers|stomach ulcer|peptic ulcer", "weight gain"], name="Balwinder Singh", age=59, gender="male"),
    dict(id="daughter-reports", text="The daughter, Shalini, is giving the history. Her father, Mr. Venkatesh Murthy, is 78 and has had memory loss for about a year. He has tremors in the right hand. Parkinson's disease is a possibility. No falls.",
         symptoms={"memory loss|forgetfulness": "present", "tremors|tremor|tremors in the right hand|hand tremor": "present", "parkinson's disease|parkinson's|parkinsons disease|parkinson disease": "uncertain", "falls|fall": "denied"},
         never=[], name="Venkatesh Murthy", age=78, gender="male"),
    dict(id="qa-stomach", text="I have stomach pain since two days, doctor. Is there any vomiting? No. And loose motions? Yes, four times since morning, and my aunt has ulcers so I am worried.",
         symptoms={"stomach pain|abdominal pain|stomach ache|stomachache": "present", "vomiting": "denied", "loose motions|loose motion|diarrhoea|diarrhea|loose stools": "present", "ulcers|ulcer|stomach ulcer|peptic ulcer": "family"},
         never=[], name=None, age=None, gender=None),
    dict(id="past-typhoid", text="Irfan Siddiqui, 30 years male. He was treated for typhoid in June and for malaria the year before, both fully cured. At present he only has a toothache.",
         symptoms={"typhoid|typhoid fever": "past", "malaria": "past", "toothache|tooth pain|dental pain": "present"},
         never=[], name="Irfan Siddiqui", age=30, gender="male"),
    dict(id="pregnant-advice", text="Pooja Wagle, 25 years old, is 20 weeks pregnant. She has leg cramps at night and mild ankle swelling. The morning sickness she had in the first three months has stopped. She knows to come straight away if there is any bleeding or severe headache.",
         symptoms={"pregnant|pregnancy": "present", "leg cramps|leg cramp": "present", "ankle swelling|swollen ankles|mild ankle swelling": "present", "morning sickness": "past"},
         never=["bleeding|vaginal bleeding", "headache|severe headache"], name="Pooja Wagle", age=25, gender="female"),
    dict(id="chest-infection-query", text="Mr. Albert Rebello is an 81 year old. Cough with phlegm and loss of appetite for a week. There is a suspicion of pneumonia, so a chest X-ray is ordered. His late wife had tuberculosis many years back.",
         symptoms={"cough|cough with phlegm|productive cough": "present", "phlegm|sputum": "present", "loss of appetite|poor appetite": "present", "pneumonia": "uncertain", "tuberculosis|tb": "family"},
         never=[], name="Albert Rebello", age=81, gender="male"),
    dict(id="breast-lump", text="Forty four year old Mrs. Rukmini Hegde has noticed a breast lump on the left side since one month. No nipple discharge, no pain. Breast cancer in her maternal aunt and ovarian cancer in a cousin.",
         symptoms={"breast lump|lump in breast": "present", "nipple discharge": "denied", "pain|breast pain": "denied", "breast cancer": "family", "ovarian cancer": "family"},
         never=[], name="Rukmini Hegde", age=44, gender="female"),
    dict(id="stone-again", text="This is Karan Thakkar, aged 37. He had kidney stones in 2021 which were removed. Now he has burning urination, and a urine infection is suspected. No fever or chills.",
         symptoms={"kidney stones|kidney stone|renal calculi|renal stones|renal stone": "past", "burning urination|burning micturition|painful urination|dysuria": "present", "urine infection|urinary tract infection|uti|urinary infection": "uncertain", "fever": "denied", "chills|chill": "denied"},
         never=[], name="Karan Thakkar", age=37, gender="male"),
    dict(id="son-eczema", text="Patient is Leela Nambiar, 32 years. Her son has eczema, while she herself has a fungal infection between the toes. She has no nosebleeds.",
         symptoms={"eczema|atopic dermatitis": "family", "fungal infection|athlete's foot|tinea pedis": "present", "nosebleeds|nosebleed|epistaxis": "denied"},
         never=[], name="Leela Nambiar", age=32, gender="female"),
    dict(id="unsure-onset", text="Chandran Nair, 65 years old. Numbness in both hands for two months. He is not sure whether he has had any weight loss. It could be carpal tunnel syndrome. He had shingles two years ago, now healed.",
         symptoms={"numbness in both hands|numbness|hand numbness|numbness in hands": "present", "weight loss": "uncertain", "carpal tunnel syndrome|carpal tunnel": "uncertain", "shingles|herpes zoster": "past"},
         never=[], name="Chandran Nair", age=65, gender="male"),
    dict(id="palpitations-thyroid", text="Woman in her twenties, name Emily Joseph. Palpitations and sweating for a month, and hyperthyroidism is suspected. Her twin sister has goitre. The diarrhoea she had last week has settled. If the palpitations come with fainting she must go to the hospital.",
         symptoms={"palpitations|palpitation": "present", "sweating|excessive sweating": "present", "hyperthyroidism|overactive thyroid": "uncertain", "goitre|goiter": "family", "diarrhoea|diarrhea|loose motions": "past"},
         never=["fainting|syncope"], name="Emily Joseph", age=None, gender="female"),
]


FIELDS = {"present": "symptoms", "denied": "denied_symptoms", "past": "past_symptoms",
          "uncertain": "uncertain_symptoms", "family": "family_history"}


def _words(text):
    return {w.rstrip("s") for w in re.findall(r"[a-z]+", text.lower())}


def same(options, item):
    """The record may use more words ("severe headache") or its own standard name ("fatigue" for "tired")."""
    from vocabulary import SYMPTOMS

    names = options.split("|")
    names += [name for name, phrases in SYMPTOMS.items() if set(names) & set(phrases)]
    return any(_words(n) <= _words(item) for n in names)


def score(case):
    """(mistakes, statuses that were right, conditions wrongly recorded as the patient's present ones)"""
    from nlp_pipeline import extract_insights

    got = extract_insights(case["text"])
    items = [(item.split(": ")[-1], status) for status, field in FIELDS.items() for item in got.get(field, [])]
    mistakes, right, wrongly = [], Counter(), []
    for options, status in case["symptoms"].items():
        have = {s for item, s in items if same(options, item)}
        right[status] += have == {status}
        if have != {status}:
            mistakes.append(f"{options}: {' and '.join(sorted(have)) or 'missing'}, need {status}")
    for item, status in items:
        need = {s for options, s in case["symptoms"].items() if same(options, item)}
        if not need:
            mistakes.append(f"{item}: {status}, need nothing")
        if status == "present" and "present" not in need:
            wrongly.append(item)
    mistakes += [f"{k}: {got[k]!r}, need {case[k]!r}" for k in ("name", "age", "gender") if got[k] != case[k]]
    return mistakes, right, wrongly


if __name__ == "__main__":
    total, right, wrongly, person, perfect = Counter(), Counter(), 0, Counter(), 0
    for case in CASES:
        mistakes, good, wrong = score(case)
        total.update(case["symptoms"].values())
        right += good
        wrongly += len(wrong)
        perfect += not mistakes
        for k in ("name", "age", "gender"):
            person[k] += not any(m.startswith(k + ": ") for m in mistakes)
        print("FAIL" if mistakes else "PASS", case["id"])
        for line in mistakes:
            print("       ", line)
    print(f"\n{perfect} of {len(CASES)} dictations fully right")
    for status in FIELDS:
        print(f"{status:10} {right[status]} of {total[status]}")
    print(f"wrongly recorded as present: {wrongly}")
    print("  ".join(f"{k} {person[k]} of {len(CASES)}" for k in ("name", "age", "gender")))
