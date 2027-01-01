"""Everyday terms that back up the trained model.

It learned mostly from medical abstracts and read sentences, so it misses some
words that patients and doctors say aloud. These lists back it up. Each symptom
maps the ways people say it to one standard name.
"""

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
