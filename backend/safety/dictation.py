"""Status of each medicine in dictation: one speaker, no [doctor] or [patient] tags.

The cue nearest before a medicine decides: "takes A, started on B" makes A current and B
the plan. A few cues after it count too: "A was stopped". See extract.py for the statuses;
dictation adds `family`, for a relative's medicine.
"""
from __future__ import annotations

import re

CUE = re.compile(r"""\b(?:
 (?P<allergy>(?:allerg(?:ic|y|ies)|intoleran(?:t|ce)|reaction|hypersensitiv\w+)\s+(?:to|with|after)(?:\s+taking)?
   |allerg(?:y|ies)\s*(?::|include\w*|are|is)|react\w*\s+(?:\w+\s+)?to|(?:cannot|can't|could\s+not|not)\s+tolerate
   |(?:rash|hives|swelling|anaphylaxis)\s+(?:with|after|from|due\s+to)(?:\s+taking)?)
|(?P<negated>refus\w+(?!\s+to\b)|declin\w+|under\s+no\s+circumstances(?:\s+(?:give|use|take|start))?)
|(?P<stopped>(?:stop(?:ped|ping|s)?|discontinu\w+|quit)(?:\s+(?:taking|using))?|no\s+longer(?:\s+(?:takes|taking|on|using))?
   |(?:came|come|coming)\s+off|hold|withheld|withhold|avoid(?:ing)?)
|(?P<historical>used\s+to\s+(?:take|be\s+on|use)|was\s+(?:previously\s+)?(?:on|taking)|had\s+been\s+(?:on|taking)
   |previously(?:\s+(?:on|took|taking|used))?|took|tried|finished|completed)
|(?P<current>currently(?:\s+(?:on|taking|takes))?|(?:already|regularly|usually|still|now)\s+(?:on|taking|takes)|takes|taking
   |(?:is|are|been|he's|she's|remains|diabetic|hypertensive|asthmatic|epileptic|died|maintained|stable)\s+on|uses|using|(?:current|regular|home)\s+medic\w+)
|(?P<hypothetical>consider(?:ing)?|maybe|perhaps|possibly|thinking\s+(?:of|about)|discussed|offered)
|(?P<swap>switch\w*|chang\w+|replac\w+)
|(?P<plan>prescri\w+|rx|(?:re)?start\w*|resum\w+|i\s+meant?|make\s+(?:that|it)|give|gave|given|giving|add|added|adding|put|continu\w+|increas\w+|decreas\w+|reduc\w+
   |take|advis\w+|recommend\w*|use|try|apply|send\w*|order\w*|refill\w*|renew\w*|administer\w*)
)\b""", re.I | re.X)
AFTER = re.compile(r"^(?:(?!\band\b)[^,.;]){0,50}?\b(?:was|were|is|are|has|have|had|should|must|to)(?:\s+(?:now|also|been|be))*\s+"
                   r"(?:(?P<plan>prescribed|started|given|added|continued)|(?P<stopped>stopped|discontinued|withheld|avoided)"
                   r"|(?P<negated>refused|declined|contraindicated))\b", re.I)
_REACTION = r"(?:rash|hives|swell\w*|itching|anaphyla\w+|breathless\w*)"
CAUSED = re.compile(rf"^\s+(?:gives?|gave|causes?|caused|triggers?|triggered|brings?|brought|makes?|made)\b[^,.;]{{0,30}}\b{_REACTION}\b", re.I)
# Loose signs that a sentence is about an allergy, when the wording fits no rule above
ALLERGY_HINT = re.compile(
    rf"\banaphyla\w+|\bintoleran\w+|\b{_REACTION}\W+(?:\w+\W+){{0,2}}(?:when|after|with|from|last\s+time)\b"
    r"|(?<!for )(?<!seasonal )(?<!dust )(?<!pollen )(?<!food )(?<!skin )(?<!nasal )\ballerg(?:y|ies|ic|en)\b"
    r"(?!\s+to\s+(?!it\b|that\b|this\b|them\b))"  # "allergic to dust" already names what it is
    r"(?!\s+(?:rhinitis|conjunctivitis|cough|cold|bronchitis|dermatitis|sinusitis|asthma))", re.I)
NO_ALLERGY = re.compile(r"\b(?:no|not|denies|without)\b[^,.;]{0,30}\ballerg\w+(?![^.;]*\b(?:except|but|apart|other than)\b)", re.I)
NOT_BEFORE_CUE = re.compile(r"(?:\b(?:not|never|denies|denied|cannot|unable\s+to|refus\w+(?:\s+to)?|forgot\s+to)|n't)"
                            r"(?:\s+\w+){0,2}\s*$", re.I)
NO_BEFORE_ALLERGY = re.compile(r"(?:\b(?:no|not|never|denies|without)|n't)(?:\s+\w+){0,3}\s*$", re.I)
NO_BEFORE_DRUG = re.compile(r"\b(?:no|not|without|nor|never|denies)\b((?:\s+\w+){0,2})\s*$", re.I)
REFUSED = re.compile(r"\b(?:avoid(?:ing)?|against|declin\w+(?:\s+to)?|no\s+(?:need|reason)(?:\s+(?:to|for))?"
                     r"|instead\s+of|rather\s+than)\s*$", re.I)
TALKED = re.compile(r"\b(?:talk\w*|discuss\w*|consider\w*|think\w*|thought|ask\w*|spoke)(?:\s+(?:about|of))?\s*$", re.I)
EXCEPT = re.compile(r"\b(?:except(?:\s+for)?|apart\s+from|other\s+than)\b[^,.;]*$", re.I)
UNSURE = re.compile(r"\b(?:if|unless|could|might|may|would)\b", re.I)
MODAL = re.compile(r"\b(?:could|might|may|would)(?:\s+\w+)?\s*$", re.I)
FAMILY = re.compile(r"\b(?:mother|father|mum(?:my)?|mom(?:my)?|dad(?:dy)?|papa|nephew|niece|partner|brother|sister|son|daughter|wife|husband|uncle|aunt|grand\w+|parents?|cousin|family(?!\s+(?:doctor|physician|gp|practice)\b))\b", re.I)
PATIENT = re.compile(r"\b(?:he|she|patient|him|i|child|baby|infant|boy|girl|toddler)\b"
                     r"|^\s*(?:says|said|reports|reported|states|mentions|mentioned|tells|told|confirms)\b", re.I)
LONG_AGO = re.compile(r"^(?:\s*(?:[\d.]+|mg|mcg|milligrams?|tablets?))*\s*"
                      r"(?:last\s+(?:week|month|year)|\w+\s+(?:day|week|month|year)s?\s+ago|yesterday|in\s+the\s+past)\b", re.I)


def status_of(before: str, after: str) -> tuple[str, list[str]]:
    """Status and cue words, from the sentence before a medicine and the words up to the next one."""
    said_after = AFTER.search(after)
    if said_after:
        status, words = said_after.lastgroup, said_after.group().strip()
        rest = after[said_after.end():]
        if status == "plan" and re.search(r"\bto\b(?:\s+\w+)?\s+" + FAMILY.pattern, rest, re.I):
            return "family", [words]
        if status == "plan" and (UNSURE.search(before) or UNSURE.search(words)):
            return "hypothetical", [words]
        if status == "plan" and LONG_AGO.search(rest):
            return "mentioned", [words]
        if status == "plan" or not UNSURE.search(words):
            return status, [words]
    if m := CAUSED.match(after):
        relative = FAMILY.search(before) and not PATIENT.search(before)
        return "family" if relative else "allergy", [m.group().strip()]
    if m := re.match(r"\s+(?:allergy|allergies|allergic)\b", after, re.I):
        denied = NO_BEFORE_ALLERGY.search(before)
        family = FAMILY.search(before) and not PATIENT.search(before)
        return ("negated" if denied else "family" if family else "allergy"), [m.group().strip()]
    cue = None
    for cue in CUE.finditer(before):
        pass  # keep the nearest
    if cue is None:
        no = NO_BEFORE_DRUG.search(before)
        return ("negated", [no.group().strip()]) if no else ("mentioned", [])
    status, lead, between, words = cue.lastgroup, before[:cue.start()], before[cue.end():], cue.group()

    if no := NO_BEFORE_DRUG.search(between):  # "prescribed naproxen, not tramadol"
        return "negated", [no.group().strip()]
    if status == "swap":
        if re.search(r"\b(?:to|with|by)\s*$", between, re.I):
            status = "plan"
        elif (re.search(r"\bfrom\b", between, re.I) or words.lower().startswith("replac")
              or re.match(r"\s*(?:[\d.]+\s*\w+\s+)?(?:to|with)\s+\D", after, re.I) or re.match(r"\s*(?:[\d.]+\s*\w+\s+)?(?:to|with)\s*$", after, re.I)):
            status = "stopped"
        else:
            status = "plan"
    if EXCEPT.search(between):  # "continue everything except X"; "no allergies except X"
        if status == "allergy":
            return "allergy", [words]
        return "negated", [EXCEPT.search(between).group().strip(), words]
    if status in ("plan", "current") and (no := REFUSED.search(lead)):
        return "negated", [no.group().strip(), words]
    if status == "plan" and (talk := TALKED.search(lead)):
        return "hypothetical", [talk.group().strip(), words]
    if status == "allergy":
        if NO_BEFORE_ALLERGY.search(lead):
            return "negated", [words]
    elif NOT_BEFORE_CUE.search(lead):
        return ("current" if status == "stopped" else "negated"), [NOT_BEFORE_CUE.search(lead).group().strip(), words]
    if status == "plan":
        past = re.search(r"(?:ed|gave|given)$", words, re.I)
        if MODAL.search(lead) or (not past and re.search(r"\b(?:if|unless)\b", lead, re.I)):
            return "hypothetical", [words]
        # "start X if the sugar stays high"; "if needed" is only a way of taking it
        if not past and re.search(r"^[^,.;]*\bif\b(?!\s+(?:needed|required|necessary))", after, re.I):
            return "hypothetical", [words]
        if past and LONG_AGO.search(after):
            return "mentioned", [words]  # an old prescription: the person decides whether it still counts
    relative = None
    for relative in FAMILY.finditer(lead):
        pass
    if relative and not PATIENT.search(before[relative.end():]):
        # "Brought by her mother, prescribed X" is the patient's; "Her mother was prescribed X" is not
        if status != "plan" or re.fullmatch(r"\s*(?:\w+\s+){0,2}", before[relative.end():cue.start()]):
            return "family", [relative.group(), words]
    return status, [words]
