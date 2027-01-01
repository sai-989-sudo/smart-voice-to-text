"""Turn a transcript into a structured patient record.

safety/ decides everything about medicines. Symptoms come from two sources: the
custom spaCy NER model the team trained (ner/model) and the vocabulary in
vocabulary.py. Name, age, gender and negation are decided with pattern rules.
"""
import re
from pathlib import Path

import spacy

from drug_names import close_medicines
from safety.dictation import CUE
from safety.extract import CORRECTION_CUES, record_medicines
from safety.guard import SEVERITY, Issue, check_conversation
from vocabulary import SYMPTOMS

ner_model = spacy.load(Path(__file__).parent / "ner" / "model")

_NAME = r"([A-Z][a-z'’-]+(?:\s+[A-Z][a-z'’-]+){0,2})"
_NAME_PATTERNS = [
    rf"\b(?i:patient(?:'s)? name is|name is|patient is|patient named|patient called)\s+{_NAME}",
    rf"\b(?i:patient|mr\.?|mrs\.?|ms\.?|miss)\s+{_NAME}",
    rf"\b(?i:this is|i am|i'm)\s+{_NAME}",
    rf"^\s*{_NAME}(?=\s+is\b|,)",
]
_NOT_NAMES = {"He", "She", "They", "The", "This", "Patient", "Doctor", "Dr", "Today", "It", "Is"}

_UNITS = {w: i for i, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen "
    "fourteen fifteen sixteen seventeen eighteen nineteen".split())}
_TENS = {w: (i + 2) * 10 for i, w in enumerate(
    "twenty thirty forty fifty sixty seventy eighty ninety".split())}
_NUMBER = r"\d{1,3}|(?:%s)(?:[\s-](?:%s))?|(?:%s)" % (
    "|".join(_TENS), "|".join(list(_UNITS)[1:10]), "|".join(_UNITS))

_NEGATION = re.compile(
    r"\b(?:no|not|denies|denied|without|never|negative for|does(?:n't| not) have|"
    r"do(?:n't| not) have|has no|had no|no history of)\b", re.I)
_CONTRAST = re.compile(r"\b(?:but|however|although|except|has|have|reports|complains)\b", re.I)

def preprocess_text(text):
    text = re.sub(r"\b(start|stop|take|takes|give|continue|prescribe)-(?=[a-z])", r"\1 ", text, flags=re.I)  # "Start-naproxen"
    return re.sub(r"\s+", " ", text).strip()


def _to_number(words):
    words = words.lower().replace("-", " ")
    if words.isdigit():
        return int(words)
    return sum(_TENS.get(w, _UNITS.get(w, 0)) for w in words.split())


def extract_name(text):
    for pattern in _NAME_PATTERNS:
        for match in re.finditer(pattern, text):
            if match.group(1).split()[0] not in _NOT_NAMES:
                return match.group(1)
    return None


def extract_age(text):
    patterns = [
        rf"\b({_NUMBER})[\s-]*(?:years?|yrs?)[\s-]*old\b",
        rf"\b({_NUMBER})\s*(?:yo|y/o)\b",
        rf"\b(?:aged?|age is|age of)\s+({_NUMBER})\b",
    ]
    for pattern in patterns:
        match = re.search(pattern, text, re.I)
        if match and 0 < _to_number(match.group(1)) <= 120:
            return _to_number(match.group(1))
    return None


def extract_gender(text):
    explicit = re.search(r"\b(female|woman|girl|lady|male|man|boy|gentleman)\b", text, re.I)
    if explicit:
        return "female" if explicit.group(1).lower() in {"female", "woman", "girl", "lady"} else "male"
    title = re.search(r"\b(mrs|ms|miss|mr)\b", text, re.I)
    if title:
        return "male" if title.group(1).lower() == "mr" else "female"
    she = len(re.findall(r"\b(?:she|her)\b", text, re.I))
    he = len(re.findall(r"\b(?:he|his|him)\b", text, re.I))
    return "female" if she > he else "male" if he > she else None


def _clause_before(text, start):
    """The words between the last full stop or semicolon and this position."""
    begin = max(text.rfind(mark, 0, start) for mark in ".;?!") + 1
    return text[begin:start]


def _is_negated(text, start):
    clause = _clause_before(text, start)
    negations = list(_NEGATION.finditer(clause))
    if not negations:
        return False
    # "no fever but has a cough": the cough is present
    return not _CONTRAST.search(clause[negations[-1].end():])


def find_symptoms(text, own_name=frozenset()):
    """Return [(start, standard name)] in reading order. The trained model can take the patient's surname for a disease."""
    found = {}
    for name, phrases in SYMPTOMS.items():
        for phrase in phrases:
            for m in re.finditer(rf"\b{re.escape(phrase)}\b", text, re.I):
                found.setdefault((m.start(), m.end()), name)
    for start, end, words in _model_finds(text, "MEDICALCONDITION"):
        if words not in CORRECTION_CUES and not own_name & set(words.split()) and not any(start < e and s < end for s, e in found):
            found[(start, end)] = words
    # keep the longest of any overlapping spans ("dry cough" over "cough")
    kept = []
    for span in sorted(found, key=lambda s: s[0] - s[1]):
        if all(span[1] <= s or e <= span[0] for s, e in kept):
            kept.append(span)
    return [(span[0], found[span]) for span in sorted(kept)]


def _model_finds(text, label):
    """What the trained model marks with this label: [(start, end, words)]."""
    return [(ent.start_char, ent.end_char, ent.text.strip(" .,").lower())
            for ent in ner_model(text).ents if ent.label_ == label and re.search(r"[a-z]{4}", ent.text, re.I)]


def analyse(transcript, corrections=()):
    """Return (record, checks). Checks are what the person must look at, the riskiest first."""
    text = preprocess_text(transcript)
    name = extract_name(text)
    symptoms, denied = [], []
    for start, symptom in find_symptoms(text, set((name or "").lower().split())):
        target = denied if _is_negated(text, start) else symptoms
        if symptom not in target:
            target.append(symptom)

    mentions, issues = check_conversation(text)
    medications = record_medicines(mentions)
    issues += [Issue("name_corrected", "high", f'Heard "{c["heard"]}" and wrote {c["recorded_as"]}.',
                     evidence=c["heard"], names=[c["recorded_as"]]) for c in corrections]
    # The trained model can still notice a misheard medicine that the rules did not
    for start, end, words in _model_finds(text, "MEDICINE"):
        known = words in CORRECTION_CUES or any(start < m.end and m.start < end for m in mentions) or words in (name or "").lower()
        # The model also marks everyday words, so its word counts only where a medicine is expected
        clause = re.split(r"[.;?!,]", text[:start])[-1].split()[-4:]
        if not known and CUE.search(" ".join(clause)) and not any(words in (i.evidence or "").lower() for i in issues):
            issues.append(Issue("possible_mishearing", "high", f'"{words}" may be a medicine, but it is not a known one.',
                                evidence=words))
    for issue in issues:
        if issue.code == "possible_mishearing":
            issue.close = close_medicines(issue.evidence) or None
    record = {
        "name": name,
        "age": extract_age(text),
        "gender": extract_gender(text),
        "symptoms": symptoms,
        "denied_symptoms": [d for d in denied if d not in symptoms],
        "medications": medications,
    }
    return record, [i.as_dict() for i in sorted(issues, key=lambda i: -SEVERITY[i.severity])]


def extract_insights(transcript):
    """The record, plus the medicine names as two short lists, which the evaluations score."""
    record = analyse(transcript)[0]
    names = {status: [m["name"] for m in record["medications"] if m["status"] in statuses]
             for status, statuses in (("plan", {"plan"}), ("other", {"current", "mentioned"}))}
    return {**record, "prescribed_medications": names["plan"], "other_medications": names["other"]}
