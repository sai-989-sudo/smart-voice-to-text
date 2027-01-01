"""Score the text pipeline on the labelled dictations: python evaluation/evaluate.py"""
import sys
from pathlib import Path

sys.path[:0] = [str(Path(__file__).parents[1]), str(Path(__file__).parent)]
from dictations import CASES
from nlp_pipeline import extract_insights


def prf(tp, fp, fn):
    p, r = tp / (tp + fp or 1), tp / (tp + fn or 1)
    return p, r, 2 * p * r / (p + r or 1)


def main(verbose=False):
    correct = dict.fromkeys(["name", "age", "gender"], 0)
    counts = {"symptoms": [0, 0, 0], "prescribed_medications": [0, 0, 0]}
    for text, name, age, gender, symptoms, drugs in CASES:
        got = extract_insights(text)
        for field, want in (("name", name), ("age", age), ("gender", gender)):
            correct[field] += got[field] == want
            if verbose and got[field] != want:
                print(f"  {field}: got {got[field]!r}, wanted {want!r}  <- {text[:60]}")
        for field, want in (("symptoms", symptoms), ("prescribed_medications", drugs)):
            have = set(got[field])
            for i, part in enumerate((have & want, have - want, want - have)):
                counts[field][i] += len(part)
            if verbose and have != want:
                print(f"  {field}: extra {have - want or '-'}, missed {want - have or '-'}  <- {text[:60]}")
    for field, n in correct.items():
        print(f"{field:24} {n}/{len(CASES)} correct")
    for field, c in counts.items():
        print("%-24s precision %.2f  recall %.2f  F1 %.2f" % (field, *prf(*c)))


if __name__ == "__main__":
    main(verbose="-v" in sys.argv)
