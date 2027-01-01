"""Drug lexicon: Indian brand names -> generic ingredients and marketed strengths.

Built from the Indian Medicine Dataset (github.com/junioralive/Indian-Medicine-Dataset,
MIT licence, ~250k products). Each product name such as "Dolo 650 Tablet" becomes a brand
key ("dolo"); its composition ("Paracetamol (650mg)") becomes generic ingredients with
strengths. Generic names are indexed too, with common international spelling variants
(paracetamol / acetaminophen, salbutamol / albuterol, ...), and a phonetic code for every
name so that sound-alike drugs can be found.

    python -m safety.lexicon build path/to/indian_medicine_data.csv   # writes data/lexicon.json.gz
"""
from __future__ import annotations

import gzip
import json
import re
import sys
from collections import defaultdict
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

import jellyfish

DATA = Path(__file__).resolve().parent / "data" / "lexicon.json.gz"

FORM_WORDS = {
    "tablet", "tablets", "capsule", "capsules", "syrup", "suspension", "injection", "infusion", "cream",
    "ointment", "gel", "drop", "drops", "solution", "lotion", "spray", "inhaler", "rotacap", "rotacaps",
    "respules", "powder", "sachet", "granules", "soap", "shampoo", "kit", "vial", "patch", "suppository",
    "lozenges", "dry", "oral", "nasal", "eye", "ear", "dt", "sr", "er", "xr", "cr", "mr", "od", "ds",
    "forte", "plus", "kid", "kids", "junior", "redimix", "liquid", "paediatric", "pediatric", "mouthwash",
    "dusting", "transcap", "transcaps", "softgel", "chewable", "effervescent", "expectorant", "linctus",
    "emulsion", "serum", "wash", "pessary", "enema", "pen", "prefilled", "syringe", "cartridge",
}
SALT_SUFFIXES = {
    "hydrochloride", "hcl", "sodium", "potassium", "sulphate", "sulfate", "maleate", "besylate", "besilate",
    "succinate", "tartrate", "citrate", "mesylate", "fumarate", "bromide", "acetate", "phosphate",
    "dihydrate", "monohydrate", "trihydrate", "oxalate", "calcium", "magnesium", "hyclate", "dipropionate",
    "propionate", "furoate", "valerate", "hydrobromide", "disodium", "palmitate", "lactate", "gluconate",
    "nitrate", "mononitrate", "dinitrate", "trihydrochloride", "dihydrochloride", "olamine", "embonate",
    "pamoate", "xinafoate", "na", "k", "bitartrate", "medoxomil", "axetil", "proxetil", "pivoxil", "monohydrochloride",
}
# International nonproprietary name <-> US adopted name, and frequent Indian spellings.
VARIANTS = {
    "amoxycillin": "amoxicillin", "acetaminophen": "paracetamol", "albuterol": "salbutamol",
    "frusemide": "furosemide", "adrenaline": "epinephrine", "noradrenaline": "norepinephrine",
    "glyburide": "glibenclamide", "lignocaine": "lidocaine", "cefalexin": "cephalexin",
    "cephalexine": "cephalexin", "levothyroxin": "levothyroxine", "thyroxine": "levothyroxine",
    "sulphamethoxazole": "sulfamethoxazole", "sulfasalazine": "sulphasalazine",
    "rifampin": "rifampicin", "torsemide": "torasemide", "sulfacetamide": "sulphacetamide", "isoproterenol": "isoprenaline", "meperidine": "pethidine",
    "hydroxychloroquin": "hydroxychloroquine", "aluminium": "aluminum", "oestradiol": "estradiol",
    "beclometasone": "beclomethasone", "dicycloverine": "dicyclomine", "chlorphenamine": "chlorpheniramine",
}
# Single-word brand keys at or above this English word frequency are dropped ("gastric",
# "reflux", "cardio" are Indian brand names but mostly mean something else in a consultation).
BRAND_MAX_ZIPF = 2.2
COMMON_ZIPF = 3.4
NOT_DRUGS = {
    "gfr", "egfr", "nsaid", "nsaids", "hba1c", "ekg", "ecg", "mri", "bmp", "cbc", "tsh", "ldl", "hdl", "copd",
    "uti", "gerd", "ibs", "adhd", "bpm", "inr", "psa", "cmp", "ana", "esr", "crp", "bun", "covid", "hiv",
    "gon", "wan", "gotta", "kinda", "yeah", "okay", "alright", "hmm", "uh", "um",
}
# Generics common in US/UK practice but rare in the Indian product list.
US_GENERICS = {"insulin", "prednisone", "hydrocodone", "oxycodone", "torsemide", "apixaban", "insulin glargine",
               "insulin lispro", "semaglutide", "empagliflozin", "dapagliflozin", "valacyclovir", "docusate",
               "polyethylene glycol", "lorazepam", "diazepam", "alprazolam", "zolpidem", "sumatriptan",
               "nitrofurantoin", "oseltamivir", "dulaglutide", "liraglutide", "tiotropium", "budesonide",
               "fluticasone", "mometasone", "triamcinolone", "betamethasone", "methotrexate", "hydroxychloroquine"}
# Well-known US brand names (ACI-Bench and PriMock57 consultations are US/UK).
US_BRANDS = {
    "tylenol": "paracetamol", "advil": "ibuprofen", "motrin": "ibuprofen", "aleve": "naproxen",
    "lasix": "furosemide", "norvasc": "amlodipine", "zestril": "lisinopril", "prinivil": "lisinopril",
    "lipitor": "atorvastatin", "crestor": "rosuvastatin", "zocor": "simvastatin", "synthroid": "levothyroxine",
    "levoxyl": "levothyroxine", "coumadin": "warfarin", "glucophage": "metformin", "xanax": "alprazolam",
    "zoloft": "sertraline", "prozac": "fluoxetine", "lexapro": "escitalopram", "celexa": "citalopram",
    "wellbutrin": "bupropion", "effexor": "venlafaxine", "cymbalta": "duloxetine", "flonase": "fluticasone",
    "claritin": "loratadine", "zyrtec": "cetirizine", "allegra": "fexofenadine", "benadryl": "diphenhydramine",
    "prilosec": "omeprazole", "nexium": "esomeprazole", "protonix": "pantoprazole", "pepcid": "famotidine",
    "zantac": "ranitidine", "plavix": "clopidogrel", "eliquis": "apixaban", "xarelto": "rivaroxaban",
    "lantus": "insulin glargine", "humalog": "insulin lispro", "ozempic": "semaglutide",
    "jardiance": "empagliflozin", "farxiga": "dapagliflozin", "januvia": "sitagliptin",
    "vicodin": "hydrocodone + paracetamol", "norco": "hydrocodone + paracetamol",
    "percocet": "oxycodone + paracetamol", "flexeril": "cyclobenzaprine", "mobic": "meloxicam",
    "celebrex": "celecoxib", "neurontin": "gabapentin", "lyrica": "pregabalin", "ambien": "zolpidem",
    "singulair": "montelukast", "ventolin": "salbutamol", "proair": "salbutamol", "toprol": "metoprolol",
    "lopressor": "metoprolol", "coreg": "carvedilol", "aldactone": "spironolactone", "imitrex": "sumatriptan",
    "keflex": "cephalexin", "bactrim": "sulfamethoxazole + trimethoprim", "cipro": "ciprofloxacin",
    "zithromax": "azithromycin", "valtrex": "valacyclovir", "adderall": "amphetamine",
    "ritalin": "methylphenidate", "lucentis": "ranibizumab", "humira": "adalimumab",
    "medrol": "methylprednisolone", "zofran": "ondansetron", "miralax": "polyethylene glycol",
    "colace": "docusate", "flomax": "tamsulosin", "proscar": "finasteride", "diovan": "valsartan",
    "cozaar": "losartan", "benicar": "olmesartan", "imdur": "isosorbide mononitrate", "klonopin": "clonazepam", "ultram": "tramadol",
    "ativan": "lorazepam", "valium": "diazepam", "seroquel": "quetiapine", "abilify": "aripiprazole",
    "topamax": "topiramate", "keppra": "levetiracetam", "lamictal": "lamotrigine", "depakote": "valproate",
    "dilantin": "phenytoin", "requip": "ropinirole", "aricept": "donepezil", "fosamax": "alendronate",
    "premarin": "conjugated estrogens", "diflucan": "fluconazole", "macrobid": "nitrofurantoin",
    "tamiflu": "oseltamivir", "trulicity": "dulaglutide", "victoza": "liraglutide", "entresto": "sacubitril + valsartan",
}


STOPWORDS = {"i", "in", "a", "an", "the", "to", "of", "and", "is", "it", "on", "for", "my", "me", "we", "you",
             "he", "she", "at", "by", "or", "no", "not", "so", "do", "be", "as", "up", "if", "us", "our"}


def canon(name: str) -> str:
    """Lowercase, strip punctuation, map spelling variants: 'Amoxycillin ' -> 'amoxicillin'."""
    name = re.sub(r"[^a-z0-9 +\-]", " ", name.lower())
    name = re.sub(r"\s+", " ", name).strip()
    return VARIANTS.get(name, name)


def generic_of(raw: str) -> str:
    """'Escitalopram Oxalate' -> 'escitalopram'; keeps 'sodium chloride' (nothing left otherwise)."""
    words = canon(raw).split()
    kept = words[:1] + [w for w in words[1:] if w not in SALT_SUFFIXES]  # "calcium carbonate" keeps calcium
    return VARIANTS.get(" ".join(kept), " ".join(kept)) if kept else " ".join(words)


def phonetic(name: str) -> str:
    return " ".join(jellyfish.metaphone(w) for w in name.split())


STRENGTH = re.compile(r"\(([\d.]+)\s*(mg|mcg|g|iu|ml|%)[^)]*\)", re.I)


def parse_composition(text: str) -> list[tuple[str, float | None, str | None]]:
    """'Amoxycillin  (500mg) ' -> [('amoxicillin', 500.0, 'mg')]."""
    if not isinstance(text, str) or not text.strip():
        return []
    m = STRENGTH.search(text)
    name = generic_of(text[: m.start()] if m else text)
    if not name:
        return []
    if m:
        return [(name, float(m.group(1)), m.group(2).lower())]
    return [(name, None, None)]


def brand_keys(product: str) -> list[str]:
    """'Dolo 650 Tablet' -> ['dolo']; 'Pan D Capsule' -> ['pan d']; 'Augmentin 625 Duo' -> ['augmentin']."""
    toks = canon(product).replace("-", " ").split()
    base = []
    for t in toks:
        if re.match(r"^\d", t) or t in FORM_WORDS:
            break
        base.append(t)
    keys = []
    if base:
        keys.append(" ".join(base[:3]))
        if len(base) > 1:
            keys.append(base[0])
        nxt = toks[len(base)] if len(toks) > len(base) else ""
        if len(base) == 1 and re.match(r"^\d+$", nxt):
            keys.append(f"{base[0]} {nxt}")  # "pan 40": a common word made specific by its strength
    return keys


def build(csv_path: str | Path, out: Path = DATA) -> dict:
    import pandas as pd
    from wordfreq import zipf_frequency

    df = pd.read_csv(csv_path)
    df = df[df["Is_discontinued"].astype(str).str.upper() != "TRUE"]
    brands: dict[str, dict] = defaultdict(lambda: {"generics": set(), "strengths": defaultdict(set), "products": 0})
    generics: dict[str, set] = defaultdict(set)
    for row in df.itertuples(index=False):
        comp = parse_composition(row.short_composition1) + parse_composition(row.short_composition2)
        if not comp:
            continue
        for g, s, u in comp:
            if s is not None:
                generics[g].add(f"{s:g} {u}")
            else:
                generics.setdefault(g, set())
        for key in brand_keys(row.name):
            if len(key) < 3 or key in generics:
                continue
            b = brands[key]
            b["products"] += 1
            b["generics"].add(" + ".join(sorted(g for g, _, _ in comp)))
            for g, s, u in comp:
                if s is not None:
                    b["strengths"][g].add(f"{s:g} {u}")
    lex = {"generics": {}, "brands": {}}
    for g, st in generics.items():
        if len(g) >= 3:
            lex["generics"][g] = {"strengths": sorted(st), "phon": phonetic(g)}
    generic_names = list(lex["generics"])
    for k, b in brands.items():
        single = " " not in k
        toks = k.split()
        if any(t in NOT_DRUGS for t in toks) or toks[0] in STOPWORDS or toks[-1] in STOPWORDS:
            continue
        if not single and len(toks[0]) == 1 and zipf_frequency(toks[1], "en") >= COMMON_ZIPF:
            continue  # "d fine"
        if single and (len(k) < 4 or zipf_frequency(k, "en") >= BRAND_MAX_ZIPF):
            continue  # "pan", "gastric", "cardio": mean something else in a consultation
        if single and any(g.startswith(k) and g != k for g in generic_names if g[:3] == k[:3]):
            continue  # "hydrocort" is a fragment of hydrocortisone, not a separate drug
        if not single and all(zipf_frequency(w, "en") >= COMMON_ZIPF and not w.isdigit() and len(w) > 1
                              for w in toks):
            continue  # "good night"; keeps "pan d", "pan 40"
        lex["brands"][k] = {"generics": sorted(b["generics"])[:5], "products": b["products"],
                            "strengths": {g: sorted(s) for g, s in b["strengths"].items()},
                            "phon": phonetic(k)}
    for g in US_GENERICS | {canon(x) for comp in US_BRANDS.values() for x in comp.split("+")}:
        if g not in lex["generics"]:
            lex["generics"][g] = {"strengths": [], "phon": phonetic(g)}
    for brand, comp in US_BRANDS.items():
        ings = [canon(x) for x in comp.split("+")]
        lex["brands"][brand] = {"generics": [" + ".join(sorted(ings))], "products": 999,
                                "strengths": {g: lex["generics"].get(g, {}).get("strengths", []) for g in ings},
                                "phon": phonetic(brand)}
    for alt, main in VARIANTS.items():
        if main in lex["generics"] and alt not in lex["generics"]:
            lex["generics"][alt] = {**lex["generics"][main], "same_as": main, "phon": phonetic(alt)}
    out.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(out, "wt", encoding="utf-8") as f:
        json.dump(lex, f, separators=(",", ":"))
    return lex


@dataclass
class Lexicon:
    generics: dict
    brands: dict
    by_phon: dict = field(default_factory=dict)
    names: list = field(default_factory=list)

    def __post_init__(self):
        idx = defaultdict(list)
        for kind, table in (("generic", self.generics), ("brand", self.brands)):
            for n, v in table.items():
                idx[v["phon"]].append((n, kind))
        self.by_phon = dict(idx)
        self.names = list(self.generics) + list(self.brands)
        self.max_words = max(len(n.split()) for n in self.names)

    def lookup(self, name: str) -> dict | None:
        """Exact lookup of a generic or brand (plural 'advils' -> 'advil')."""
        n = canon(name)
        if n not in self.generics and n not in self.brands and n.endswith("s") and len(n) > 5:
            n = n[:-1]
        if n in self.generics:
            g = self.generics[n].get("same_as", n)
            return {"name": g, "kind": "generic", "generics": [g], "strengths": {g: self.generics[n]["strengths"]}}
        if n in self.brands:
            b = self.brands[n]
            return {"name": n, "kind": "brand", "generics": b["generics"], "strengths": b["strengths"]}
        return None

    def ingredients(self, name: str) -> set[str]:
        hit = self.lookup(name)
        if not hit:
            return set()
        out = set()
        for combo in hit["generics"]:
            out.update(x.strip() for x in combo.split("+"))
        return out


@lru_cache(maxsize=1)
def load(path: str | None = None) -> Lexicon:
    with gzip.open(path or DATA, "rt", encoding="utf-8") as f:
        raw = json.load(f)
    return Lexicon(raw["generics"], raw["brands"])


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "build":
        lex = build(sys.argv[2])
        print(f"{len(lex['generics'])} generics, {len(lex['brands'])} brands -> {DATA}")
    else:
        print(__doc__)
