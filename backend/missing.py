"""Questions about things the dictation never mentioned. Leaving something out is the most common mistake in notes
written by AI tools (docs/PRODUCT.md), and a person rarely notices what is not there. When unsure, ask: only the
allergy question blocks saving."""
import re

from symptom_status import relative_before, sentences

_MEDICINES = r"(?:medicines?|medications?|drugs?)"
_NO_ALLERGY = re.compile(
    rf"\b(?:no (?:known |{_MEDICINES} )*allerg(?:y|ies)|not allergic to (?:anything|(?:any )?{_MEDICINES})|denies (?:any )?allergies|nkda)\b", re.I)
_ONLY_SOME = re.compile(r"^\s*(?:to|for)\b|\b(?:except|other than|apart from|but|only)\b", re.I)  # "no allergy to penicillin"
_HOW_LONG = re.compile(
    r"\bsince\b|\b(?:for|past|last)\b.{0,20}\b(?:hours?|days?|weeks?|months?|years?)\b|\b(?:hours?|days?|weeks?|months?|years?) (?:ago|back|history)\b"
    r"|\byesterday\b|\bthis morning\b", re.I)
SAID = {
    "medicines": rf"\b(?:no|any|other|regular) (?:other |regular )?{_MEDICINES}\b",
    "past": r"\b(?:(?:past|medical|no) history|known case|surgery|operation|operated|diabetic|hypertensive)\b",
    "family": r"\bfamily\b|\b(?:mother|father|brother|sister|parents?|uncle|aunt|grand\w+) (?:has|have|had|died)\b",
    "habits": r"\b(?:smok\w+|tobacco|alcohol\w*|bidis?|gutkha|paan)\b",
    "pregnancy": r"\b(?:pregnan\w+|breast ?feeding|last period|lmp|menopaus\w+|hysterectomy)\b",
    "weight": r"\b(?:weigh(?:s|ing)|weight (?:is |of )?\d+|kgs?|kilos?|kilograms?)\b",
}


def _says_how_long(text, record):
    """True when a sentence about a symptom has a time in it. "Paracetamol for five days" is not about the symptom."""
    planned = "|".join(re.escape(m["name"]) for m in record["medications"] if m["status"] == "plan")
    for start, end, _ in sentences(text):
        said = text[start:end]
        if planned:
            said = re.split(rf"\b(?:{planned})\b", said, flags=re.I)[0]
        if any(s.lower() in said.lower() for s in record["symptoms"]) and _HOW_LONG.search(said):
            return True
    return False


def not_mentioned(text, record):
    """[{topic, question, field}] for what nobody said. `field` is the record's own list for the answer, if it has one.
    An unanswered question is saved as not asked, never as "none"."""
    def unsaid(key):
        return not re.search(SAID[key], text, re.I)

    statuses = {m["status"] for m in record["medications"]}
    age = record["age"]
    questions = []
    if record["symptoms"] and not _says_how_long(text, record):
        questions.append(("Since when", "How long has this been going on?"))
    if not statuses & {"current", "stopped", "negated"} and unsaid("medicines"):
        questions.append(("Medicines now", "Any other medicines now, also without a prescription or herbal?"))
    if not record["past_symptoms"] and unsaid("past"):
        questions.append(("In the past", "Any earlier illness or operation?", "past_symptoms"))
    if not record["family_history"] and unsaid("family"):
        questions.append(("Family history", "Does any illness run in the family?", "family_history"))
    if "plan" in statuses and record["gender"] == "female" and (age is None or 12 <= age <= 55) and unsaid("pregnancy"):
        questions.append(("Pregnancy", "Could she be pregnant, or is she breastfeeding?"))
    if "plan" in statuses and age is not None and age < 12 and unsaid("weight"):
        questions.append(("Weight", "What does the child weigh? Doses for children depend on it."))
    if (age is None or age >= 15) and unsaid("habits"):
        questions.append(("Tobacco and alcohol", "Any tobacco or alcohol?"))
    return [dict(zip(("topic", "question", "field"), q)) for q in questions]


def allergy_check(text, record):
    """A question when no allergy was mentioned, a note when the patient has none, nothing when one is recorded."""
    if any(m["status"] == "allergy" for m in record["medications"]):
        return None
    for start, end, question in sentences(text):
        said = _NO_ALLERGY.search(text, start, end)
        if said and not question and not _ONLY_SOME.search(text[said.end():end]) and not relative_before(text[start:said.start()]):
            return {"code": "no_allergy", "severity": "low", "message": "Saved as: no known allergies.", "evidence": said.group()}
    return {"code": "allergy_check", "severity": "high", "message": "No allergy was recorded. Is the patient allergic to any medicine?"}
