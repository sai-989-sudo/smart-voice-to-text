"""Score whole records from real people reading 20 invented cases. docs/VOLUNTEERS.md says how to record them.

python evaluation/volunteers.py                score data/volunteers/<person>/<case number>.m4a (or wav, mp3, webm)
python evaluation/volunteers.py --folder X     score another folder laid out the same way
python evaluation/volunteers.py --sheet        print the cases to read aloud
Every case is right when typed, so each mistake counted here comes from speech.
"""
import argparse
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path[:0] = [str(Path(__file__).parents[1]), str(Path(__file__).parent)]
import fresh_milestone_1 as medicine_cases
import fresh_milestone_2 as symptom_cases
from drug_names import correct_medicines
from evaluate_audio import word_errors, words
from nlp_pipeline import analyse

IDS = """plain-1 plain-4 brand-3 allergy-1 allergy-3 dose-1 back-3 stopped-1 three-drugs two-problems
ramesh-sugar lakshmi-fever loose-motions uti-woman knee-arthritis piles-clerk past-typhoid wife-vs-patient son-eczema qa-chest""".split()
ALL = {c["id"]: c for c in medicine_cases.CASES + symptom_cases.CASES}
CASES = [ALL[i] for i in IDS]


def mistakes(case, text):
    """What the record gets wrong when the app hears this text."""
    case = {**case, "text": text}
    if "symptoms" in case:
        return symptom_cases.score(case)[0]
    found, missed, _ = medicine_cases.problems(case)
    return found + [f"missing warning {code}" for code in sorted(missed)]


def result(case, heard):
    """("right", "asked", "name" or "silent", what was wrong). "asked": wrong, but saving is blocked until a person answers.
    "name": only the patient's name is wrong, and nothing asks about it."""
    fixed, corrections = correct_medicines(heard)
    if not (wrong := mistakes(case, fixed)):
        return "right", []
    # the case may expect a question of its own ("allergy"); only an extra one points at the mishearing
    asked = [c["code"] for c in analyse(fixed, corrections)[1] if c["severity"] == "high"]
    if set(asked) - set(case.get("warnings", [])):
        return "asked", wrong
    return "name" if all(w.startswith("name: ") for w in wrong) else "silent", wrong


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--folder", type=Path, default=Path(__file__).parents[1] / "data" / "volunteers")
    parser.add_argument("--sheet", action="store_true")
    args = parser.parse_args()
    if args.sheet:
        for number, case in enumerate(CASES, 1):
            print(f"{number}. {case['text']}\n")
        return
    import speech

    files = sorted(f for f in args.folder.glob("*/*") if f.stem.isdigit() and 1 <= int(f.stem) <= len(CASES))
    if not files:
        raise SystemExit(f"No recordings in {args.folder}. See docs/VOLUNTEERS.md.")
    people, errors, total = defaultdict(Counter), 0, 0
    for file in files:
        case = CASES[int(file.stem) - 1]
        heard = speech.transcribe_audio(str(file))
        verdict, wrong = result(case, heard)
        people[file.parent.name][verdict] += 1
        errors += word_errors(words(case["text"]), words(heard))
        total += len(words(case["text"]))
        if wrong:
            print(f"{verdict:6} {file.parent.name}/{file.stem}: {heard}")
            for line in wrong:
                print("        ", line)
    print(f"\n{len(files)} recordings, {len(people)} people, words wrong {errors / total:.1%}")
    for person, n in [*people.items(), ("everyone", sum(people.values(), Counter()))]:
        print(f"  {person:10} right {n['right']}   wrong but asked {n['asked']}   only the name wrong {n['name']}   wrong and silent {n['silent']}")


if __name__ == "__main__":
    main()
