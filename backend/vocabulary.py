"""Everyday terms that back up the trained model.

It learned mostly from medical abstracts and read sentences, so it misses some
words that patients and doctors say aloud. These lists back it up. Each symptom
maps the ways people say it to one standard name.
"""

import re

SYMPTOMS = {
    "fever": ["fever", "fevers", "feverish", "high temperature"],
    "chills": ["chills", "shivering"],
    "cough": ["cough", "coughing", "dry cough", "wet cough"],
    "headache": ["headache", "headaches", "head pain"],
    "migraine": ["migraine", "migraines"],
    "sore throat": ["sore throat", "throat pain"],
    "runny nose": ["runny nose", "blocked nose", "nasal congestion"],
    "shortness of breath": [
        "shortness of breath", "short of breath", "breathlessness",
        "difficulty breathing", "trouble breathing",
    ],
    "wheezing": ["wheezing", "wheeze"],
    "chest pain": ["chest pain", "chest tightness", "pain in the chest"],
    "palpitations": ["palpitations", "racing heart"],
    "nausea": ["nausea", "nauseous"],
    "vomiting": ["vomiting", "vomited", "throwing up"],
    "diarrhea": ["diarrhea", "diarrhoea", "loose motions", "loose stools"],
    "constipation": ["constipation", "constipated"],
    "abdominal pain": ["abdominal pain", "stomach pain", "stomach ache", "belly pain"],
    "heartburn": ["heartburn", "acid reflux", "acidity"],
    "loss of appetite": ["loss of appetite", "poor appetite", "no appetite"],
    "weight loss": ["weight loss", "lost weight"],
    "fatigue": ["fatigue", "tiredness", "tired", "weakness"],
    "dizziness": ["dizziness", "dizzy", "lightheaded", "light headed"],
    "back pain": ["back pain", "backache"],
    "joint pain": ["joint pain", "knee pain", "joint stiffness"],
    "muscle pain": ["muscle pain", "body aches", "body ache", "body pain"],
    "rash": ["rash", "rashes", "skin rash"],
    "itching": ["itching", "itchy"],
    "swelling": ["swelling", "swollen"],
    "burning urination": ["burning urination", "painful urination", "burning when urinating"],
    "frequent urination": ["frequent urination"],
    "blurred vision": ["blurred vision", "blurry vision"],
    "insomnia": ["insomnia", "trouble sleeping", "difficulty sleeping"],
    "anxiety": ["anxiety", "anxious"],
    "diabetes": ["diabetes", "diabetic"],
    "hypertension": ["hypertension", "high blood pressure"],
    "asthma": ["asthma", "asthmatic"],
    "pneumonia": ["pneumonia"],
}

# Everyday words that the ontologies behind conditions.txt do not have
EVERYDAY = """piles|dengue|cramps|snoring|ulcer|ulcers|sprain|fracture|burns|thyroid problem|heart problem|kidney problem|sugar problem
|hypertensive|epileptic|fits|seizures|giddiness|gas trouble|hair fall|white discharge|heavy periods|irregular periods|missed periods
|anaemic|anemic|sweating|bed sores|burning sensation|sleeplessness|watery eyes|watering eyes|sore eyes|blood in urine|blood in stool|blood in the urine|blood in the stool""".replace("\n", "").split("|")
_BODY = ("head|ear|eye|face|jaw|tooth|teeth|gum|mouth|tongue|throat|neck|shoulder|arm|elbow|wrist|hand|finger|thumb|chest|rib|breast|back|stomach|tummy|belly"
         "|abdominal|pelvic|flank|groin|hip|thigh|leg|knee|calf|shin|ankle|foot|feet|heel|toe|joint|muscle|bone|nerve|skin|period|menstrual|testicular|body")
ONLY_BODY = re.compile(rf"(?:(?:left|right|both|upper|lower|the|his|her)\s+)*(?:{_BODY})s?", re.I)
# "ear pain", "swollen ankles", "pain in the left shoulder"
BODY_COMPLAINT = (rf"\b(?:lower\s+|upper\s+)?(?:{_BODY})s?\s*(?:pains?|aches?|swelling|stiffness|cramps?|numbness|itching|infection|injury|bleeding)\b"
                  rf"|\b(?:swollen|painful|stiff|itchy|numb|bleeding)\s+(?:{_BODY})s?\b"
                  rf"|\b(?:pain|swelling|numbness|stiffness|itching|burning|tingling|weakness)\s+(?:in|on|of|around)\s+(?:the\s+|his\s+|her\s+|my\s+|both\s+)?"
                  rf"(?:left\s+|right\s+|lower\s+|upper\s+|both\s+)*(?:{_BODY})s?\b"
                  r"|(?<!feels )(?<!feeling )(?<!is )(?<!with )\bcold\b(?!\s+(?:hands?|feet|foot|water|weather|drinks?|food|air|sweats?|sores?|climate|extremit\w+|pack|compress\w*))")

MEDICINES = """
acetaminophen albuterol allopurinol alprazolam amitriptyline amlodipine amoxicillin aspirin atenolol
atorvastatin augmentin azithromycin cefixime cefuroxime cephalexin cetirizine
ciprofloxacin citalopram clarithromycin clonazepam clopidogrel codeine diclofenac dolo domperidone doxycycline duloxetine
escitalopram esomeprazole famotidine fluoxetine fluvoxamine furosemide gabapentin glimepiride
hydrochlorothiazide hydrocortisone ibuprofen insulin levocetirizine levofloxacin
levothyroxine lisinopril loperamide loratadine losartan melatonin metformin metoprolol
metronidazole montelukast naproxen nitrofurantoin omeprazole ondansetron
pantoprazole paracetamol penicillin prednisone ramipril ranitidine rosuvastatin
salbutamol sitagliptin sertraline simvastatin sumatriptan telmisartan tramadol trimethoprim
venlafaxine warfarin
""".split()
