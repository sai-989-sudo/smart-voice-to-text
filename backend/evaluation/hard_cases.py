"""Realistic sentences, with what the app must record: python evaluation/hard_cases.py

This is a to-do list, not a score to publish. Fixing the app until these pass is
the point, so passing them does not prove it works on anything new.

record    fields that must match exactly
warnings  safety codes that must be raised (empty means none may be raised)
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))

CASES = [
    # medicines and safety
    dict(id="allergy-dictated", text="She is allergic to penicillin. Prescribed amoxicillin 500 mg three times a day.",
         record=dict(prescribed_medications=["amoxicillin"]), warnings=["allergy_class_conflict"]),
    dict(id="allergy-brand", text="He is allergic to penicillin. I am starting him on Augmentin 625 twice a day.",
         record=dict(prescribed_medications=["augmentin"]), warnings=["allergy_class_conflict"]),
    dict(id="dose-corrected", text="Start metformin 500, sorry, 850 mg twice a day.",
         record=dict(symptoms=[], prescribed_medications=["metformin"]), warnings=["dose_corrected"]),
    dict(id="taken-back", text="Let's start prednisone 40 mg. Actually, scratch that, we will wait for the labs.",
         record=dict(prescribed_medications=[]), warnings=["retracted"]),
    dict(id="same-drug-twice", text="Prescribed Dolo 650 and paracetamol 500 mg.",
         record=dict(symptoms=[]), warnings=["duplicate_ingredient"]),
    dict(id="take-means-prescribed", text="Take azithromycin 500 mg once a day for three days.",
         record=dict(prescribed_medications=["azithromycin"]), warnings=[]),
    dict(id="switched-drug", text="He stopped taking aspirin and is now on clopidogrel.",
         record=dict(prescribed_medications=[], other_medications=["clopidogrel"]), warnings=[]),
    dict(id="no-false-alarm", text="Prescribed atorvastatin 20 mg at night, continue losartan 50 mg.",
         record=dict(prescribed_medications=["atorvastatin", "losartan"]), warnings=[]),
    # symptoms
    dict(id="family-history", text="Her mother has diabetes. She has a cough.", record=dict(symptoms=["cough"])),
    dict(id="past-symptom", text="He had a fever last week but it is gone now. He has a headache.",
         record=dict(symptoms=["headache"])),
    dict(id="question-answer", text="Do you have any chest pain? No. Any cough? Yes.",
         record=dict(symptoms=["cough"], denied_symptoms=["chest pain"])),
    dict(id="if-it-returns", text="If the fever comes back, take ibuprofen.", record=dict(symptoms=[])),
    dict(id="list-denied", text="No cough, cold or fever.",
         record=dict(symptoms=[], denied_symptoms=["cough", "cold", "fever"])),
    dict(id="no-improvement", text="Patient reports no improvement in his cough.",
         record=dict(symptoms=["cough"], denied_symptoms=[])),
    dict(id="not-sure", text="Not sure if she has asthma.", record=dict(symptoms=[])),
    # who the patient is
    dict(id="nephew", text="The patient is Dr. Rao's nephew, Arjun, 12 years old.",
         record=dict(name="Arjun", age=12, gender="male")),
    dict(id="age-after-comma", text="Mrs. Mary Thomas, wife of John Thomas, 48 years, has knee pain.",
         record=dict(name="Mary Thomas", age=48, gender="female")),
]


def problems(case):
    from nlp_pipeline import extract_insights
    from safety import analyse_visit

    got = extract_insights(case["text"])
    found = [f"{k}: got {got[k]!r}, need {v!r}" for k, v in case["record"].items() if got[k] != v]
    if "warnings" in case:
        review = analyse_visit(case["text"])["review"]
        codes = {i["code"] for i in review["needs_your_eyes"] + review["other"]}
        found += [f"missing warning {c}" for c in case["warnings"] if c not in codes]
        found += [f"false warning {c}" for c in sorted(codes) if c not in case["warnings"]]
    return found


if __name__ == "__main__":
    passed = 0
    for case in CASES:
        found = problems(case)
        passed += not found
        print("PASS" if not found else "TODO", case["id"])
        for line in found:
            print("       ", line)
    print(f"\n{passed} of {len(CASES)} pass")
