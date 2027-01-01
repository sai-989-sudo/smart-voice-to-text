"""Make conditions.txt, the list of symptom and disease names, from two public ontologies (both CC0).

./evaluation/get_data.sh --terms && ../.venv/bin/python build_conditions.py
"""
import re
from pathlib import Path

from wordfreq import zipf_frequency

from safety.lexicon import load

HERE = Path(__file__).parent
# Too general to record, or not about a symptom when said in a visit
_TOO_GENERAL = {"disease", "syndrome", "symptom", "symptoms", "disorder", "infection", "shock", "wasting", "sign", "pain", "abortion", "pregnancy",
                "blood pressure", "hopping", "discharge", "crabs", "shakes"}


def terms(file):
    for block in (HERE / "data" / "ontology" / file).read_text().split("\n[Term]\n")[1:]:
        if "is_obsolete: true" not in block:
            yield from re.findall(r"^name: (.+)$", block, re.M) + re.findall(r'^synonym: "(.+?)" EXACT', block, re.M)


def main():
    medicines, kept = load().generics, set()
    for term in [*terms("symp.obo"), *terms("doid.obo")]:
        if re.search(r"[A-Z].*[A-Z]|\d[a-z]|[^A-Za-z0-9' -]", term):
            continue  # abbreviations such as COLD and ARTS are ordinary words when spoken
        term = term.lower()
        words = term.split()
        if len(words) > 5 or len(term) < 4 or term in _TOO_GENERAL or term in medicines:
            continue
        if len(words) == 1 and zipf_frequency(term, "en") >= 5.2:
            continue
        kept.add(term)
        kept.add(term.replace("anemia", "anaemia").replace("edema", "oedema").replace("rrhea", "rrhoea").replace("hemo", "haemo"))
    (HERE / "conditions.txt").write_text("\n".join(sorted(kept)) + "\n")
    print(len(kept), "names")


if __name__ == "__main__":
    main()
