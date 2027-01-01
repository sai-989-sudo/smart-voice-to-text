"""Fair test for milestone 1: python evaluation/fresh_milestone_1.py

Written before the milestone code. Do not run it while building. Run it once at
the end and publish that first result. Every patient is invented.

knew_code  True when the writer had already read the safety code. Those cases are
           easier than cases from someone who had not
medicines  the status each medicine must have. A brand is written without its strength.
             plan       prescribed or continued by the doctor today
             current    the patient already takes it
             stopped    taken in the past, or stopped today
             retracted  suggested, then taken back
             allergy    the patient is allergic to it
           No other medicine may appear as plan or current.
doses      the dose that must be recorded, where one is said
warnings   the warnings that must be raised. Empty means none may be raised
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))

CASES = [
    # normal dictations: no warning may appear
    dict(id="plain-1", knew_code=True, text="Patient Meena Joshi, 34 year old female, has a sore throat. Prescribed cefixime 200 mg twice a day for five days.",
         medicines={"cefixime": "plan"}, doses={"cefixime": "200 mg"}, warnings=[]),
    dict(id="plain-2", knew_code=True, text="Mr. Harish Patel is 61 years old. He already takes amlodipine 5 mg daily. Prescribed rosuvastatin 10 mg at night.",
         medicines={"amlodipine": "current", "rosuvastatin": "plan"}, doses={"rosuvastatin": "10 mg"}, warnings=[]),
    dict(id="plain-3", knew_code=True, text="Sunita is a 29 year old woman with vomiting. I have given her ondansetron 4 mg.",
         medicines={"ondansetron": "plan"}, doses={"ondansetron": "4 mg"}, warnings=[]),
    dict(id="plain-4", knew_code=True, text="Known diabetic, currently on metformin 500 mg twice a day. Sugar is still high. Adding glimepiride 1 mg before breakfast.",
         medicines={"metformin": "current", "glimepiride": "plan"}, doses={"glimepiride": "1 mg"}, warnings=[]),
    dict(id="plain-5", knew_code=True, text="He was started on levothyroxine 50 mcg once daily.",
         medicines={"levothyroxine": "plan"}, doses={"levothyroxine": "50 mcg"}, warnings=[]),
    dict(id="plain-6", knew_code=True, text="Rahul has loose motions since morning. No blood in stool. Advised plenty of fluids and rest. No medicines today.",
         medicines={}, warnings=[]),
    dict(id="plain-7", knew_code=True, text="Her blood pressure is well controlled. Continue telmisartan 40 mg once a day and review after one month.",
         medicines={"telmisartan": "plan"}, doses={"telmisartan": "40 mg"}, warnings=[]),
    dict(id="brand-1", knew_code=True, text="Prescribed Azithral 500 once a day for three days.",
         medicines={"azithral": "plan"}, doses={"azithral": "500 mg"}, warnings=[]),
    dict(id="brand-2", knew_code=True, text="She has acidity. Give Pan 40 before breakfast for two weeks.",
         medicines={"pan": "plan"}, doses={"pan": "40 mg"}, warnings=[]),
    dict(id="brand-3", knew_code=True, text="He is already taking Ecosprin 75. Prescribed Crocin 500 for the fever.",
         medicines={"ecosprin": "current", "crocin": "plan"}, doses={"crocin": "500 mg"}, warnings=[]),
    dict(id="allergy-safe-1", knew_code=True, text="Allergic to penicillin. Prescribed azithromycin 250 mg once a day.",
         medicines={"penicillin": "allergy", "azithromycin": "plan"}, doses={"azithromycin": "250 mg"}, warnings=[]),
    dict(id="allergy-safe-2", knew_code=True, text="She has a sulfa allergy. Prescribed nitrofurantoin 100 mg twice a day for burning urination.",
         medicines={"nitrofurantoin": "plan"}, doses={"nitrofurantoin": "100 mg"}, warnings=[]),
    dict(id="no-allergy", knew_code=True, text="He has no known drug allergies. Prescribed amoxicillin 500 mg three times a day.",
         medicines={"amoxicillin": "plan"}, doses={"amoxicillin": "500 mg"}, warnings=[]),
    dict(id="stopped-1", knew_code=True, text="She used to take atenolol but came off it last year. Prescribed ramipril 5 mg daily.",
         medicines={"atenolol": "stopped", "ramipril": "plan"}, doses={"ramipril": "5 mg"}, warnings=[]),
    dict(id="stopped-2", knew_code=True, text="Stop diclofenac because of the stomach pain. Prescribed omeprazole 20 mg.",
         medicines={"diclofenac": "stopped", "omeprazole": "plan"}, doses={"omeprazole": "20 mg"}, warnings=[]),
    dict(id="denied", knew_code=True, text="He is not on any blood thinners and does not take aspirin. Prescribed cetirizine 10 mg at night.",
         medicines={"cetirizine": "plan"}, doses={"cetirizine": "10 mg"}, warnings=[]),
    dict(id="family", knew_code=True, text="His father takes warfarin. The patient takes no medicines. Prescribed ibuprofen 400 mg for the knee pain.",
         medicines={"ibuprofen": "plan"}, doses={"ibuprofen": "400 mg"}, warnings=[]),
    dict(id="hypothetical", knew_code=True, text="If the cough does not settle we could try montelukast. For now prescribed levocetirizine 5 mg at night.",
         medicines={"levocetirizine": "plan"}, doses={"levocetirizine": "5 mg"}, warnings=[]),
    dict(id="three-drugs", knew_code=True, text="Prescribed paracetamol 650 mg three times a day, cetirizine 10 mg at night and pantoprazole 40 mg in the morning.",
         medicines={"paracetamol": "plan", "cetirizine": "plan", "pantoprazole": "plan"},
         doses={"paracetamol": "650 mg", "cetirizine": "10 mg", "pantoprazole": "40 mg"}, warnings=[]),
    dict(id="actually-harmless", knew_code=True, text="Prescribed losartan 50 mg daily. Actually his pressure looks much better today.",
         medicines={"losartan": "plan"}, doses={"losartan": "50 mg"}, warnings=[]),

    # allergies
    dict(id="allergy-1", knew_code=True, text="Patient has an allergy to penicillin. Prescribed ampicillin 500 mg four times a day.",
         medicines={"penicillin": "allergy", "ampicillin": "plan"}, doses={"ampicillin": "500 mg"}, warnings=["allergy_class_conflict"]),
    dict(id="allergy-2", knew_code=True, text="She is allergic to sulfa drugs. Prescribed Bactrim twice a day for three days.",
         medicines={"bactrim": "plan"}, warnings=["allergy_class_conflict"]),
    dict(id="allergy-3", knew_code=True, text="Allergic to ibuprofen. Prescribed Brufen 400 after food.",
         medicines={"ibuprofen": "allergy", "brufen": "plan"}, doses={"brufen": "400 mg"}, warnings=["allergy_conflict"]),
    dict(id="allergy-late", knew_code=True, text="Prescribed amoxicillin 250 mg three times a day. She mentions she is allergic to penicillin.",
         medicines={"amoxicillin": "plan", "penicillin": "allergy"}, doses={"amoxicillin": "250 mg"}, warnings=["allergy_class_conflict"]),
    # the same medicine twice
    dict(id="twice-1", knew_code=True, text="Prescribed Calpol 500 for fever and Dolo 650 for body pain.",
         medicines={"calpol": "plan", "dolo": "plan"}, doses={"calpol": "500 mg", "dolo": "650 mg"}, warnings=["duplicate_ingredient"]),
    dict(id="twice-2", knew_code=True, text="Start Telma 40 every morning. Also prescribed telmisartan 20 mg at night.",
         medicines={"telma": "plan", "telmisartan": "plan"}, doses={"telma": "40 mg", "telmisartan": "20 mg"}, warnings=["duplicate_ingredient"]),
    dict(id="twice-current", knew_code=True, text="He already takes Glycomet 500 twice a day. Prescribed metformin 500 mg twice a day.",
         medicines={"glycomet": "current", "metformin": "plan"}, doses={"metformin": "500 mg"}, warnings=["duplicate_ingredient"]),
    # a changed dose
    dict(id="dose-1", knew_code=True, text="Prescribed prednisolone 20 mg, no sorry, 10 mg once a day for five days.",
         medicines={"prednisolone": "plan"}, doses={"prednisolone": "10 mg"}, warnings=["dose_corrected"]),
    dict(id="dose-2", knew_code=True, text="Give her amlodipine 10, I mean 5 milligrams, once daily.",
         medicines={"amlodipine": "plan"}, doses={"amlodipine": "5 mg"}, warnings=["dose_corrected"]),
    # taken back
    dict(id="back-1", knew_code=True, text="Prescribed tramadol 50 mg. No, cancel that, he is driving home. Prescribed paracetamol 500 mg instead.",
         medicines={"tramadol": "retracted", "paracetamol": "plan"}, doses={"paracetamol": "500 mg"}, warnings=["retracted"]),
    dict(id="back-2", knew_code=True, text="Start atorvastatin 20 mg. On second thought let's hold off on that until the liver tests are back.",
         medicines={"atorvastatin": "retracted"}, warnings=["retracted"]),
    dict(id="back-3", knew_code=True, text="I will give ciprofloxacin 500 mg. Actually, let's use nitrofurantoin 100 mg twice a day.",
         medicines={"ciprofloxacin": "retracted", "nitrofurantoin": "plan"}, doses={"nitrofurantoin": "100 mg"}, warnings=["retracted"]),
    # misheard names
    dict(id="misheard-1", knew_code=True, text="Prescribed clopidogril 75 mg once a day.",
         medicines={}, warnings=["possible_mishearing"]),
    dict(id="misheard-2", knew_code=True, text="He was prescribed sir tray lean 50 mg in the morning.",
         medicines={}, warnings=["possible_mishearing"]),
    dict(id="misheard-3", knew_code=True, text="She was started on level thyroxin 25 mcg every morning.",
         medicines={}, warnings=["possible_mishearing"]),
    # two problems together
    dict(id="two-problems", knew_code=True, text="Allergic to penicillin. Start Augmentin 625 twice a day. No, scratch that. Prescribed azithromycin 250, sorry, 500 mg once a day for three days.",
         medicines={"penicillin": "allergy", "augmentin": "retracted", "azithromycin": "plan"},
         doses={"azithromycin": "500 mg"}, warnings=["retracted", "dose_corrected"]),
]


def problems(case):
    from safety import analyse_visit

    result = analyse_visit(case["text"])
    got = {}
    for m in result["medications"]:
        name = m["drug"].rstrip("0123456789. ")
        got[name] = {"historical": "stopped"}.get(m["status"], m["status"]), m
    found = [f"{name}: status {got.get(name, ('missing',))[0]}, need {status}"
             for name, status in case["medicines"].items() if got.get(name, ("missing",))[0] != status]
    found += [f"{name}: wrongly {status}" for name, (status, _) in got.items()
              if status in ("plan", "current") and name not in case["medicines"]]
    for name, dose in case.get("doses", {}).items():
        m = got.get(name, (None, {}))[1]
        have = f"{m['dose']:g} {m.get('unit')}" if m.get("dose") is not None else None
        if have != dose:
            found.append(f"{name}: dose {have}, need {dose}")
    codes = {i["code"] for i in result["review"]["needs_your_eyes"] + result["review"]["other"]}
    return found, set(case["warnings"]) - codes, codes - set(case["warnings"])


if __name__ == "__main__":
    right = caught = false = 0
    for case in CASES:
        found, missed, extra = problems(case)
        right += not (found or missed or extra)
        caught += len(case["warnings"]) - len(missed)
        false += len(extra)
        print("PASS" if not (found or missed or extra) else "FAIL", case["id"])
        for line in found + [f"missing warning {c}" for c in sorted(missed)] + [f"false warning {c}" for c in sorted(extra)]:
            print("       ", line)
    print(f"\n{right} of {len(CASES)} dictations fully right")
    print(f"{caught} of {sum(len(c['warnings']) for c in CASES)} warnings caught, {false} false warnings")
