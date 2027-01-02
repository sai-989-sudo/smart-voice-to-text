"""Is a symptom present, denied, past, uncertain or a relative's? Decided by rules on the words around it.

Only a symptom with no sign of the other four is present. One that is only a possibility ("if the fever comes back")
gets no status and is not recorded.
"""
import re

from safety.dictation import FAMILY

_ABBREVIATION = re.compile(r"\b(?:dr|mrs?|ms|st|prof|smt|[A-Z])\.(?=\s)", re.I)
_RELATIVE = FAMILY.pattern
_SUBJECT = r"(?:he|she|i|we|they|it|there|patient|the\s+(?:patient|child|baby|boy|girl)|child|baby|this)"

# "If the fever comes back, ...": the possibility ends at a comma that starts the advice
_IF = re.compile(rf"\b(?:if|unless|in\s+case(?:\s+of)?|whenever|should)\b(?!\s+(?:needed|required|necessary)\b)"
                 rf"(?!.*,\s*(?:then|please|take|give|come|return|call|go|see|start|stop|use|{_SUBJECT})\b)", re.I)
_SHOULD_FIRST = re.compile(r"^\s*should\b", re.I)
_MAYBE_LATER = re.compile(
    r"\b(?:watch(?:ing)?(?:\s+out)?\s+for|look(?:ing)?\s+out\s+for|(?:can|may|might|could|will)\s+(?:cause|give|lead\s+to)|side\s+effects?"
    r"|to\s+(?:prevent|avoid)|prevention\s+of|risks?\s+of|warn\w*\s+(?:\w+\s+)?(?:about|of)|signs?\s+of|(?:come\s+back|return|report|call)\s+(?:\w+\s+)?(?:for|with)"
    r"|(?:screen\w*|test\w*|vaccin\w+|check\w*)\s+for|vaccine\s+against|(?:as|when|if)\s+(?:needed|required)\s+for)\b", re.I)
_UNCERTAIN = re.compile(
    r"\b(?:(?:not|un)\s*(?:sure|certain|clear)|doubt\w*|possibl[ey]|probabl[ey]|suspect\w*|suspicio\w+|query|rule\s+out|exclude|(?:may|might|could)\s+(?:be|have)"
    r"|maybe|perhaps|likely|think\w*|wonder\w*|looks?\s+like|seems?(?:\s+like)?|suggest\w*|concern\w*\s+(?:for|about)|worried(?!\s+about\s+(?:his|her|my|the)\b)|whether|provisional\w*)"
    rf"(?:\s+(?:that|if|whether))?(?:\s+{_SUBJECT})?(?:\s+(?:has|have|had|is|having|got|to\s+(?:have|be)))?", re.I)
_UNCERTAIN_AFTER = re.compile(
    r"^[^,.;]{0,30}?(?:\b(?:is|are|was)\s+(?:suspected|possible|an?\s+possibility|likely|probable|unlikely|not\s+(?:confirmed|certain|clear))"
    r"|\b(?:cannot|can't|not|to|yet\s+to)\s+be(?:en)?\s+(?:ruled\s+out|excluded|confirmed)|\bnot\s+(?:yet\s+)?confirmed|\bor\s+not\b)", re.I)
_NO_DOUBT = re.compile(r"\b(?:(?:no|without)\s+(?:\w+\s+)?(?:suspicion|doubt|signs?|evidence|features?)|nothing\s+to\s+suggest)\b", re.I)
# A word that starts something new, so an earlier "no" or "possible" no longer counts
_NEW_START = re.compile(
    rf"\b(?:but|however|although|though|except|apart\s+from|other\s+than|because|due\s+to|has|have|having|reports?|complain\w*|presents?|presented|came|comes"
    rf"|developed|started|gets?|feels?|only|just|still|there\s+(?:is|are)|with)\b|,\s*(?:and\s+)?(?:some|mild|severe|slight|occasional|known|{_SUBJECT})\b"
    r"|\band\s+(?:some|mild|severe|slight|occasional|now|is|was)\b", re.I)
_NO = re.compile(
    r"\b(?:no(?!,?\s+(?:sorry|wait|scratch|cancel)\b)|nil|nor|neither|never|without|absent|den(?:y|ies|ied|ying)|negative\s+for|free\s+(?:of|from)"
    r"|(?:not|n't)(?:\s+(?:been|really|currently|actually))?\s+(?:have|having|had|got|get|getting|any|an?|complain\w*|report\w*|experienc\w+|suffer\w*|feel\w*|notic\w+|show\w*|seen|known|in|diabetic|asthmatic|hypertensive|epileptic))"
    r"(?:\s+(?:have|had|having|has))?\b|\b(?:does|do|did|has|have|had|is|was)n't\s+(?:have|had|got|been|any|a)(?:\s+(?:having|any))?\b", re.I)
# "No improvement in his cough" says that the cough is there
_NOT_BETTER = re.compile(
    r"\b(?:no|not|never|without|n't|hasn't|isn't|nothing)\s+(?:\w+\s+){0,2}?(?:improve\w*|chang\w*|relief|reliev\w*|better|settl\w*|respon\w*|going(?:\s+away)?|gone(?:\s+away)?"
    r"|resolv\w*|control\w*|reduc\w*|subsid\w*|help\w*|stopp\w*|clear\w*|went\s+away|cured|recover\w*|difference|let\s*up)\b(?:\s+(?:in|of|from|for|with|to))?", re.I)
_NO_AFTER = re.compile(r"^\s*(?:,|:|-|is|are|was|were)?\s*(?:no\b(?!\s+\w)|nil\b|absent\b|negative\b|ruled\s+out|denied\b|free\b|not\s+(?:there|present|seen|reported|noted)\b"
                       r"|(?:has|have)\s+been\s+ruled\s+out)", re.I)
_YES_AFTER = re.compile(r"^\s*[,:-]?\s*(?:yes|present|positive)\b", re.I)

_TIME = r"(?:\w+\s+)?(?:few|couple\s+of|\w+)\s+{}s?\s+(?:ago|back|before|earlier)"
_MONTH = r"january|february|march|april|may|june|july|august|september|october|november|december"
_OVER = re.compile(
    r"^[^.;]{0,60}?\b(?:(?:is|are|was|were|has|have|had|all|now|it|that|this|which|they|since|completely|fully|'s)\s+)+(?:gone|resolved|settled|cleared|subsided|stopped|ended|over|cured"
    r"|disappeared|healed|recovered|went\s+away|(?:fully|completely|all)\s+(?:better|fine))\b"
    r"|^\s*(?:has|have)\s+not\s+(?:come|recurred|returned|occurred|happened)\b"
    r"|^[^.;,]{0,25}?\b(?:went\s+away|(?:now|already|since)\s+(?:gone|resolved|settled|cleared|subsided|stopped|cured)|resolved|subsided|disappeared|stopped)\b", re.I)
_OVER_BEFORE = re.compile(r"\b(?:no\s+(?:longer|more|further)(?:\s+(?:has|have|having|gets?|getting|any|episodes?\s+of))?|recover\w*\s+from|cured\s+of|got\s+over|used\s+to\s+(?:have|get|suffer\w*)"
                          r"|previous(?:ly)?|prior|past|childhood|earlier\s+had|(?<!year )(?<!year-)(?<!years )(?<!years-)(?<!yr )(?<!yrs )old)\b", re.I)
_LONG_AGO = re.compile(
    rf"\b(?:{_TIME.format('(?:year|month)')}|last\s+(?:year|month|winter|summer|monsoon)|in\s+(?:19|20)\d\d|in\s+(?:{_MONTH})|in\s+(?:the\s+past|(?:his|her|their)?\s*childhood)"
    r"|as\s+a\s+(?:child|kid|baby|boy|girl|teenager)|when\s+(?:he|she|i)\s+was|(?:before|during)\s+(?:her|the)\s+(?:last\s+)?pregnancy|years\s+ago)\b", re.I)
_RECENT = re.compile(rf"\b(?:{_TIME.format('(?:day|week)')}|last\s+(?:week|night|\w+day)|yesterday)\b", re.I)
_ONSET = re.compile(r"\b(?:start\w*|began|begun|diagnos\w*|develop\w*|detect\w*|since|from|onset|came\s+on|notic\w*|for\s+the\s+(?:last|past)|over\s+the\s+(?:last|past)|found\s+to\s+have|ongoing)\b", re.I)
_HAS_HAD = re.compile(r"\b(?:has|have|he's|she's|i've)\s+(?:been\s+)?(?:had|having)\b", re.I)
_HAD = re.compile(r"\b(?:had|was|were|suffered|got)\b", re.I)
_HISTORY = re.compile(r"\b(?:history|h/o)\b", re.I)
# Long-term illnesses: "history of diabetes" means that the patient has it
_LONG_TERM = re.compile(
    r"diabet|hypertens|blood pressure|asthma|epilep|thyroid|arthritis|copd|chronic|heart (?:disease|failure)|parkinson|alzheimer|dementia|hiv|psoriasis|cholesterol"
    r"|schizophren|bipolar|sickle|thalass|haemophil|hemophil|glaucoma|lupus|sclerosis|migraine", re.I)

_SPEAKS = (r"(?:\s+\w+){0,2}\s+(?:says?|said|reports?|reported|notic\w+|tells?|told|states?|stated|complains?|feels?|thinks?|thought|is\s+(?:worried|concerned)|worr\w+|gives?|brought|brings?|describes?"
           r"|mentions?|mentioned|denies|denied|confirms?|informs?|informed|observed|saw)\b")
_IN_FAMILY = re.compile(
    rf"^[^.;]{{0,60}}?\b(?:runs?\s+in\s+(?:\w+\s+)?family|(?:in|for|with)\s+(?:the|his|her|their|my|patient's)\s+(?:\w+\s+)?{_RELATIVE}|on\s+(?:the|his|her|my)\s+(?:{_RELATIVE}(?:['’]s)?|maternal|paternal)\s+side"
    rf"|family\s+history)", re.I)
_NO_ONE = re.compile(r"\b(?:no\s*one|nobody|none(?!\s+of\s+(?:the|his|her|these)\b))\b", re.I)
# "..., and he has": what was said before is about something else
_OTHER_STATEMENT = re.compile(rf"\b(?:but|and)\s+(?:now\s+)?(?:still\s+)?(?:{_SUBJECT}\s+)?(?:now\s+|still\s+)?(?:has|have|is\s+having|gets|complains|reports|feels)\b", re.I)


def sentences(text):
    """[(start, end, ends with a question mark)]"""
    plain = _ABBREVIATION.sub(lambda m: m.group()[:-1] + " ", text)
    return [(m.start(), m.end(), m.group().endswith("?")) for m in re.finditer(r"(?:[^.;?!]|\.(?=\d))+[.;?!]?", plain) if m.group().strip(" .;?!")]


def relative_before(words):
    """The relative these words are about, or None when they are about the patient."""
    found = None
    for found in FAMILY.finditer(words):
        pass
    if not found:
        return None
    lead, rest = words[:found.start()], words[found.end():]
    if re.match(r"\s+of\s+(?!the\s+patient|this\s+patient)", rest, re.I) and found.group().lower() != "family":
        return None  # "Mary, wife of John"
    rest = re.sub(r"^\s+of\s+(?:the|this)\s+patient", "", rest, flags=re.I)
    if re.search(rf"\b(?:{_SUBJECT}|[A-Z]\w+)\s+is\s+(?:\S+\s+){{0,3}}$", lead) and not re.search(r"\bsays?\b", lead):
        return None  # "The patient is Dr. Rao's nephew"
    if re.search(r"\b(?!Patient)[A-Z]\w+['’]s\s+$", lead) and re.match(r",?\s+[A-Z]\w+", rest):
        return None  # "Mr. Rao's wife Padma has ..."
    if re.search(rf"\b(?:{_SUBJECT}|himself|herself)\s+and\s+(?:his|her)\s+(?:\w+\s+)?$", lead, re.I):
        return None  # "he and his brother have ...": the patient has it too
    if re.search(r"\b(?:by|with|from)\s+(?:\w+\s+){0,2}$", lead, re.I) or re.match(_SPEAKS, rest, re.I):
        return None  # "brought by her mother with fever", "mother says he has a cough"
    if re.search(r"\b(?:my|our)\s+(?:\w+\s+)?$", lead, re.I) and re.match(r"son|daughter|child|baby", found.group(), re.I):
        return None  # a parent speaking for the child
    if re.search(rf"(?:^|[,;]|\band\b|\bbut\b|\bwhile\b|\bwhereas\b|\bthat\b)\s*(?:the\s+)?(?:{_SUBJECT}|himself|herself)\b|\b(?:he|she|patient|i|himself|herself)\b", rest, re.I):
        return None  # "her mother has diabetes and she has a cough"
    both = re.search(rf"({_RELATIVE})\s+and\s+(?:\w+\s+)?$", lead, re.I)
    return f"{both.group(1)} and {found.group()}".lower() if both else found.group().lower()


def _reach(cue, words):
    """The last place where `cue` is said, if nothing new starts between it and the symptom."""
    last = None
    for last in cue.finditer(words):
        pass
    return last if last and not _NEW_START.search(words[last.end():]) else None


def _is_past(symptom, before, after):
    if re.search(r"\b(?:not|never|n't)\b", after[:60], re.I) and _NOT_BETTER.search(after):
        return False
    if _OVER.search(after) or _reach(_OVER_BEFORE, before):
        return not (_reach(_OVER_BEFORE, before) and _LONG_TERM.search(symptom) and not re.search(r"no\s+longer|childhood|used\s+to|recover|cured", before, re.I))
    before = re.split(r"\b(?:since\s+then|now|today|currently|presently|at\s+present)\b", before, flags=re.I)[-1]
    before = _latest(before)
    around = re.sub(r"\bsince\s+then\b", "", before + " " + re.split(r",|\b(?:and|but)\b", after)[0], flags=re.I)
    started = _ONSET.search(around)
    if _LONG_AGO.search(around) and not started and not _LONG_TERM.search(symptom):
        return True
    if _LONG_AGO.search(around) and _HAD.search(before) and not started:
        return True
    if _RECENT.search(around) and _HAD.search(before) and not started and not _HAS_HAD.search(before):
        return True
    # "history of fever since Monday" is how a present illness is described in India
    return bool(_reach(_HISTORY, before)) and not _LONG_TERM.search(symptom) and not re.match(r"\s*(?:for|since|from)\b", after, re.I)


def _clause(text, sentence, start, end):
    """The words of this sentence before and after the symptom. "But" separates two statements."""
    before, after = text[sentence[0]:start], text[end:sentence[1]].rstrip(" .;?!")
    parts = re.split(r"\b(?:but|while|whereas|however|although|though)\b(?!\s+(?:it|this|that|they|now|is|has|have|resolved|gone|settled|stopped|subsided)\b)", after, maxsplit=1, flags=re.I)
    return before, parts[0]


def _latest(before):
    """Without an earlier statement: "he had surgery last year and has" leaves nothing about the surgery."""
    parts = list(_OTHER_STATEMENT.finditer(before))
    return before[parts[-1].start():] if parts else before


def status_of(text, start, end):
    """(status, relative) of the symptom at text[start:end]. Status None: a possibility only, not to be recorded."""
    spans = sentences(text)
    here = next(i for i, s in enumerate(spans) if s[0] <= start < s[1])
    before, after = _clause(text, spans[here], start, end)
    symptom = text[start:end]

    if spans[here][2]:  # a question is settled by its answer
        answer = text[spans[here + 1][0]:spans[here + 1][1]].strip() if here + 1 < len(spans) else ""
        about_family = FAMILY.search(before) or _IN_FAMILY.search(after) and FAMILY.search(after)
        if re.match(r"(?:no|nope|nah|never|not|none|nothing|nil)\b", answer, re.I):
            return (None if about_family else "denied"), None
        if re.match(r"(?:yes|yeah|yep|yup|ya|ha+n|sometimes|a\s+(?:little|bit)|often|only|mild|some|since|for)\b", answer, re.I):
            if about_family:
                said = [m.group().lower() for m in FAMILY.finditer(answer)] or [about_family.group().lower()]
                return "family", " and ".join(said)
            return ("past" if _is_past(symptom, "had " + answer, "") else "present"), None
        return (None, None) if about_family else ("uncertain", None)

    if _YES_AFTER.search(after):
        return "present", None
    maybe = _IF.search(_latest(before))
    hypothetical = maybe and (maybe.group().lower() != "should" or _SHOULD_FIRST.search(before))
    if hypothetical and not re.search(r"\b(?:sure|know|certain|clear|see|unsure|doubt\w*)\s+(?:if|whether)\b", before, re.I) or _reach(_MAYBE_LATER, before):
        return None, None

    relative = relative_before(before)
    # "No weight loss, cancer in her aunt": two statements. "No diabetes or cancer in the family": one
    two = re.search(r"\bno\s+[^.;]*,", before + symptom + after, re.I) and not re.search(r"\b(?:or|nor)\b", before + after, re.I)
    if not relative and (match := _IN_FAMILY.search(after)) and not (two and "," in match.group() and _reach(_NO, before)):
        relative = (FAMILY.search(match.group()) or re.search(r"(?:\w+\s+)side", match.group())).group().lower()
    if relative:
        # "No weight loss, an uncle had cancer": what was denied before the comma is not about the uncle
        own = re.search(rf"[,;]\s*(?:and\s+|but\s+)?(?:\w+\s+)?{_RELATIVE}\s+(?:has|have|had|is|was|got)\b[^,;]*$", before, re.I)
        return (None, None) if _reach(_NO, own.group() if own else before.rpartition(",")[2] if two else before) or _NO_ONE.search(_latest(before)) else ("family", relative)
    if _NO_ONE.search(_latest(before)):
        return None, None

    before_no = _NOT_BETTER.sub(lambda m: "_" * len(m.group()), before)  # not a denial
    if _reach(_NO_DOUBT, before) or _NO_AFTER.search(after) or re.search(r"(?:\bnot|n't)(?:\s+(?:an?|any|known))*\s*$", before_no, re.I):
        return "denied", None
    if _reach(_UNCERTAIN, before) or _UNCERTAIN_AFTER.search(after):
        return "uncertain", None
    over = _is_past(symptom, before_no, after)
    if (no := _reach(_NO, before_no)) and not re.match(r"no\s+(?:longer|more|further)\b", before_no[no.start():], re.I):
        # "No fever, cough since two days": the last item has its own duration, so it is there
        listed = before_no[no.end():].rfind(",")
        own = before_no[no.end():][listed + 1:] if listed >= 0 else None
        if own is not None and not re.search(r"\b(?:or|nor|and)\b", own, re.I) and re.match(r"\s*(?:for|since|from)\b", after, re.I):
            return "present", None
        return "denied", None
    if not over and here + 1 < len(spans):  # "He had a fever last week. It is gone now."
        following = text[spans[here + 1][0]:spans[here + 1][1]]
        if re.match(r"\s*(?:it|that|this|they|these|those|both)\b", following, re.I) and not _NOT_BETTER.search(following) and _OVER.search(following):
            over = True
    return ("past" if over else "present"), None
