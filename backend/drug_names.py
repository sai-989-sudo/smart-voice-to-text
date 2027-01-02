"""Catch medicine names that speech recognition misspelled.

Speech models write "azifromycin" for azithromycin. Words that sound very close to a
known medicine are replaced, and every replacement is returned so that the user
can check it. Nothing is changed silently.
"""
import re
from difflib import SequenceMatcher
from functools import lru_cache

from rapidfuzz import process
from rapidfuzz.distance import Indel
from wordfreq import zipf_frequency

from safety.lexicon import load
from vocabulary import MEDICINES

_KNOWN = set(MEDICINES)
_SOUNDS = [("ph", "f"), ("th", "t"), ("ce", "se"), ("ci", "si"), ("cy", "sy"),
           ("ck", "k"), ("c", "k"), ("y", "i"), ("z", "s"), ("x", "ks")]
_COMMON = set("the a an and is are was of to he she it in at for with or not then take takes".split())
_NOT_IN_NAMES = set("""mg mcg ml milligram milligrams microgram micrograms tablet tablets capsule capsules syrup injection
start started stop stopped hold continue restart prescribed prescribe takes taking take give daily once twice""".split())
ONE_WORD, TWO_WORDS = 0.85, 0.80  # chosen so ordinary English is left alone


def sound_key(word):
    word = word.lower()
    for spelling, sound in _SOUNDS:
        word = word.replace(spelling, sound)
    return re.sub(r"(.)\1", r"\1", word)


_KEYS = {name: sound_key(name) for name in MEDICINES}


def closest_medicine(word):
    key = sound_key(word)
    scores = ((SequenceMatcher(None, key, k, autojunk=False).ratio(), name) for name, k in _KEYS.items())
    return max(scores)


@lru_cache(maxsize=1)
def _sold():
    """Names to suggest: generics, and brands with at least three products. Rarer brands hide the likely ones."""
    lex = load()
    names = [n for n in lex.generics if n.isalpha() and len(n) > 3]
    usual = len(names)
    brands = sorted((n for n in lex.brands if n.isalpha() and len(n) > 3 and lex.brands[n]["products"] >= 3),
                    key=lambda n: -lex.brands[n]["products"])
    usual += sum(lex.brands[n]["products"] >= 10 for n in brands)
    names += brands
    return names, [sound_key(n) for n in names], usual


def listed_names():
    """The names the speech model is told to listen for."""
    return _sold()[0]


def close_medicines(heard, limit=3):
    """Medicines that sound like what was heard, closest first. Only suggestions: on real voices the closest one
    was often wrong, so the person chooses."""
    names, keys, usual = _sold()
    words = [w for w in re.findall(r"[a-z]+", heard.lower()) if w not in _NOT_IN_NAMES]
    found = {}
    for i in range(len(words)):
        for part in (words[i:i + n] for n in (1, 2, 3) if i + n <= len(words)):
            if len("".join(part)) < 5 or all(zipf_frequency(w, "en") >= 5 for w in part):
                continue
            for _, score, k in process.extract(sound_key("".join(part)), keys, scorer=Indel.normalized_similarity,
                                               limit=15, score_cutoff=0.7):
                score += 0.15 * (k < usual)  # a common medicine is more likely than a rare brand
                found[names[k]] = max(score, found.get(names[k], 0))
    return sorted(found, key=lambda n: -found[n])[:limit]


def _is_medicine(word):
    """A real medicine was heard correctly, even if it is close to another: prednisolone is not prednisone."""
    return word.lower() in _KNOWN or (load().lookup(word) or {"kind": None})["kind"] == "generic"


def correct_medicines(text):
    """Return (text, [{"heard": ..., "recorded_as": ...}])."""
    words = list(re.finditer(r"[A-Za-z]+", text))
    edits, i = [], 0
    while i < len(words):
        one = words[i].group()
        if _is_medicine(one):
            i += 1
            continue
        match = None
        if len(one) >= 7:
            score, name = closest_medicine(one)
            if score >= ONE_WORD:
                match = (words[i].end(), name, 1)
        if not match and i + 1 < len(words):
            two = words[i + 1].group()
            joined = text[words[i].end():words[i + 1].start()] == " "
            common = {one.lower(), two.lower()} & (_COMMON | _NOT_IN_NAMES)  # never swallow "Stop"
            if joined and not common and len(one + two) >= 9 and not _is_medicine(two):
                score, name = closest_medicine(one + two)
                if score >= TWO_WORDS and len(name) >= 8:
                    match = (words[i + 1].end(), name, 2)
        if match:
            edits.append((words[i].start(), match[0], match[1]))
        i += match[2] if match else 1
    corrections = [{"heard": text[s:e], "recorded_as": name} for s, e, name in edits]
    for s, e, name in reversed(edits):
        text = text[:s] + name + text[e:]
    return text, corrections
