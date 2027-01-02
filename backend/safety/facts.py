"""What a medicine is for and who must not take it, in the words of its official US label (openFDA, CC0).

Made once and read offline, so the names of a patient's medicines are never sent anywhere.

    python -m safety.facts build   # asks api.fda.gov for the 200 most common ingredients and writes data/facts.db
"""
from __future__ import annotations

import json
import sqlite3
import sys
from collections import Counter
from contextlib import closing
from pathlib import Path

from .lexicon import SALT_SUFFIXES, VARIANTS, load

DATA = Path(__file__).resolve().parent / "data" / "facts.db"
# The label's own sections, in the order they are shown. A label uses the first or the second name for the same thing.
SECTIONS = [
    ("Serious warning", ["boxed_warning"]),
    ("What it is for", ["indications_and_usage"]),
    ("Who must not take it", ["contraindications", "do_not_use"]),
    ("Warnings", ["warnings_and_cautions", "warnings"]),
    ("Ask a doctor first", ["ask_doctor"]),
    ("Other medicines", ["drug_interactions", "ask_doctor_or_pharmacist"]),
    ("Pregnancy", ["pregnancy", "pregnancy_or_breast_feeding"]),
]
NEEDED = {"What it is for", "Who must not take it"}
MIXES_KEPT = 5  # lexicon.py keeps at most five mixes for a brand


def lookup(name: str, dose: str = "", path: Path = DATA) -> dict:
    """The ingredients of a medicine, each with its facts or None. No ingredients: the name is not known.

    unsure: the brand is sold with different ingredients, so the person has to read the pack.
    incomplete: some of its ingredients may be missing here.
    """
    lex = load()
    hit = (lex.lookup(f"{name} {dose}") if dose else None) or lex.lookup(name)
    if not hit:
        return {"name": name, "brand": False, "unsure": False, "incomplete": False, "ingredients": []}
    names = sorted({x.strip() for mix in hit["generics"] for x in mix.split(" + ")})
    with closing(sqlite3.connect(f"{path.as_uri()}?mode=ro", uri=True)) as db:
        found = {n: db.execute("SELECT us_name, route, date, url, sections FROM facts WHERE name = ?", [n]).fetchone() for n in names}
    return {
        "name": hit["name"], "brand": hit["kind"] == "brand", "unsure": len(hit["generics"]) > 1,
        "incomplete": len(hit["generics"]) >= MIXES_KEPT,
        "ingredients": [{"name": n, "facts": row and {
            "us_name": row[0], "route": row[1], "date": row[2], "url": row[3], "sections": json.loads(row[4])}}
            for n, row in found.items()],
    }


# Our name -> US name, where VARIANTS does not already say it
US_NAMES = {
    "levosalbutamol": "levalbuterol", "ursodeoxycholic acid": "ursodiol", "mesalazine": "mesalamine", "torasemide": "torsemide",
    "vitamin b6 pyridoxine": "pyridoxine", "progesterone natural micronized": "progesterone", "paracetamol acetaminophen": "acetaminophen",
}
# Salt names used on US labels that lexicon.py does not need
SALTS = SALT_SUFFIXES | {"anhydrous", "hemihydrate", "sesquihydrate", "trometamol", "tromethamine", "besilate", "bisulfate", "erbumine", "acid",
                         "arginine", "meglumine", "hemifumarate", "dihydrogen", "monosodium", "edisylate", "stearate", "form", "pentahydrate"}


def us_names(name: str) -> list[str]:
    other = [US_NAMES[name]] if name in US_NAMES else [v for v, main in VARIANTS.items() if main == name]
    return [*other, name]


def sections_of(label: dict) -> dict[str, str]:
    """A section that is only a heading ("WARNING .") is left out, so that it is reported as missing."""
    out = {}
    for title, keys in SECTIONS:
        texts = [" ".join(label.get(key, [])).strip() for key in keys]
        if text := next((t for t in texts if sum(c.isalpha() for c in t) > 12), None):
            out[title] = text
    return out


def choose(labels: list[dict], name: str) -> dict | None:
    """The newest label with only this ingredient that says what it is for and who must not take it."""
    for label in sorted(labels, key=lambda l: l["effective_time"], reverse=True):
        about = label.get("openfda", {})
        substance = [s.lower() for s in about.get("substance_name", [])]
        # approved, or made under an official US rule: this leaves out homeopathic products
        approved = about.get("application_number", [""])[0].upper().startswith(("NDA", "ANDA", "BLA", "M0", "PART"))
        words = len(name.split())
        if (len(substance) == 1 and substance[0].split()[:words] == name.split() and approved
                and all(w in SALTS for w in substance[0].split()[words:]) and NEEDED <= set(sections_of(label))):
            return label


def fetch(name: str, kind: str, mouth: bool, cache: Path) -> list[dict]:
    import ssl
    import urllib.error
    import urllib.parse
    import urllib.request

    import certifi
    file = cache / f"{name.replace('/', '_')}-{kind}-{mouth}.json"
    if not file.exists():
        query = (f'openfda.generic_name:"{name}" AND openfda.product_type:"{kind}" AND _exists_:indications_and_usage'
                 f' AND {"" if mouth else "NOT "}openfda.route:"ORAL"')
        url = "https://api.fda.gov/drug/label.json?limit=40&sort=effective_time:desc&search=" + urllib.parse.quote(query)
        try:
            text = urllib.request.urlopen(url, timeout=60, context=ssl.create_default_context(cafile=certifi.where())).read().decode()
        except urllib.error.HTTPError as err:
            if err.code != 404:
                raise
            text = '{"results": []}'
        file.write_text(text)
    return json.loads(file.read_text())["results"]


def find(name: str, cache: Path) -> tuple[str, dict] | None:
    for mouth in (True, False):
        for kind in ("HUMAN PRESCRIPTION DRUG", "HUMAN OTC DRUG"):
            for us_name in us_names(name):
                if label := choose(fetch(us_name, kind, mouth, cache), us_name):
                    return us_name, label


def build(out: Path = DATA, count: int = 200) -> None:
    from concurrent.futures import ThreadPoolExecutor

    sold = Counter()
    for brand in load().brands.values():
        for mix in brand["generics"]:
            sold.update({x.strip(): brand["products"] for x in mix.split(" + ")})
    names = [n for n, _ in sold.most_common(count)]
    cache = Path(__file__).resolve().parents[1] / "data" / "openfda"  # ignored by Git
    cache.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(4) as pool:
        found = dict(zip(names, pool.map(lambda n: find(n, cache), names)))
    out.unlink(missing_ok=True)
    with closing(sqlite3.connect(out)) as db, db:
        db.execute("CREATE TABLE facts (name TEXT PRIMARY KEY, us_name TEXT, route TEXT, date TEXT, url TEXT, sections TEXT)")
        for name, hit in found.items():
            if hit:
                us_name, label = hit
                day = label["effective_time"]
                db.execute("INSERT INTO facts VALUES (?, ?, ?, ?, ?, ?)", [
                    name, us_name, ", ".join(label["openfda"].get("route", [])).lower(), f"{day[:4]}-{day[4:6]}-{day[6:]}",
                    f"https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid={label['set_id']}", json.dumps(sections_of(label))])
    missing = [n for n in names if not found[n]]
    print(f"{count - len(missing)} of {count} ingredients have facts. None for: {', '.join(missing)}")


if __name__ == "__main__":
    build() if sys.argv[1:] == ["build"] else print(__doc__)
