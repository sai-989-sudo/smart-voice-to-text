"""Turn a transcript into a structured patient record.

safety/ decides everything about medicines. Symptoms come from two sources: the
custom spaCy NER model the team trained (ner/model) and the vocabulary in
vocabulary.py. Name, age, gender and negation are decided with pattern rules.
"""
import re
from functools import lru_cache
from pathlib import Path

import spacy

from drug_names import close_medicines
from safety.dictation import CUE, FAMILY
from safety.extract import CORRECTION_CUES, record_medicines
from safety.guard import SEVERITY, Issue, check_conversation
from safety.lexicon import load as load_lexicon
from symptom_status import relative_before, sentences, status_of
from vocabulary import BODY_COMPLAINT, EVERYDAY, ONLY_BODY, SYMPTOMS

ner_model = spacy.load(Path(__file__).parent / "ner" / "model")

_UNITS = {w: i for i, w in enumerate(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen "
    "fourteen fifteen sixteen seventeen eighteen nineteen".split())}
_TENS = {w: (i + 2) * 10 for i, w in enumerate(
    "twenty thirty forty fifty sixty seventy eighty ninety".split())}
_NUMBER = r"\d{1,3}|(?:%s)(?:[\s-](?:%s))?|(?:%s)" % (
    "|".join(_TENS), "|".join(list(_UNITS)[1:10]), "|".join(_UNITS))

_WORD = r"[A-Z][a-z]*[A-Z'’-]?[A-Za-z'’-]*[a-z]"  # Sharma, D'Souza, McDonald
_NAME = rf"((?:[A-Z]\.?\s+){{0,2}}{_WORD}(?:\s+(?:[A-Z]\.?\s+)?{_WORD}){{0,2}})"
_TITLE = r"(?i:mr\.?|mrs\.?|ms\.?|miss|master|madam|smt\.?|shri|kumari|baby)"
_NAME_PATTERNS = [
    rf"\b(?i:patient(?:'s)? name is|patient(?:'s)? name:?|name is|name:|patient is|patient named|patient called|child named|named)\s+(?:{_TITLE}\s+)?{_NAME}",
    rf"\b(?i:patient,?|{_TITLE})\s+{_NAME}",
    rf"\b(?i:my|our)\s+(?:\w+\s+)?(?:son|daughter|child|baby)\s+{_NAME}",
    rf"\b(?i:child|boy|girl|man|woman|lady|gentleman)\s+of\s+(?i:{_NUMBER}),\s+{_NAME}",
    rf"\b(?i:this is|i am|i'm|i have|we have|seeing|saw|seen|reviewed|reviewing|examined)\s+(?:{_TITLE}\s+)?{_NAME}",
    rf"\b(?i:by the name of|name of|name|follow[- ]up (?:for|of)|next is)\s+(?:{_TITLE}\s+)?{_NAME}",
    rf"(?:^|[.?!]\s+){_NAME}(?=\s+(?:is|has|came|comes|presents|presented|complains|reports)\b)",
    rf"(?:^|[.?!]\s+)({_WORD}\s+{_WORD}(?:\s+{_WORD})?)(?=,)",
]
_NOT_NAMES = set("""He She They The This That These There Patient Patients Doctor Dr Today It Is I We You My Our His Her Their Your A An And But Or No Not Any
Denies Denied Known Complains Complaining Presents Presenting Presented Came Comes Has Had Have Having On In At For From With Since Now Also Both All Some
Mother Father Brother Sister Wife Husband Son Daughter Uncle Aunt Grandmother Grandfather Family Mum Mom Dad Child Baby Male Female Man Woman Boy Girl Lady
Gentleman Madam Smt Shri Kumari Mr Mrs Ms Miss Master Age Aged Name Case Next Please Take Start Stop Continue Give Prescribed Advised Review Follow Yesterday Last Yes Okay Ok So
Presently Currently Recently Initially Occasionally Clinically Otherwise Generally Earlier Later Seeing Saw Seen Reviewing Reviewed Examined Then If When Who Haemoglobin Hemoglobin Creatinine Cholesterol Platelets Glucose Oxygen Saturation Pressure Urine Height Heart Blood Pulse Temperature Sugar Weight Examination Pain Chest Throat Skin Left Right Old New Patient's Good Morning Hello Hi Thank Thanks
Monday Tuesday Wednesday Thursday Friday Saturday Sunday January February March April May June July August September October November December
One Two Three Four Five Six Seven Eight Nine Ten Eleven Twelve Twenty Thirty Forty Fifty Sixty Seventy Eighty Ninety""".split())
_MONTH_NAMES = {"April", "May", "June", "August"}
def preprocess_text(text):
    text = re.sub(r"\b(start|stop|take|takes|give|continue|prescribe)-(?=[a-z])", r"\1 ", text, flags=re.I)  # "Start-naproxen"
    return re.sub(r"\s+", " ", text).strip()


def _to_number(words):
    words = words.lower().replace("-", " ")
    if words.isdigit():
        return int(words)
    return sum(_TENS.get(w, _UNITS.get(w, 0)) for w in words.split())


_OF_SOMEONE = r"\b(?!Patient)[A-Z]\w+['’]s\s+"  # "Mr. Rao's wife Padma": Padma is the patient


def _about_relative(text, position):
    begin = max(text.rfind(mark, 0, position) for mark in ";?!") + 1
    sentence = next((text[a:position] for a, b, _ in sentences(text) if a <= position < b), text[begin:position])
    return relative_before(sentence) is not None


def extract_name(text):
    """A name next to an age is the surest. Doctors and relatives are not the patient."""
    with_age = [
        rf"\b{_NAME},?\s+(?:is\s+)?(?:an?\s+)?(?:aged?\s+(?:about\s+)?\w|(?:{_NUMBER})\b(?=[\s-]*(?:years?|yrs?|male|female|man|woman|boy|girl|[,.]|$)))",
        rf"\b(?i:{_NUMBER})[\s-]*(?:years?|yrs?)[\s-]*(?:old\s+)?(?:[a-z]+,?\s+){{0,3}}(?:{_TITLE}\s+)?{_NAME}",
    ]
    for pattern in _NAME_PATTERNS[:1] + with_age + _NAME_PATTERNS[1:]:
        for match in re.finditer(pattern, text):
            words = match.group(1).split()
            months = _MONTH_NAMES if len(words) > 1 else set()  # "June Thomas", "Theresa May"
            while words and words[-1] in _NOT_NAMES - months:
                words.pop()
            while words and (words[0] in _NOT_NAMES - months or "'m" in words[0]):
                words.pop(0)
            before = text[:match.start(1)]
            if not words or words[-1].endswith(("'s", "’s")) or words[0].lower() in _conditions() or words[0].lower() in load_lexicon().generics:
                continue
            if re.search(r"\b(?:my|our)\s+(?:\w+\s+)?(?:son|daughter|child|baby)\s+$", before, re.I):
                return " ".join(words)
            if re.search(r"\b(?:dr\.?|doctor|prof\.?|sister|nurse)\s*$", before, re.I) or not re.search(rf"{_OF_SOMEONE}\w+\s+$", before) and re.search(
                    rf"{FAMILY.pattern}\s+(?:of\s+)?(?:{_TITLE}\s+)?$", before, re.I) or _about_relative(text, match.end(1)):
                continue
            return " ".join(words)
    return None


# "for 10 years", "since 5 years" and "5 years ago" are not ages
_DURATION = r"(?<!for )(?<!since )(?<!past )(?<!last )(?<!after )(?<!from )(?<!about )(?<!over )(?<!than )(?<!every )(?<!within )"


def extract_age(text, name=None):
    patterns = [
        rf"\b({_NUMBER})[\s-]*(?:years?|yrs?)[\s-]*old\b(?!\s+{FAMILY.pattern})",
        rf"\b({_NUMBER})\s*(?:yo|y/o)\b",
        rf"\b({_NUMBER})\s+years\s+of\s+age\b",
        rf"\b(?:child|boy|girl|baby|man|woman|lady|gentleman)\s+of\s+({_NUMBER})(?:\s+years?)?\b(?!\s+(?:months?|weeks?|days?))",
        rf"\b(?:aged?|age is|age:|age of)\s+(?:about\s+|around\s+)?({_NUMBER})\b",
        rf"{_DURATION}\b({_NUMBER})[\s-]*(?:years?|yrs?)[\s-]+(?:male|female|man|woman|boy|girl|lady|gentleman)\b",
        rf"{_DURATION}\b({_NUMBER})[\s-]*(?:male|female|man|woman|boy|girl|lady|gentleman)\b",
        rf"[A-Za-z],\s+({_NUMBER})\s*(?:years?|yrs?)?(?=\s*[,.]|\s+(?:with|has|came|is|from|presents?)\b|\s*$)",
        rf"\b(?:he|she|patient|{re.escape(name or "patient")})\s+is\s+({_NUMBER})(?:\s+years)?(?=\s*[,.]|\s+(?:and|with|now)\b|\s*$)",
    ]
    for pattern in patterns:
        for match in re.finditer(pattern, text, re.I):
            if 0 < _to_number(match.group(1)) <= 120 and not _about_relative(text, match.start(1)):
                return _to_number(match.group(1))
    return None


_SEX = {"female": "female", "woman": "female", "girl": "female", "lady": "female", "mrs": "female", "ms": "female", "miss": "female",
        "smt": "female", "madam": "female", "kumari": "female", "male": "male", "man": "male", "boy": "male", "gentleman": "male", "mr": "male",
        "master": "male", "shri": "male"}
_KIN = {"son": "male", "nephew": "male", "husband": "male", "father": "male", "brother": "male", "grandson": "male", "uncle": "male",
        "daughter": "female", "niece": "female", "wife": "female", "mother": "female", "sister": "female", "granddaughter": "female", "aunt": "female"}


def extract_gender(text):
    for word in re.finditer(r"\b(female|woman|girl|lady|male|man|boy|gentleman)\b", text, re.I):
        if not _about_relative(text, word.start()):
            return _SEX[word.group().lower()]
    # "Dr. Rao's nephew, Arjun", "my daughter", "wife of John" say who the patient is
    for word in re.finditer(rf"\b({'|'.join(_KIN)})\b", text, re.I):
        before, after = text[:word.start()], text[word.end():]
        if (re.search(rf"{_OF_SOMEONE}$", before) and re.match(r",?\s+[A-Z]", after) or not _about_relative(text, word.end())
                and (re.search(r"\bis\s+(?:\S+\s+){1,3}$|\b(?:my|our)\s+(?:\w+\s+)?$", before, re.I) or re.match(r"\s+of\b", after))):
            return _KIN[word.group().lower()]
    for title in re.finditer(r"\b(mrs|ms|miss|mr|master|madam|smt|shri|kumari)\b(?!\.?(?:\s+\w+){1,3}['’]s\b)", text, re.I):
        if not _about_relative(text, title.start()):
            return _SEX[title.group().lower()]
    she = len(re.findall(r"\b(?:she|her)\b", text, re.I))
    he = len(re.findall(r"\b(?:he|his|him)\b", text, re.I))
    return "female" if she > he else "male" if he > she else None


@lru_cache(maxsize=1)
def _conditions():
    return frozenset((Path(__file__).parent / "conditions.txt").read_text().splitlines()) | frozenset(EVERYDAY)


def _listed_conditions(text):
    """[(start, end, words as spoken)] for names in conditions.txt, with or without a plural s."""
    words = list(re.finditer(r"[A-Za-z0-9]+(?:['’-][A-Za-z0-9]+)*", text))
    for i, first in enumerate(words):
        for last in words[i:i + 5]:
            said = text[first.start():last.end()].lower()
            if {said, said.removesuffix("s"), said.removesuffix("es")} & _conditions():
                yield first.start(), last.end(), said


def find_symptoms(text, own_name=frozenset()):
    """Return [(start, end, name)] in reading order. Apart from the everyday list, the name is the words spoken.
    The trained model can take the patient's surname for a disease."""
    found = {}
    for name, phrases in SYMPTOMS.items():
        for phrase in phrases:
            for m in re.finditer(rf"\b{re.escape(phrase)}\b", text, re.I):
                found.setdefault((m.start(), m.end()), name)
    for start, end, words in _listed_conditions(text):
        if words not in own_name:
            found.setdefault((start, end), words)
    for m in re.finditer(BODY_COMPLAINT, text, re.I):
        # "weakness in the arms" is not tiredness
        if m.group().lower().startswith("weakness") or not any(m.start() < e and s < m.end() for s, e in found):
            found[m.span()] = m.group().lower()
    for start, end, words in _model_finds(text, "MEDICALCONDITION"):
        if words not in CORRECTION_CUES and not own_name & set(words.split()) and not any(start < e and s < end for s, e in found):
            found[(start, end)] = words
    # keep the longest of any overlapping spans ("dry cough" over "cough")
    kept = []
    for span in sorted(found, key=lambda s: s[0] - s[1]):
        if all(span[1] <= s or e <= span[0] for s, e in kept):
            kept.append(span)
    return [(*span, found[span]) for span in sorted(kept)]


def _model_finds(text, label):
    """What the trained model marks with this label: [(start, end, words)]."""
    finds = []
    for ent in ner_model(text).ents:
        # "no lump" and "ringing in the ears since Sunday": only the words in the middle name it
        said = re.match(r"(?i)((?:(?:no|any|some|a|an|the)\s+)*)(.*?)(?:\s+(?:since|for|from|today|yesterday|now)\b.*)?[\s.,]*$", ent.text, re.S)
        if ent.label_ == label and re.search(r"[a-z]{4}", said.group(2), re.I) and not ONLY_BODY.fullmatch(said.group(2)) \
                and not re.fullmatch(r"(?i)allerg(?:y|ies|ic)(?:\s+to)?", said.group(2).strip()):  # safety/ records allergies
            finds.append((ent.start_char + said.start(2), ent.start_char + said.end(2), said.group(2).strip(" .,").lower()))
    return finds


def analyse(transcript, corrections=()):
    """Return (record, checks). Checks are what the person must look at, the riskiest first."""
    text = preprocess_text(transcript)
    name = extract_name(text)
    said = {status: [] for status in ("present", "uncertain", "past", "denied", "family")}
    for start, end, symptom in find_symptoms(text, set((name or "").lower().split())):
        status, relative = status_of(text, start, end)
        item = f"{relative}: {symptom}" if relative else symptom
        if status and item not in said[status]:
            said[status].append(item)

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
        "age": extract_age(text, name),
        "gender": extract_gender(text),
        "symptoms": said["present"],
        "denied_symptoms": [s for s in said["denied"] if s not in said["present"] + said["uncertain"] + said["past"]],
        "past_symptoms": [s for s in said["past"] if s not in said["present"]],
        "uncertain_symptoms": [s for s in said["uncertain"] if s not in said["present"]],
        "family_history": said["family"],
        "medications": medications,
    }
    return record, [i.as_dict() for i in sorted(issues, key=lambda i: -SEVERITY[i.severity])]


def extract_insights(transcript):
    """The record, plus the medicine names as two short lists, which the evaluations score."""
    record = analyse(transcript)[0]
    names = {status: [m["name"] for m in record["medications"] if m["status"] in statuses]
             for status, statuses in (("plan", {"plan"}), ("other", {"current", "mentioned"}))}
    return {**record, "prescribed_medications": names["plan"], "other_medications": names["other"]}
