"""Find medications in a conversation and work out what is actually being said about each one.

For every drug mention it records the dose, frequency and duration, who said it, and its
status in context:

    plan        the clinician is starting, continuing or changing it
    current     the patient reports taking it
    negated     "no aspirin", "not on any blood thinners"
    allergy     "allergic to penicillin"
    historical  "used to take", "stopped", "came off"
    hypothetical"if the pain gets worse you could take ..."
    retracted   proposed, then taken back: "let's start X ... actually, let's hold off"
and any self-correction of the dose: "500 milligrams, sorry, 650" -> dose 650, corrected from 500.

Rule-based on purpose: every decision can be traced to a cue word, which is what a safety
reviewer needs. Works on ACI-Bench style transcripts ("[doctor] ... [patient] ...") and on
dictation without tags, whose statuses are decided in dictation.py.
"""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field

from wordfreq import zipf_frequency

from .dictation import AFTER, status_of
from .lexicon import Lexicon, canon, load

TOKEN = re.compile(r"\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+\.\d+|\d+(?=(?:mg|mcg|ml|g|iu)\b)|[a-z0-9]+(?:[\-'][a-z0-9]+)*|[.?!;]", re.I)
SPEAKER = re.compile(r"\[(doctor|patient|nurse|clinician|patient_guest|guest_family|guest_clinician)\]", re.I)

NUMBER_WORDS = {"zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
                "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "fifteen": 15,
                "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70,
                "eighty": 80, "ninety": 90, "hundred": 100, "thousand": 1000}
UNITS = {"mg": "mg", "milligram": "mg", "milligrams": "mg", "mcg": "mcg", "microgram": "mcg",
         "micrograms": "mcg", "g": "g", "gram": "g", "grams": "g", "ml": "ml", "milliliter": "ml",
         "milliliters": "ml", "millilitre": "ml", "millilitres": "ml", "unit": "units", "units": "units",
         "iu": "units", "puff": "puffs", "puffs": "puffs", "tablet": "tablets", "tablets": "tablets",
         "pill": "tablets", "pills": "tablets", "capsule": "capsules", "capsules": "capsules", "drops": "drops"}
FREQ = [  # the first match wins, so a bare "daily" comes last
    (r"\b(?:twice|two times|2 times)[ -](?:(?:a|per|every) day|daily)\b|\bbid\b|\bbd\b", "twice daily"),
    (r"\b(?:three times|3 times|thrice)[ -](?:(?:a|per|every) day|daily)\b|\btid\b|\btds\b", "three times daily"),
    (r"\b(?:four times|4 times)[ -](?:(?:a|per|every) day|daily)\b|\bqid\b", "four times daily"),
    (r"\b(?:twice|two times|2 times) (?:a|per|every) week\b|\btwice weekly\b", "twice weekly"),
    (r"\b(?:three times|3 times|thrice) (?:(?:a|per|every) week|weekly)\b", "three times weekly"),
    (r"\bevery other day\b|\balternate days?\b", "every other day"),
    (r"\b(?:once|one time) (?:a|per|every) day\b|\bonce daily\b", "once daily"),
    (r"\bevery (\w+) hours\b", "every {0} hours"),
    (r"\b(at night|at bedtime|before bed|nightly|hs)\b", "at night"),
    (r"\b(in the morning|every morning)\b", "in the morning"),
    (r"\b(once a week|weekly|every week)\b", "weekly"),
    (r"\b(as needed|when needed|if needed|prn|as required|sos)\b", "as needed"),
    (r"\bdaily\b|\bevery day\b|\bod\b|\bqd\b", "once daily"),
]
DURATION = re.compile(r"\bfor (?:the next |another )?(\w+(?:\s(?:and a half))?) (day|days|week|weeks|month|months)\b")

# Cues. Windows are counted in tokens within the same sentence, before the drug mention.
NEG_CUES = {"no", "not", "denies", "denied", "never", "without", "none", "nor", "neither", "negative"}
NEG_PHRASES = ["not taking", "not on", "isn't on", "aren't on", "never taken", "no longer"]
ALLERGY_PHRASES = ["allergic to", "allergy to", "allergies to", "reaction to", "intolerant to", "intolerance to"]
HIST_PHRASES = ["used to take", "used to be on", "was on", "were on", "previously", "stopped taking",
                "came off", "discontinued", "in the past"]
HYPO_PHRASES = ["if you", "if it", "if the", "if your", "you could", "you might", "we could", "we might",
                "consider", "maybe", "possibly", "thinking about", "option", "you can take", "can take",
                "feel free", "i can prescribe", "i could prescribe", "we can also", "we can add", "or i can",
                "can also add", "something stronger", "another option", "alternatively"]
QUESTION_PHRASES = ["do you take", "do you use", "are you taking", "are you on", "have you taken", "have you tried",
                    "did you take", "did you try", "ever taken", "ever tried", "any other", "do you have any"]
PLAN_PHRASES = ["start", "starting", "prescribe", "prescribing", "put you on", "give you", "giving you",
                "send in", "sending", "continue", "continuing", "increase", "increasing", "decrease",
                "decreasing", "refill", "switch you", "change you", "go ahead with", "take", "taking",
                "recommend", "use", "try", "add", "order", "ordering", "renew", "refill"]
CURRENT_PHRASES = ["i take", "i'm taking", "i am taking", "i'm on", "i am on", "i've been taking", "taking my",
                   "i use", "i have been taking"]
STOP_PHRASES = ["stop", "stopping", "discontinue", "hold the", "hold your", "come off", "get off", "avoid",
                "stay away from", "steer clear of", "no more", "cut out"]
STRONG_RETRACT = ["scratch that", "let's not", "let us not", "hold off", "call off", "never mind", "nevermind",
                  "forget the", "forget about the", "cancel the", "cancel that", "don't start", "do not start",
                  "let's hold", "rather not", "i take that back", "not going to start", "won't start",
                  "don't take", "do not take", "not that one", "strike that", "ignore that", "remove that"]
WEAK_RETRACT = ["actually", "on second thought", "no wait", "wait no", "instead"]
RETRACT_PHRASES = STRONG_RETRACT + WEAK_RETRACT
CORRECTION_CUES = {"sorry", "no", "actually", "rather", "correction", "mean", "make"}

COMMON_GENERIC_ZIPF = 4.2  # "water", "oxygen", "iron" (5.x) are not matched as medicines on their own
GENERIC_STOP = {"sodium", "potassium", "calcium", "magnesium", "iron", "zinc", "glucose", "dextrose", "protein",
                "caffeine", "alcohol", "oxygen", "water", "fiber", "fibre", "cholesterol", "salt", "sugar",
                "vitamin", "vitamins", "lactose", "gluten", "nicotine", "collagen", "saline", "electrolytes"}
SECTION = re.compile(r"(?m)^\s*([A-Z][A-Z &/()\-]{2,60}|[A-Za-z][A-Za-z &/()\-]{2,40}:)\s*$|^\s*([A-Za-z][A-Za-z &/()\-]{2,30}):")


@dataclass
class Mention:
    text: str
    drug: str
    kind: str
    ingredients: list[str]
    start: int
    end: int
    sentence: int
    speaker: str | None
    dose: float | None = None
    unit: str | None = None
    corrected_from: float | None = None
    frequency: str | None = None
    duration: str | None = None
    status: str = "mentioned"
    cues: list[str] = field(default_factory=list)

    def as_dict(self):
        return asdict(self)


ONES = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9}
TENS = {"twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90}


STRENGTHS = ("mg", "mcg", "g")


def _words_number(words, k):
    """Parse a spoken number starting at words[k]: 'three hundred twenty five' -> (325, next index);
    'eighty one' -> 81; 'zero point four' -> 0.4; '1,000' -> 1000."""
    w = words[k]
    if re.fullmatch(r"\d{1,3}(,\d{3})+(\.\d+)?|\d+(\.\d+)?", w):
        val, j = float(w.replace(",", "")), k + 1
        if j + 1 < len(words) and words[j] == "point" and re.fullmatch(r"\d+", words[j + 1]):
            return float(f"{int(val)}.{words[j + 1]}"), j + 2
        return val, j
    total, cur, j, seen = 0.0, 0.0, k, False
    if w == "a" and k + 1 < len(words) and words[k + 1] in ("hundred", "thousand"):
        cur, j, seen = 1.0, k + 1, True
    while j < len(words):
        x = words[j]
        if x in ONES or x in NUMBER_WORDS and NUMBER_WORDS[x] < 20 and x not in ("hundred", "thousand"):
            if cur % 100 and cur % 10 or (cur % 100 >= 10 and cur % 100 < 20):
                break  # "twenty five five" -> stop at 25
            if cur >= 100 and cur % 100 == 0 and j + 1 < len(words) and words[j + 1] == "hundred":
                break  # "six hundred six hundred"
            cur += NUMBER_WORDS[x]
        elif x in TENS:
            if 20 <= cur % 100:
                break
            cur = cur * 100 + TENS[x] if 0 < cur < 20 else cur + TENS[x]  # "eight fifty" is 850
        elif x == "hundred":
            if cur >= 100:
                break  # "six hundred six hundred": a repeat, not 60,600
            cur = (cur or 1) * 100
        elif x == "thousand" and seen:
            total += (cur or 1) * 1000
            cur = 0
        elif x == "point" and seen and j + 1 < len(words) and (words[j + 1] in ONES or words[j + 1] == "zero"
                                                              or words[j + 1].isdigit()):
            frac = words[j + 1]
            digit = int(frac) if frac.isdigit() else NUMBER_WORDS.get(frac, 0)
            return total + cur + float(f"0.{digit}"), j + 2
        elif x == "and" and seen and j + 1 < len(words) and (words[j + 1] in ONES or words[j + 1] in TENS):
            pass
        else:
            break
        seen = True
        j += 1
    return (total + cur, j) if seen else (None, k)


def _num(tok: str) -> float | None:
    if re.fullmatch(r"\d{1,3}(,\d{3})+(\.\d+)?|\d+(\.\d+)?", tok):
        return float(tok.replace(",", ""))
    return NUMBER_WORDS.get(tok)


def _tokens(text: str):
    """Tokens with char offsets, speaker and sentence index."""
    out, speaker, segments, last = [], None, [], 0
    for m in SPEAKER.finditer(text):
        segments.append((text[last:m.start()], last, speaker))
        speaker = m.group(1).lower()
        last = m.end()
    segments.append((text[last:], last, speaker))
    sent = 0
    for seg, off, spk in segments:
        if not seg.strip():
            continue
        sent += 1  # a new speaker turn always starts a new sentence
        for m in TOKEN.finditer(seg):
            t = m.group(0).lower()
            if t in ".?!;":
                if t == "?":
                    for prev in reversed(out):
                        if prev["sent"] != sent:
                            break
                        prev["q"] = True
                sent += 1
                continue
            out.append({"t": t, "s": off + m.start(), "e": off + m.end(), "sent": sent, "spk": spk})
    return out


DRUG_CONTEXT_BEFORE = {"take", "taking", "takes", "took", "start", "started", "prescribe", "prescribed", "give",
                       "given", "on", "continue", "tablet", "tablets", "syrup", "capsule", "dose", "use", "using",
                       "tab", "cap", "inj", "injection", "apply", "rx", "medication", "medicine", "drug"}


def _drug_context(toks, i, n):
    after = [t["t"] for t in toks[i + n:i + n + 3] if t["sent"] == toks[i]["sent"]]
    before = [t["t"] for t in toks[max(0, i - 3):i] if t["sent"] == toks[i]["sent"]]
    forms = ("tablet", "tablets", "syrup", "capsule", "capsules", "cream", "drops", "inhaler", "injection", "gel",
             "ointment", "tab", "cap", "bd", "od", "tds", "prn")
    if after and (after[0] in forms or (_num(after[0]) is not None and (len(after) == 1 or after[1] in UNITS
                                                                         or after[1] in forms))):
        return True
    return bool(set(before) & DRUG_CONTEXT_BEFORE)


def _window_text(toks, i, before=8):
    lo = i
    while lo > 0 and toks[lo - 1]["sent"] == toks[i]["sent"] and i - lo < before:
        lo -= 1
    return " ".join(t["t"] for t in toks[lo:i])


def _after(toks, j, n=12, stop=None):
    k = j
    while k < len(toks) and toks[k]["sent"] == toks[j - 1]["sent"] and k - j < n and (stop is None or k < stop):
        k += 1
    return toks[j:k]


def _has(phrases, text):
    return [p for p in phrases if re.search(rf"(^|\s){re.escape(p)}($|\s)", text)]


def _parse_dose(after):
    """First dose in the window, honouring a self-correction: '500 mg sorry 650' -> (650, mg, 500)."""
    words = [t["t"] for t in after]
    doses, k = [], 0
    while k < len(words):
        w = words[k]
        if w in ("and", "or") and doses:
            break
        n, nxt = _words_number(words, k)
        if n is None:
            k += 1
            continue
        again, nxt2 = _words_number(words, nxt) if nxt < len(words) else (None, nxt)
        if again == n:
            nxt = nxt2  # "six hundred six hundred milligrams" is one dose said twice
        elif again is not None and n < 10 and UNITS.get(words[nxt2] if nxt2 < len(words) else "") in STRENGTHS:
            k = nxt  # "two 50 mg tablets": the strength is 50 mg
            continue
        unit = None
        for look in words[nxt:nxt + 2]:
            if look in UNITS:
                unit = UNITS[look]
                break
        if unit or doses:
            doses.append((n, unit, k))
        else:
            doses_bare = (n, k)
        k = nxt
    if not doses:
        return None, None, None
    first = doses[0]
    # "10, no, 20 milligrams": a bare number just before the first dose, with a correction cue between
    for j in range(first[2] - 1, max(-1, first[2] - 5), -1):
        n, _ = _words_number(words, j)
        if n is not None and set(words[j + 1:first[2]]) & CORRECTION_CUES:
            return first[0], first[1], n
    for later in doses[1:]:
        if "to" in words[first[2] + 1:later[2]] and "from" in words[max(0, first[2] - 1):first[2]]:
            return later[0], later[1] or first[1], None  # "increase from 100 mg to 300 mg"
        between = set(words[first[2] + 1:later[2]])
        if between & CORRECTION_CUES:
            return later[0], later[1] or first[1], first[0]
    return first[0], first[1], None


def _dose_before(toks, i):
    """'five hundred milligrams of metformin' -> (500, 'mg')."""
    lo = i
    while lo > 0 and toks[lo - 1]["sent"] == toks[i]["sent"] and i - lo < 7:
        lo -= 1
    words = [t["t"] for t in toks[lo:i]]
    if len(words) < 2 or words[-1] != "of" or words[-2] not in UNITS:
        return None, None
    if len(words) > 2 and UNITS.get(words[-3]) in STRENGTHS:
        words.pop(-2)  # "250 mg tablets of": the unit is mg
    k = len(words) - 3
    while k > 0 and (words[k - 1] in ONES or words[k - 1] in TENS or words[k - 1] in ("hundred", "thousand", "point")
                     or re.fullmatch(r"[\d,.]+", words[k - 1])):
        k -= 1
    n, used = _words_number(words, k) if k >= 0 else (None, 0)
    if n is not None and used < len(words) - 2:  # "two 50 mg"
        n = _words_number(words, used)[0] or n
    return (n, UNITS[words[-2]]) if n is not None else (None, None)


def _parse_freq(text):
    for pat, label in FREQ:
        m = re.search(pat, text)
        if m:
            return label.format(*(g for g in m.groups() if g)) if "{0}" in label else label
    return None


def _sections(text: str):
    """Positions of note headers: 'ALLERGIES', 'Medications:', 'Plan:'. Returns [(pos, header_lower)]."""
    out = []
    for m in SECTION.finditer(text):
        h = (m.group(1) or m.group(2) or "").strip().rstrip(":").lower()
        if h:
            out.append((m.start(), h))
    return out


SECTION_STATUS = [("allerg", "allergy"), ("plan", "plan"), ("medication", "current"), ("current med", "current"),
                  ("dh", "current"), ("drug history", "current"), ("past medical", "historical"),
                  ("pmh", "historical"), ("family", "historical"), ("social", "historical"),
                  ("history of present", None), ("assessment", None)]


def _section_status(sections, pos):
    head = None
    for p, h in sections:
        if p <= pos:
            head = h
        else:
            break
    if head is None:
        return None
    for key, status in SECTION_STATUS:
        if head.startswith(key) or f" {key}" in f" {head}":
            return status
    return None


def find_mentions(text: str, lex: Lexicon | None = None, note: bool = False,
                  dictated: bool = False) -> list[Mention]:
    """note=True: also use section headers ("ALLERGIES", "Plan:") to decide status.
    dictated=True: one speaker and no tags, so dictation.py decides status."""
    lex = lex or load()
    toks = _tokens(text)
    sections = _sections(text) if note else []
    spans, i = [], 0
    while i < len(toks):
        hit = None
        for n in range(min(lex.max_words, 3), 0, -1):
            if i + n > len(toks) or toks[i + n - 1]["sent"] != toks[i]["sent"]:
                continue
            cand = " ".join(t["t"] for t in toks[i:i + n])
            info = lex.lookup(cand)
            if not info:
                continue
            if n == 1 and info["kind"] == "generic" and (zipf_frequency(cand, "en") >= COMMON_GENERIC_ZIPF
                                                         or cand in GENERIC_STOP):
                continue
            if (info["kind"] == "brand" and lex.brands[info["name"]]["products"] < 5 and not re.search(r"\d", cand)
                    and not _drug_context(toks, i, n)):
                continue  # rare brand names ("abdo", "urti") need a dose, a form or a prescribing verb nearby
            hit = (i, n, info)
            break
        if hit:
            spans.append(hit)
            i += hit[1]
        else:
            i += 1
    mentions = []
    for idx, (i, n, info) in enumerate(spans):
        a, b = toks[i], toks[i + n - 1]
        ingredients = sorted({x.strip() for combo in info["generics"] for x in combo.split("+")})
        m = Mention(text=text[a["s"]:b["e"]], drug=info["name"], kind=info["kind"], ingredients=ingredients,
                    start=a["s"], end=b["e"], sentence=a["sent"], speaker=a["spk"])
        nxt = spans[idx + 1][0] if idx + 1 < len(spans) else None
        after = _after(toks, i + n, stop=nxt)
        if dictated:  # "... Ecosprin 75 and two tablets of ...": that count belongs to the next medicine
            words = [t["t"] for t in after]
            cut = next((k for k in range(len(words) - 2) if words[k] == "and" and words[k + 2] in UNITS
                        and (words[k + 3:k + 4] or ["of"]) == ["of"]), None)
            after = after[:cut] if cut is not None else after
        m.dose, m.unit, m.corrected_from = _parse_dose(after)
        if m.dose is None:
            m.dose, m.unit = _dose_before(toks, i)
        name_num = re.search(r"(\d+(?:\.\d+)?)$", info["name"])
        if name_num and m.dose is not None and m.corrected_from is None:
            head = [t["t"] for t in after[:3]]
            if set(head) & CORRECTION_CUES and float(name_num.group(1)) != m.dose:
                m.corrected_from = float(name_num.group(1))  # "dolo 650, sorry, 500 mg"
        if name_num and (m.dose is None or dictated and m.unit in ("tablets", "capsules")):
            m.dose, m.unit = float(name_num.group(1)), "mg"
        after_text = " ".join(t["t"] for t in after)
        m.frequency = _parse_freq(after_text)
        d = DURATION.search(after_text)
        m.duration = f"{d.group(1)} {d.group(2)}" if d else None
        if dictated:
            first = next(t for t in toks if t["sent"] == a["sent"])["s"]
            last = after[-1]["e"] if after else b["e"]
            m.status, m.cues = status_of(text[first:m.start], text[m.end:last])
            if a.get("q"):
                m.status, m.cues = "mentioned", ["question"]
        else:
            _classify(m, toks, i, after_text)
        # a dictated plan is left alone here: guard.py asks about "stop it", which may only be advice
        if m.status in ("mentioned", "current") + (() if dictated else ("plan",)) and re.search(
                r"\b(don't|do n't|do not) (take|use) (it|them|that|those)\b|\bstop (it|them|that|taking)\b", after_text):
            m.status, m.cues = "stopped", ["don't take it (after mention)"]
        if note and m.status in ("mentioned", "plan", "current"):
            sec = _section_status(sections, m.start)
            if sec == "allergy":
                m.status, m.cues = "allergy", ["allergies section"]
            elif sec in ("plan", "current") and m.status == "mentioned":
                m.status, m.cues = sec, [f"{sec} section"]
        mentions.append(m)
    for k, m in enumerate([] if dictated else mentions):  # "take A 500 mg ... and B": B shares A's status
        weak_plan = m.status == "plan" and m.cues and m.cues[0] in ("take", "taking", "use", "try", "add", "recommend")
        if m.status == "mentioned" or weak_plan:
            prev = [p for p in mentions[:k] if p.sentence == m.sentence and p.end >= m.start - 60
                    and p.status in ("plan", "current", "hypothetical") and p.cues != ["question"]]
            if m.status == "plan":
                prev = [p for p in prev if p.status == "hypothetical"]
            if prev:
                m.status, m.cues = prev[-1].status, ["listed with " + prev[-1].drug]
    if dictated:  # "A and B were stopped"
        for m, nxt in reversed(list(zip(mentions, mentions[1:]))):
            if m.status == "mentioned" and re.fullmatch(r"\s*(?:,|,?\s*and|or)\s*", text[m.end:nxt.start]) and any(
                    AFTER.search(" " + cue) for cue in nxt.cues):
                m.status, m.cues = nxt.status, nxt.cues
    _apply_retractions(mentions, toks, text)
    return mentions


def _classify(m: Mention, toks, i, after_text):
    before = _window_text(toks, i)
    if (c := _has(ALLERGY_PHRASES, before)) or re.match(r"^(allergy|allergies)\b", after_text):
        m.status, m.cues = "allergy", c or ["allergy"]
        return
    if c := _has(STOP_PHRASES, before):
        m.status, m.cues = "stopped", c
        return
    if c := _has(NEG_PHRASES, before):
        m.status, m.cues = "negated", c
        return
    near = before.split()[-4:]
    if c := [w for w in near if w in NEG_CUES]:
        m.status, m.cues = "negated", c
        return
    if c := _has(HIST_PHRASES, before):
        m.status, m.cues = "historical", c
        return
    if c := _has(HYPO_PHRASES, before):
        m.status, m.cues = "hypothetical", c
        return
    if m.speaker == "patient" and (c := _has(CURRENT_PHRASES, before)):
        m.status, m.cues = "current", c
        return
    if c := _has(CURRENT_PHRASES, before):
        m.status, m.cues = "current", c
        return
    if toks[i].get("q") or _has(QUESTION_PHRASES, _window_text(toks, i, before=14)):
        m.cues = ["question"]
        return  # "what happens when you take ibuprofen?" is not a prescription
    if m.speaker in (None, "doctor", "clinician") and (c := _has(PLAN_PHRASES, before)):
        m.status, m.cues = "plan", c
        return


WEAK_RETRACT_RE = re.compile(
    r"\b(actually|on second thought|no wait|wait no)\b(?: \w+){0,2}? (let's|let us|lets|we'll|we will|i'll|i will|we're going to|i'm going to) "
    r"(do|use|go with|try|start|give|switch to|prescribe|put you on|change to)\b")
INSTEAD_RE = re.compile(r"\b(let's|lets|we'll|i'll|we will|i will|i'm going to|we're going to) (do|use|go with|try|give|start|prescribe)\b.{0,60}\binstead\b(?! of)")
PRONOUN_OR_TIME = re.compile(r"^(on (that|it|this|those|starting)|for now|for right now|for the moment|for a bit|until|till|"
                             r"(start|do|use|give|try|go with|prescribe) (that|it|this|those|them)\b|$)")


POINTS_BACK = ("scratch that", "never mind", "nevermind", "strike that", "i take that back", "cancel that", "ignore that",
               "remove that")
NEW_ORDER = re.compile(r"\b(start|started|prescribed?|prescribing|give|given|gave|use|try|put|take|switch|change|continue|go with|let's|we'll|i'll)\b")


def _apply_retractions(mentions: list[Mention], toks, said: str):
    """A clinician proposes a drug, then takes it back.

    'let's start you on metformin. actually, let's hold off on that.'  -> metformin retracted
    'we'll give amoxicillin. actually, let's do azithromycin instead.' -> amoxicillin retracted
    'instead of ibuprofen, take paracetamol'                          -> ibuprofen retracted
    'hold off on the norvasc for now'                                  -> norvasc retracted
    Not: 'hold off on pottery for two weeks', 'your pressures actually look fine'.
    """
    sent_toks = {}
    for k, t in enumerate(toks):
        sent_toks.setdefault(t["sent"], []).append(k)
    pos_of = {t["s"]: k for k, t in enumerate(toks)}
    by_sent = {}
    for m in mentions:
        by_sent.setdefault(m.sentence, []).append(m)
    start_tok = {id(m): pos_of[m.start] for m in mentions}

    for m in mentions:  # "instead of X" / "rather than X"
        before = _window_text(toks, start_tok[id(m)], before=4)
        hit = re.search(r"(instead of|rather than)( the| your| that)?$|(not the)$", before)
        if hit:
            m.status, m.cues = "retracted", [hit.group(1) or hit.group(3)]

    def prev_doctor_drugs(s, upto_tok):
        """Plan-like clinician mentions in this sentence before a token, else in the previous two sentences."""
        here = [m for m in by_sent.get(s, []) if start_tok[id(m)] < upto_tok]
        pool = here or [m for p in (s - 2, s - 1) for m in by_sent.get(p, [])]  # most recent last
        return [m for m in pool if m.status in ("plan", "hypothetical", "mentioned")
                and m.speaker in (None, "doctor", "clinician")]

    for s, idxs in sent_toks.items():
        spk = toks[idxs[0]]["spk"]
        if spk not in (None, "doctor", "clinician"):
            continue
        words = [toks[k]["t"] for k in idxs]
        text = " ".join(words)
        # strong cues, with a check on what they refer to
        for cue in STRONG_RETRACT:
            for hit in re.finditer(rf"(^|\s){re.escape(cue)}(\s|$)", text):
                cue_tok = idxs[0] + len(text[:hit.start()].split()) + len(cue.split())
                tail = " ".join(words[cue_tok - idxs[0]:cue_tok - idxs[0] + 4])
                direct = [m for m in by_sent.get(s, []) if 0 <= start_tok[id(m)] - cue_tok <= 3]
                points_back = cue in POINTS_BACK or re.match(r"(on )?(that|it|this)\b", tail)
                gap = said[toks[cue_tok - 1]["e"]:direct[0].start].lower() if direct else ""
                if points_back and ("," in gap or NEW_ORDER.search(gap)):
                    direct = []  # "start A, no, scratch that, prescribed B" in one breath takes back A, not B
                if direct:
                    target = direct[0]
                elif PRONOUN_OR_TIME.search(tail) or cue in POINTS_BACK:
                    cands = prev_doctor_drugs(s, cue_tok)
                    if not cands:
                        continue
                    target = cands[-1]
                else:
                    continue  # "hold off on doing any pottery": not about a drug
                if target.status != "retracted":
                    target.status, target.cues = "retracted", [cue]
                # the same drug proposed just before ("let's start X ... never mind, forget the X")
                t_ings = set(target.ingredients or [target.drug])
                for p in (s, s - 1, s - 2):
                    for m in by_sent.get(p, []):
                        if (m is not target and start_tok[id(m)] < start_tok[id(target)]
                                and set(m.ingredients or [m.drug]) & t_ings and m.status in ("plan", "hypothetical", "mentioned")):
                            m.status, m.cues = "retracted", [cue]
        # weak cues only in a clear "actually, let's do Y" construction, Y replacing an earlier drug
        weak = WEAK_RETRACT_RE.search(text) or INSTEAD_RE.search(text)
        if weak:
            cue_tok = idxs[0] + len(text[:weak.start()].split())
            replacement = [m for m in by_sent.get(s, []) if start_tok[id(m)] > cue_tok
                           and m.status not in ("hypothetical", "negated", "allergy", "retracted")]
            if INSTEAD_RE.search(text) and not WEAK_RETRACT_RE.search(text):
                replacement = [m for m in by_sent.get(s, []) if m.status not in ("negated", "allergy", "retracted")]
                earlier = [m for p in (s - 1, s - 2) for m in by_sent.get(p, [])
                           if m.status in ("plan", "hypothetical", "mentioned")
                           and m.speaker in (None, "doctor", "clinician")]
            else:
                earlier = prev_doctor_drugs(s, cue_tok)
            rep_ings = {x for r in replacement for x in (r.ingredients or [r.drug])}
            earlier = [e for e in earlier if e not in replacement and not (set(e.ingredients or [e.drug]) & rep_ings)]
            if replacement and earlier:
                target = earlier[-1]
                target.status, target.cues = "retracted", [weak.group(1) if weak.re is WEAK_RETRACT_RE else "instead"]
                for r in replacement:
                    if r.status in ("mentioned", "hypothetical"):
                        r.status = "plan"


def is_dictation(text: str) -> bool:
    return not SPEAKER.search(text)


def spoken_name(m: Mention) -> str:
    """The name as it was said, without the strength in a brand name: 'Dolo 650' -> 'dolo'."""
    return re.sub(r"\s+[\d.]+$", "", m.text.lower()) if m.kind == "brand" else m.text.lower()


def record_medicines(mentions: list[Mention]) -> list[dict]:
    """One entry for each medicine: the last clear thing said about it, with the latest details."""
    by_name: dict[tuple, list[Mention]] = {}
    for m in mentions:
        by_name.setdefault((spoken_name(m), m.status in ("allergy", "family")), []).append(m)
    out = []
    for (name, _), group in by_name.items():
        status = group[0].status
        for m in group[1:]:
            strong = m.status in ("plan", "stopped", "retracted") or (m.status == "current" and status != "plan")
            if strong or status in ("mentioned", "negated", "hypothetical"):
                status = m.status if m.status != "mentioned" else status
        same = [m for m in group if m.status == status]
        if status == "plan" and re.match(r"continu|refill|renew|restart|resum", (same[-1].cues or [""])[0], re.I):
            # "takes X 5 mg daily ... continue X": the details said before still hold
            same = [m for m in group if m.status in ("current", "mentioned")] + same

        def latest(key):
            return next((getattr(m, key) for m in reversed(same) if getattr(m, key) is not None), None)

        dosed = next((m for m in reversed(same) if m.dose is not None), None)
        contains = [] if same[-1].ingredients == [name] else same[-1].ingredients
        out.append({"name": name, "contains": contains, "status": status,
                    "dose": dosed and dosed.dose, "unit": dosed and dosed.unit,
                    "frequency": latest("frequency"), "duration": latest("duration")})
    return out


def active_plan(mentions: list[Mention]) -> list[Mention]:
    """Drugs that should end up in the record as the plan: not negated, retracted, stopped or hypothetical."""
    return [m for m in mentions if m.status in ("plan", "current", "mentioned")]


def summarise(mentions: list[Mention]) -> list[dict]:
    return [{k: v for k, v in m.as_dict().items() if v not in (None, [], "")} for m in mentions]
