"""Questions about things the dictation never mentioned. Leaving something out is the most common mistake in notes
written by AI tools (docs/PRODUCT.md), and a person rarely notices what is not there."""
import re

NO_ALLERGY = re.compile(
    r"\b(?:no (?:known |drug |medicine |medication )*allerg(?:y|ies)|not allergic to (?:any\w*|medicines?)|denies (?:any )?allergies|nkda)\b", re.I)
SAID = {
    "since": r"\bsince\b|\b(?:for|past|last)\b.{0,20}\b(?:hours?|days?|weeks?|months?|years?)\b|\b(?:hours?|days?|weeks?|months?|years?) (?:ago|back|history)\b|\byesterday\b|\btoday\b|\bthis morning\b",
    "medicines": r"\b(?:takes|taking|medicines|medications?|tablets)\b",
    "past": r"\b(?:history of|known case|past|previous\w*|surgery|operation|diabetic|hypertensive)\b",
    "family": r"\bfamily\b|\b(?:mother|father|brother|sister|parents?|uncle|aunt|grand\w+)\b",
    "habits": r"\b(?:smok\w+|tobacco|alcohol|drinks|drinking|bidis?|gutkha|paan)\b",
    "pregnancy": r"\b(?:pregnan\w+|breast ?feeding|last period|lmp|menopaus\w+|hysterectomy)\b",
    "weight": r"\b(?:weigh\w*|kgs?|kilos?|kilograms?)\b",
}


def not_mentioned(text, record):
    """[{topic, question, field}] for what nobody said. `field` is the record's own list for the answer, if it has one.
    An unanswered question is saved as not asked, never as "none"."""
    def unsaid(key):
        return not re.search(SAID[key], text, re.I)

    statuses = {m["status"] for m in record["medications"]}
    age = record["age"]
    questions = []
    if record["symptoms"] and unsaid("since"):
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
    """The one missing fact that must be answered before saving, or None."""
    if any(m["status"] == "allergy" for m in record["medications"]) or NO_ALLERGY.search(text):
        return None
    return {"code": "allergy_check", "severity": "high", "message": "No allergy was recorded. Is the patient allergic to any medicine?"}


def background(text):
    said = NO_ALLERGY.search(text)
    return [{"topic": "Allergies", "answer": f'None known (said: "{said.group()}")'}] if said else []
