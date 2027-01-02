"""Safety checks on medications, and an auditor that compares a clinical note with the conversation.

Two entry points:

    check_conversation(transcript)        what Med-Voice itself extracted: is any of it risky?
    audit_note(transcript, note, remote)  any note (ours or another scribe's) vs what was said

Every finding is an Issue with a severity, a plain-language message and the evidence it rests
on, so a reviewer can see why it was raised. review_queue() ranks them: the few things a doctor
must look at first.
"""
from __future__ import annotations

import re
from dataclasses import asdict, dataclass, replace
from pathlib import Path
from statistics import median

import jellyfish
from rapidfuzz.distance import Levenshtein
from wordfreq import zipf_frequency

from .dictation import ALLERGY_HINT, NO_ALLERGY, status_of
from .extract import POINTS_BACK, Mention, active_plan, find_mentions, is_dictation, spoken_name, _tokens, _words_number
from .lexicon import Lexicon, load

SEVERITY = {"high": 3, "medium": 2, "low": 1}

# Drug classes for allergy cross-checks. Demonstration list of well-known classes, not a
# clinical reference: a pharmacist should review before any real use.
CLASSES = {
    "penicillin": {"penicillin", "amoxicillin", "ampicillin", "cloxacillin", "flucloxacillin", "piperacillin",
                   "dicloxacillin", "benzathine penicillin", "phenoxymethylpenicillin"},
    "cephalosporin": {"cephalexin", "cefuroxime", "cefixime", "ceftriaxone", "cefpodoxime", "cefadroxil",
                      "cefotaxime", "cefazolin", "cefdinir", "ceftazidime", "cefoperazone"},
    "sulfonamide antibiotic": {"sulfamethoxazole", "sulfadiazine", "sulphasalazine"},
    "nsaid": {"ibuprofen", "diclofenac", "naproxen", "aspirin", "mefenamic acid", "aceclofenac", "nimesulide",
              "ketorolac", "indomethacin", "celecoxib", "etoricoxib", "piroxicam", "meloxicam", "ketoprofen"},
    "macrolide": {"azithromycin", "clarithromycin", "erythromycin", "roxithromycin"},
    "fluoroquinolone": {"ciprofloxacin", "levofloxacin", "ofloxacin", "moxifloxacin", "norfloxacin"},
    "statin": {"atorvastatin", "rosuvastatin", "simvastatin", "pravastatin", "pitavastatin", "lovastatin"},
    "opioid": {"morphine", "codeine", "tramadol", "oxycodone", "hydrocodone", "tapentadol", "fentanyl"},
}
CLASS_OF = {d: c for c, ds in CLASSES.items() for d in ds}
ALLERGY_ALIASES = {"sulfa": "sulfonamide antibiotic", "sulpha": "sulfonamide antibiotic", "penicillins": "penicillin",
                   "nsaids": "nsaid", "anti-inflammatories": "nsaid", "codeine": "opioid"}

EXAM_PHRASES = [
    r"lungs? (are |were )?clear", r"clear to auscultation", r"auscultation", r"on palpation", r"palpat",
    r"abdomen (is |was )?soft", r"non-?tender", r"no (cardiac )?murmurs?", r"regular rate and rhythm",
    r"heart sounds", r"bowel sounds", r"no lymphadenopathy", r"pupils (are )?equal", r"reflexes",
    r"no (pedal |lower extremity )?edema", r"tympanic membranes?", r"oropharynx", r"no rashes",
    r"range of motion", r"tenderness", r"physical exam(ination)?",
]
ACTIVE = {"plan", "current", "mentioned"}

# A few widely published look-alike / sound-alike pairs. String similarity misses most real
# confusions (tramadol / trazodone score only 0.66), so known pairs are checked directly.
# For the full ISMP List of Confused Drug Names (copyrighted, not redistributed here), save it
# yourself as safety/data/confused_pairs.csv with two columns: name,confused_with.
KNOWN_PAIRS = [
    ("hydroxyzine", "hydralazine"), ("clonidine", "clonazepam"), ("clonidine", "clozapine"),
    ("tramadol", "trazodone"), ("metformin", "metronidazole"), ("glipizide", "glyburide"),
    ("risperidone", "ropinirole"), ("lamotrigine", "lamivudine"), ("prednisone", "prednisolone"),
    ("amlodipine", "amiloride"), ("metoprolol", "misoprostol"), ("bupropion", "buspirone"),
    ("duloxetine", "paroxetine"), ("atomoxetine", "atorvastatin"), ("carbamazepine", "oxcarbazepine"),
    ("cefuroxime", "cefotaxime"), ("losartan", "valsartan"), ("chlorpromazine", "chlorpropamide"),
]


def _load_pairs():
    pairs = {}
    extra = Path(__file__).resolve().parent / "data" / "confused_pairs.csv"
    rows = list(KNOWN_PAIRS)
    if extra.exists():
        import csv
        with open(extra, encoding="utf-8") as f:
            rows += [(r[0], r[1]) for r in csv.reader(f) if len(r) >= 2 and r[0].lower() != "name"]
    for a, b in rows:
        a, b = a.strip().lower(), b.strip().lower()
        pairs.setdefault(a, set()).add(b)
        pairs.setdefault(b, set()).add(a)
    return pairs


CONFUSABLE = _load_pairs()


@dataclass
class Issue:
    code: str
    severity: str
    message: str
    drug: str | None = None
    evidence: str | None = None
    names: list[str] | None = None  # the medicines in the record that this is about
    status: str | None = None  # for a medicine that is missing: where it would belong
    close: list[str] | None = None  # for a medicine that is missing: names that sound like it

    def as_dict(self):
        return {k: v for k, v in asdict(self).items() if v is not None}


def _ings(m: Mention) -> set[str]:
    return set(m.ingredients) or {m.drug}


def _classes(ings: set[str]) -> set[str]:
    return {CLASS_OF[i] for i in ings if i in CLASS_OF}


# ---------- checks on extracted medications ----------

def _sold_mg(m: Mention, lex: Lexicon) -> list[float]:
    """Strengths sold for this medicine, in mg."""
    out = []
    for g in (lex.lookup(m.drug) or {"strengths": []})["strengths"]:
        for s in lex.generics.get(g, {}).get("strengths", []):
            val, unit = s.split()
            if unit in ("mg", "mcg", "g"):
                out.append(float(val) * {"mg": 1, "mcg": 0.001, "g": 1000}[unit])
    return out


def _strength_ok(m: Mention, lex: Lexicon) -> bool | None:
    if m.dose is None or m.unit not in ("mg", "mcg", "g"):
        return None
    info = lex.lookup(m.drug)
    if not info or re.search(rf"\b{m.dose:g}$", m.drug):
        return None  # "augmentin 625": the number is the product's own label
    dose_mg = m.dose * {"mg": 1, "mcg": 0.001, "g": 1000}[m.unit]
    marketed = _sold_mg(m, lex)
    if not marketed:
        return None
    multiples = (0.25, 0.5, 1, 1.5, 2, 3, 4)
    return any(abs(dose_mg - s * k) < 1e-6 * max(1, dose_mg) for s in marketed for k in multiples)


def _far_off(m: Mention, lex: Lexicon) -> bool:
    """At least five times more or less than the middle strength sold: perhaps ten times too much or too little.
    The middle is used because the product list has typing mistakes, such as levothyroxine 75 mg for 75 mcg."""
    sold = _sold_mg(m, lex)
    dose = (m.dose or 0) * {"mg": 1, "mcg": 0.001, "g": 1000}.get(m.unit, 0)
    if not sold or not dose or (dose <= 2000 and _strength_ok(m, lex) is not False):
        return False
    return not median(sold) / 5 < dose < median(sold) * 5


_BARE_DOSE = re.compile(
    r"\s+(?:(?:from\s+\d[\d.]*\s+)?to\s+)?(\d+(?:\.\d+)?)(?![\d.]*\d)(?!\s*(?:%|/|:|x\b|percent|per\s*cent|times?\b"
    r"|hourly\b|(?:hour|day|week|month|year|minute)s?\b|am\b|pm\b|o'clock))(\s*(?:or|to|-)\s*\d)?", re.I)


_COUNT_OR_STRENGTH = re.compile(
    r"\b(?:(?:one|two|three|four)\s+(?:twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)(?:[\s-]+five)?[\s-]*"
    r"(?:mg|mcg|milligrams?|micrograms?)\s+(?:tablet|capsule|pill)s?|(?<![\d.,])(?:one|two|three|four|[1-4])\s+"
    r"\d[\d,.]*\s*(?:mg|mcg|milligrams?|micrograms?)(?:\s+(?:tablet|capsule|pill)s?)?)\b", re.I)


def _count_or_strength(text: str, mentions: list[Mention]) -> list[Issue]:
    """"Two fifty mg tablets" is 250 mg, or two tablets of 50 mg. "2 50 mg" is the same when speech writes digits."""
    issues = []
    for hit in _COUNT_OR_STRENGTH.finditer(text):
        near = min(mentions, key=lambda m: min(abs(m.start - hit.end()), abs(hit.start() - m.end)), default=None)
        if near and near.status not in ("allergy", "family"):
            issues.append(Issue("dose_unclear", "high", f'"{hit.group()}" can be one strength, or a number of tablets. '
                                f"Check the dose of {near.text}.", near.drug, hit.group(), [spoken_name(near)]))
    return issues


def _doses_without_unit(text: str, mentions: list[Mention], lex: Lexicon) -> list[Issue]:
    """"Calpol 500", "metformin 850 twice daily": use the unit it is sold in, or keep the number and ask."""
    issues = []
    for m in mentions:
        tail = text[m.end:]
        words = re.findall(r"\s+([a-z]+)", re.match(r"(?:\s+[a-z]+){0,6}", tail, re.I).group().lower())
        number, used = _words_number(words, 0) if words else (None, 0)
        if number is not None:  # "Dolo six fifty"
            tail = f" {number:g}" + re.sub(rf"^(?:\s+[a-z]+){{{used}}}", "", tail, flags=re.I)
        hit = _BARE_DOSE.match(tail)
        if not hit or m.status in ("allergy", "family") or (m.dose is not None and m.unit not in ("tablets", "capsules")):
            continue
        dose, sold = float(hit.group(1)), (lex.lookup(m.drug) or {"strengths": {}})["strengths"].values()
        units = {unit for strengths in sold for unit in ("mg", "mcg") if f"{dose:g} {unit}" in strengths}
        usual = median(_sold_mg(m, lex) or [0])  # ten times away is a typing mistake in the product list
        units = {u for u in units if usual / 10 < dose * (1 if u == "mg" else 0.001) < usual * 10}
        if re.match(r"\s*(?:tablet|capsule|pill|puff|drop|ml\b|unit)", tail[hit.end(1):], re.I):
            continue  # "calpol 2 tablets"
        m.dose, m.unit = dose, units.pop() if len(units) == 1 and not hit.group(2) else None
        if m.unit is None and m.status in ("plan", "current"):
            issues.append(Issue("dose_unit_missing", "high", f"{dose:g} was said after {m.text} without a unit. Check the dose.",
                                m.drug, m.text + hit.group(), [spoken_name(m)]))
    return issues


def sound_alikes(name: str, lex: Lexicon, exclude: set[str] = frozenset(), limit: int = 3) -> list[tuple[str, float]]:
    """Other real drugs that could be confused with `name` by ear or by eye."""
    target = name.lower()
    pool = list(lex.generics) + [b for b, v in lex.brands.items() if v["products"] >= 10 and " " not in b]
    out = []
    for cand in pool:
        if (cand == target or cand in exclude or abs(len(cand) - len(target)) > 3 or cand[:1] != target[:1]
                or cand.startswith(target) or target.startswith(cand)):
            continue
        jw = jellyfish.jaro_winkler_similarity(target, cand)
        if jw < 0.84:
            continue
        same_sound = jellyfish.metaphone(target) == jellyfish.metaphone(cand)
        if same_sound or Levenshtein.normalized_similarity(target, cand) >= 0.7 or jw >= 0.9:
            if lex.ingredients(cand) & (lex.ingredients(target) | {target}):
                continue  # same medicine under another name
            out.append((cand, round(jw, 3)))
    known = [(c, 1.0) for c in sorted(CONFUSABLE.get(target, ())) if c not in exclude]
    names = {c for c, _ in known}
    return (known + [x for x in sorted(out, key=lambda x: -x[1]) if x[0] not in names])[:limit]


def possible_mishearings(transcript: str, lex: Lexicon, mentions: list[Mention]) -> list[Issue]:
    """Words that are not real drugs but sound like one: 'metforman', 'bactarvy'."""
    taken = {(m.start, m.end) for m in mentions}
    primary = list(lex.generics) + [b for b, v in lex.brands.items() if v["products"] >= 999]
    secondary = [b for b, v in lex.brands.items() if 50 <= v["products"] < 999 and " " not in b]
    issues, seen = [], set()
    for t in _tokens(transcript):
        w = t["t"]
        if len(w) < 6 or w in seen or any(s <= t["s"] < e for s, e in taken) or not w.isalpha():
            continue
        if zipf_frequency(w, "en") >= 1.5 or lex.lookup(w):
            continue
        seen.add(w)
        best = (None, 0)
        for pool in (primary, secondary):
            best = max(((c, jellyfish.jaro_winkler_similarity(w, c)) for c in pool if c[:1] == w[:1]
                        and abs(len(c) - len(w)) <= 2 and Levenshtein.distance(w, c) <= 2),
                       key=lambda x: x[1], default=(None, 0))
            if best[0] and best[1] >= 0.9:
                break
        if best[0] and best[1] >= 0.9 and Levenshtein.distance(w, best[0]) <= 2:
            issues.append(Issue("possible_mishearing", "high",
                                f'"{w}" is not a known medicine; did the speaker say "{best[0]}"?',
                                drug=best[0], evidence=w))
    return issues


_EXPECTED = re.compile(r"\b(?:prescrib(?:e|ed|ing)|taking|takes|start(?:ed|ing)?(?:\s+(?:him|her|them))?\s+on"
                       r"|(?:allergic|allergy|allergies)\s+to)\b", re.I)
# One item of a list. A new verb starts a new item, because speech has no commas: "takes A prescribed B"
_ITEM = re.compile(rf"(?:^|,|\band\b|\bor\b|(?={_EXPECTED.pattern}))"
                   rf"((?:{_EXPECTED.pattern})?(?:(?!,(?!\d)|\band\b|\bor\b|{_EXPECTED.pattern}).)*)", re.I)
_ORDER = re.compile(r"\b(?:start|prescribed?|takes?|taking|give)\b", re.I)
_LIST_ENDS = re.compile(
    r"\b(?:he|she|they|it|is|are|was|were|has|have|had|will|asked|told|advised|return|review|follow)\b", re.I)
_DETAILS = re.compile(
    r"\b(?:for|to|because|since|after|before|when|as needed|once|twice|daily|every|with|without)\b|\d", re.I)
# Not "11 mg/dl"; but "20 mg/1 daily" and "20 mg/s daily" are how Whisper sometimes writes "20 mg once daily"
_NOT_A_DOSE = r"(?!\s*(?:/\s*(?:dl|l|ml|kg|g|mmol|mol|min)\b|per\b|%|dl\b))"
_DOSE = re.compile(r"(?<![\d.,])\d[\d.,]*\s*(?:mg|mcg|milligrams?|micrograms?)\b" + _NOT_A_DOSE, re.I)
# Words that do not suggest a medicine was said
_ORDINARY = set("""a an the this that these those his her my your their some any no not all other same usual regular new
of at in on by and or up from about around then also now please just only another each i you we him them mean sorry
actually rather make correction dose doses total maximum increase increased reduce reduced decrease decreased give given
gave start started add added continue put medicine medicines medication medications tablet tablets capsule capsules syrup
drug drugs treatment antibiotics painkillers nothing anything rest fluid fluids water plenty steam exercise exercises
physiotherapy diet care today tomorrow morning night bedtime food take taking takes prescribed""".split())


def unrecognised_words(text: str, mentions: list[Mention]) -> list[tuple[str, str, int]]:
    """Dictated words where a medicine belongs but none was found: after "prescribed", or before a dose."""
    missed = []
    for sentence in re.finditer(r"(?:[^.;?!]|\.(?=\d))+", text):
        listing, status = False, "plan"
        for item in _ITEM.finditer(sentence.group()):
            words, start = item.group(1), sentence.start() + item.start(1)
            end = start + len(words)
            verbs = list(_EXPECTED.finditer(words))
            if verbs:
                verb = verbs[-1].group().lower()
                status = "allergy" if verb.startswith("allerg") else "current" if verb.startswith("tak") else "plan"
                listing, words = True, words[verbs[-1].end():]
            elif _LIST_ENDS.search(words):
                listing = False
            dose = _DOSE.search(words)
            if not listing and not dose or re.sub(r"^no\s+", "", words.strip(" ,").lower()) in POINTS_BACK:
                continue  # "..., no, cancel that, ..." is not a medicine
            name = words[:dose.start()] if dose else _DETAILS.split(words)[0]
            unusual = [w for w in re.findall(r"[a-z][a-z'-]+", name.lower()) if w not in _ORDINARY]
            words = words[:dose.end()] if dose else name  # the dose is shown too, so it is not lost
            if unusual and not any(start <= m.start < end for m in mentions):
                missed.append((words.strip(" ,"), status, start))
        # An order with a dose but no medicine at all: even ordinary words may be a misheard name
        order = _ORDER.search(sentence.group())
        dose = order and _DOSE.search(sentence.group(), order.end())
        begin, end = sentence.span()
        if dose and not any(begin <= m.start < end for m in mentions) and not any(
                begin <= s < begin + dose.end() for _, _, s in missed):
            status = "current" if order.group().lower().startswith("tak") else "plan"
            missed.append((sentence.group()[order.start():dose.end()], status, begin + order.start()))
    return missed


def _allergy_words(text: str) -> list[Mention]:
    """Allergies to a group, such as "sulfa", which is not the name of one medicine."""
    out = []
    for word in ALLERGY_ALIASES:
        for hit in re.finditer(rf"\b{re.escape(word)}\b", text, re.I):
            first = max(text.rfind(mark, 0, hit.start()) for mark in ".;?!") + 1
            status, cues = status_of(text[first:hit.start()], re.split(r"[.;?!]", text[hit.end():])[0])
            if status == "allergy":
                out.append(Mention(hit.group(), word, "group", [], hit.start(), hit.end(), -1, None, status="allergy", cues=cues))
    return out


def _sentences(text: str) -> list[tuple[int, int]]:
    return [m.span() for m in re.finditer(r"(?:[^.;?!]|\.(?=\d))+", text)]


def _loose_allergies(text: str, mentions: list[Mention]) -> list[Issue]:
    """A medicine in a sentence about an allergy, in words that fit no rule: record the allergy and ask."""
    issues = []
    for start, end in _sentences(text):
        said = text[start:end]
        if not ALLERGY_HINT.search(said) or NO_ALLERGY.search(said):
            continue
        here = [m for m in mentions if start <= m.start < end]
        known = any(m.status == "allergy" for m in here)
        for m in here:
            hint = ALLERGY_HINT.search(said)
            # "hives when taking X", but not "swelling after standing, takes X"
            about = "allerg" not in hint.group().lower() and "," not in said[hint.end():max(hint.end(), m.start - start)]
            if m.status == "mentioned" or not known and (m.status in ("historical", "stopped", "negated")
                                                         or m.status == "current" and about):
                m.status, m.cues = "allergy", [hint.group()]
                issues.append(Issue("allergy_unclear", "high", f"{m.text} is recorded as an allergy. Is that right?",
                                    m.drug, said.strip(), [spoken_name(m)]))
    return issues


def _unclear_status(mentions: list[Mention], issues: list[Issue]) -> list[Issue]:
    """Nothing said why this medicine was named. "Allergic to" may have been misheard, so the person decides."""
    settled = {spoken_name(m) for m in mentions if m.status != "mentioned" or m.cues}
    settled |= {n for i in issues for n in i.names or []}
    return [Issue("status_unclear", "high", f"It is not clear why {name} was said. Choose its status, for example an allergy.",
                  m.drug, m.text, [name])
            for name, m in {spoken_name(m): m for m in mentions}.items() if name not in settled]


# Words that change or cancel what was just said
_CHANGE = re.compile(
    r"\bsorry\b|\bcorrection\b|\bmake (?:that|it)\b|\bi meant?\b|\bsecond thought\b|\b(?:by )?mistake\b"
    r"|\bcancel\b|\bdelete\b|\bscratch\b|\bstrike\b|\bforget (?:that|it|about|the)\b|\bremove\b(?!\s+(?:the\s+)?(?:stitch|sutur|dressing|drain|cathet|cast\b|bandage|plaster|splint))|\btake (?:that|it) (?:back|out|off)\b"
    r"|\bdecided (?:against|not to)\b|\b(?:do not|don't) (?:give|start|take|use|prescribe) (?:it|that|them|this|those)\b"
    r"(?!\s+(?:on|with|before|after|if|when|at|until|more)\b)|\bstop(?:ped)? (?:it|that|them)\b(?![^.;]*\bif\b)|\brather\b(?! than)|\binstead\b(?! of)|\b(?:hold off|wait on)\b|\bno,? (?:not|wait|no|make|give|start|use)\b|\bactually,? (?:no|make|give|use)\b", re.I)


def _unsettled_changes(text: str, mentions: list[Mention]) -> list[Issue]:
    """"Sorry", "cancel", "make that" after a medicine: if the rules did not settle what changed, ask."""
    issues, spans = {}, _sentences(text)
    for hit in _CHANGE.finditer(text):
        n = next((i for i, (_, end) in enumerate(spans) if hit.start() < end), len(spans) - 1)
        since = spans[max(0, n - 2)][0]
        earlier = [m for m in mentions if since <= m.start < hit.start()]
        if not earlier:
            continue
        last = earlier[-1]
        settled = last.status == "retracted" or (
            last.corrected_from is not None and not any(s > last.start for s, _ in spans if s < hit.start()))
        same = [m for m in earlier if m.sentence == last.sentence]
        # "Start A and B. Scratch that.": B is taken back, but was A meant too?
        doubt = [m for m in (same[:-1] if settled and last.status == "retracted" else [] if settled else same)
                 if m.status in ("plan", "current")]
        said = " ".join(text[last.start:spans[n][1]].split())
        for m in doubt:
            issues.setdefault(spoken_name(m), Issue(
                "change_unclear", "high", f'"{hit.group()}" was said after {m.text}. Is {m.text} still right, and its dose?',
                m.drug, said, [spoken_name(m)]))
    return list(issues.values())


_DOSES = re.compile(r"(\d[\d.,]*)\s*(mg|mcg|g|milligrams?|micrograms?|grams?)\b" + _NOT_A_DOSE, re.I)
_MAXIMUM = re.compile(r"\b(?:max(?:imum)?|(?:not|no) more than)\b[^,.;]*", re.I)
_EITHER = re.compile(r"\b\d[\d.]*\s*(?:mg\s*)?or\s*\d[\d.]*\s*(?:mg|mcg|milligrams?|micrograms?)\b", re.I)


def _several_doses(text: str, mentions: list[Mention], missed: list) -> list[Issue]:
    """"40 mg for 5 days, then 20 mg": the record holds one dose, so the person must check it."""
    issues = []
    for m, nxt in zip(mentions, mentions[1:] + [None]):
        end = next(e for _, e in _sentences(text) if m.start < e)
        # stop at the next medicine, also when it was not recognised
        end = min([end] + ([nxt.start] if nxt else []) + [start for _, _, start in missed if start > m.end])
        after = _MAXIMUM.sub("", text[m.end:end])
        if m.status not in ("plan", "current") or m.corrected_from is not None or re.search(r"\bfrom\s+\d", after, re.I):
            continue
        if len({d.group(1) for d in _DOSES.finditer(after)}) > 1 or _EITHER.search(after) \
                or re.match(r"\s*(?:dose\s+)?by\s+\d", after, re.I):  # "reduce X by 5 mg" is not the dose
            issues.append(Issue("dose_conflict", "high", f"The dose of {m.text} changes or was said more than once. Check the dose in the record.",
                                m.drug, (m.text + after).strip(), [spoken_name(m)]))
    return issues


_SOUNDS_LIKE_A_NUMBER = re.compile(r"\s+(for|to|too)\s+(\d[\d.,]*\s*(?:mg|mcg|milligrams?|micrograms?))\b", re.I)
_DOSE_CHANGE = re.compile(r"\b(?:increas\w*|decreas\w*|reduc\w*|rais\w*|lower\w*|chang\w*|titrat\w*|adjust\w*|switch\w*|bring\w*|up|down|from|step\w*|taper\w*)\b", re.I)


def _misheard_numbers(text: str, mentions: list[Mention]) -> list[Issue]:
    """"ibuprofen for 100 mg": "four hundred" sounds the same. "Increase it to 100 mg" is fine."""
    issues = []
    for m in mentions:
        hit = _SOUNDS_LIKE_A_NUMBER.match(text, m.end)
        first = next(s for s, e in _sentences(text) if m.start < e)
        if not hit or m.status not in ("plan", "current", "mentioned") or hit.group(1).lower() != "for" and _DOSE_CHANGE.search(text[first:m.start]):
            continue
        number = "4" if hit.group(1).lower() == "for" else "2"
        issues.append(Issue("dose_unclear", "high", f'"{hit.group().strip()}" may be a misheard dose that starts with {number}. '
                            f"Check the dose of {m.text}.", m.drug, text[m.start:hit.end()], [spoken_name(m)]))
    return issues


_NEW_ORDER = re.compile(r"\b(?:start|prescribe|give|add|put|try)\b", re.I)


def _unsure_retractions(text: str, mentions: list[Mention], missed: list) -> tuple[list[Issue], set[int]]:
    """"Prescribed A. Start [misheard]. Scratch that." is probably not about A, so A stays and the person is asked.
    Returns the questions, and where the misheard words that were probably taken back start."""
    issues, taken_back = {}, set()
    for m in mentions:
        cue = text.lower().find(m.cues[0], m.end) if m.status == "retracted" and m.cues else -1
        if cue < 0:
            continue
        between = [start for _, _, start in missed if m.end <= start < cue]
        if between or _NEW_ORDER.search(text, m.end, cue):
            taken_back.update(between[-1:])
            issues[spoken_name(m)] = Issue(
                "retraction_unclear", "high",
                f'"{m.cues[0]}" may be about something said after {m.text}. Is {m.text} still prescribed?',
                m.drug, text[m.start:cue + len(m.cues[0])], [spoken_name(m)])
            m.status = "plan"
    return list(issues.values()), taken_back


def _rare_brand_checks(mentions: list[Mention], lex: Lexicon) -> list[Issue]:
    """Dictation: with 200,000 brand names, a misheard word is often somebody's brand ("satron").
    A rare one is trusted only when the strength that was said is sold under that name."""
    issues = {}
    for m in mentions:
        brand = lex.brands.get(m.drug) if m.kind == "brand" else None
        if not brand or brand["products"] >= 5 or re.search(r"\d", m.drug):
            continue
        sold = {s for strengths in brand["strengths"].values() for s in strengths}
        if m.dose is None or f"{m.dose:g} {m.unit or 'mg'}" not in sold:
            issues[m.drug] = Issue("rare_brand", "high", f"{m.text} is a rare brand name ({' or '.join(brand['generics'])}). "
                                   "Is it the medicine that was said?", m.drug, m.text, [spoken_name(m)])
    return list(issues.values())


def _same_drug_checks(active: list[Mention]) -> list[Issue]:
    """Dictation: one ingredient under two names, or one medicine with two doses."""
    issues, done = [], set()
    for i, a in enumerate(active):
        for b in active[i + 1:]:
            names = [spoken_name(a), spoken_name(b)]
            shared = _ings(a) & _ings(b)
            if "plan" not in (a.status, b.status) or not shared or tuple(sorted(names)) in done:
                continue
            if names[0] != names[1]:
                done.add(tuple(sorted(names)))
                issues.append(Issue("duplicate_ingredient", "high",
                                    f"{a.text} and {b.text} both contain {', '.join(sorted(shared))}.",
                                    a.drug, f"{a.text} / {b.text}", names))
            elif a.status == b.status and None not in (a.dose, b.dose) and (a.dose, a.unit) != (b.dose, b.unit):
                done.add(tuple(sorted(names)))
                issues.append(Issue("dose_conflict", "high",
                                    f"Two doses were said for {names[0]}: {a.dose:g} {a.unit or ''} and {b.dose:g} {b.unit or ''}.",
                                    a.drug, f"{a.text} {a.dose:g} / {b.text} {b.dose:g}", names[:1]))
    return issues


def _allergy_evidence(allergies: list[Mention], m: Mention) -> str:
    return " / ".join(dict.fromkeys([f"{' '.join(a.cues)} {a.text}" for a in allergies] + [m.text]))


def _allergy_conflict(m: Mention, allergies, allergy_ings: set[str], allergy_classes: set[str]) -> Issue | None:
    ings = _ings(m)
    evidence = _allergy_evidence(allergies, m)
    if ings & allergy_ings:
        return Issue("allergy_conflict", "high",
                     f"{m.drug} contains {', '.join(sorted(ings & allergy_ings))}, which the patient is allergic to",
                     m.drug, evidence, [spoken_name(m)])
    if cls := _classes(ings) & allergy_classes:
        return Issue("allergy_class_conflict", "high",
                     f"{m.drug} is a {', '.join(sorted(cls))}; the patient reported an allergy to that class",
                     m.drug, evidence, [spoken_name(m)])
    return None


def _allergy_groups(allergies: list[Mention]) -> set[str]:
    groups = {ALLERGY_ALIASES[m.drug] for m in allergies if m.drug in ALLERGY_ALIASES}
    for m in allergies:
        groups |= _classes(_ings(m)) | ({CLASS_OF.get(m.drug)} - {None})
    return groups


def check_medicines(rows: list[dict], lex: Lexicon | None = None) -> list[Issue]:
    """Allergy and duplicate checks on the finished list, which the person may have changed."""
    lex = lex or load()
    mentions = []
    for row in rows:
        name = re.sub(r"\b(?:allergy|allergic to)\b", "", row["name"], flags=re.I).strip() or row["name"]
        info = lex.lookup(name) or {"name": name.lower(), "kind": "generic", "generics": []}
        ingredients = sorted({x.strip() for combo in info["generics"] for x in combo.split("+")})
        mentions.append(Mention(name, info["name"], "typed", ingredients, 0, 0, 0, None, status=row["status"]))
    allergies = [m for m in mentions if m.status == "allergy"]
    ings = set().union(*(_ings(a) for a in allergies)) if allergies else set()
    active = [m for m in mentions if m.status in ("plan", "current")]
    found = [_allergy_conflict(m, allergies, ings, _allergy_groups(allergies)) for m in active]
    issues = [i for i in found if i] + _same_drug_checks(active)
    for issue in issues:  # these words may have been typed, so the page must not show them as "Heard"
        issue.evidence = " ".join(issue.evidence.split())
        issue.message += f" ({issue.evidence})"
    return issues


def check_conversation(transcript: str, lex: Lexicon | None = None) -> tuple[list[Mention], list[Issue]]:
    lex = lex or load()
    dictated = is_dictation(transcript)
    mentions = find_mentions(transcript, lex, dictated=dictated)
    issues: list[Issue] = []
    if dictated:
        taken = {m.start for m in mentions}
        mentions = sorted(mentions + [m for m in _allergy_words(transcript) if m.start not in taken], key=lambda m: m.start)
        issues += _count_or_strength(transcript, mentions) + _doses_without_unit(transcript, mentions, lex)
        missed = unrecognised_words(transcript, mentions)
        unsure, taken_back = _unsure_retractions(transcript, mentions, missed)
        issues += unsure + _loose_allergies(transcript, mentions)
        asked = {n for i in unsure for n in i.names}
        issues += [i for i in _unsettled_changes(transcript, mentions) + _misheard_numbers(transcript, mentions) + _several_doses(transcript, mentions, missed)
                   if not asked & set(i.names)]
        issues += _unclear_status(mentions, issues)
    active = active_plan(mentions)
    allergies = [m for m in mentions if m.status == "allergy"]
    allergy_words = set(re.findall(r"allergic to (\w+)|(\w+) allergy", transcript.lower()))
    allergy_classes = {ALLERGY_ALIASES[w] for pair in allergy_words for w in pair if w in ALLERGY_ALIASES}
    if dictated:  # tags are missing, so whose allergy it is was decided by the words around it
        allergy_classes = {ALLERGY_ALIASES[m.drug] for m in allergies if m.drug in ALLERGY_ALIASES}
    for a in allergies:
        allergy_classes |= _classes(_ings(a)) | ({CLASS_OF.get(a.drug)} - {None})
    allergy_ings = set().union(*(_ings(a) for a in allergies)) if allergies else set()

    for m in active:
        ings = _ings(m)
        if m.status != "plan" and not dictated:
            continue  # checks apply to what the clinician is prescribing, not every passing mention
        if conflict := _allergy_conflict(m, allergies, allergy_ings, allergy_classes):
            issues.append(conflict)
        if m.status != "plan":
            continue
        sold = _strength_ok(m, lex)
        # A similar name is only worth a question when the dose fits the other medicine and not this one
        similar = [c for c, score in sound_alikes(m.drug if m.kind == "generic" else m.drug.split()[0], lex, exclude=ings)
                   if score >= 0.92 and _strength_ok(replace(m, drug=c), lex)] if sold is False else []
        if similar:
            issues.append(Issue("sound_alike", "high",
                                f"{m.drug} is not sold as {m.dose:g} {m.unit}, but the similar name {', '.join(similar)} is; "
                                "which one was meant?", m.drug, f"{m.text} {m.dose:g} {m.unit}", [spoken_name(m)]))
        elif sold is False or dictated and _far_off(m, lex):
            issues.append(Issue("unusual_strength", "high" if dictated and _far_off(m, lex) else "low",
                                f"{m.dose:g} {m.unit} of {m.drug} is not a strength in the Indian product list; please confirm",
                                m.drug, f"{m.text} {m.dose:g} {m.unit}" if dictated else m.text, [spoken_name(m)]))
        if m.corrected_from is not None:
            issues.append(Issue("dose_corrected", "low",
                                f"Dose of {m.drug} was corrected in speech from {m.corrected_from:g} to {m.dose:g}; recorded {m.dose:g}",
                                m.drug, m.text))
    # same ingredient twice (e.g. Dolo + Crocin are both paracetamol)
    if dictated:
        issues += _rare_brand_checks([m for m in mentions if m.status in ("plan", "current", "allergy")], lex)
        issues += _same_drug_checks([m for m in active if m.status in ("plan", "current")])
    plan_like = [m for m in active if not dictated and m.status == "plan" and (m.dose or m.frequency)]
    for i, a in enumerate(plan_like):
        for b in plan_like[i + 1:]:
            shared = _ings(a) & _ings(b)
            if shared and a.drug != b.drug and a.sentence != b.sentence and a.kind != b.kind or (
                    shared and a.drug != b.drug and a.kind == b.kind == "brand"):
                issues.append(Issue("duplicate_ingredient", "high",
                                    f"{a.drug} and {b.drug} both contain {', '.join(sorted(shared))}",
                                    a.drug, f"{a.text} / {b.text}"))
    for m in mentions:
        if m.status == "retracted":
            issues.append(Issue("retracted", "low", f"{m.drug} was proposed and then retracted; kept out of the plan",
                                m.drug, m.text))
    misheard = possible_mishearings(transcript, lex, mentions)
    if dictated:
        issues += [Issue("possible_mishearing", "high", f'No known medicine was recognised in "{words}".',
                         evidence=words, status="retracted" if start in taken_back else status)
                   for words, status, start in missed
                   if not any(i.evidence in words.lower() for i in misheard)]
    return mentions, issues + misheard


# ---------- note auditor ----------

def _same_family(x: set[str], y: set[str]) -> bool:
    """'insulin' and 'insulin glargine', 'vitamin d' and 'vitamin d3' name the same medicine at different detail."""
    return any(p == q or (len(p) > 6 and (q.startswith(p + " ") or q.startswith(p))) or
               (len(q) > 6 and (p.startswith(q + " ") or p.startswith(q))) for p in x for q in y)


def _match(a: Mention, pool: list[Mention]) -> list[Mention]:
    return [b for b in pool if _same_family(_ings(a), _ings(b)) or a.drug == b.drug]


def audit_note(transcript: str, note: str, remote: bool = False, lex: Lexicon | None = None) -> list[Issue]:
    """Compare a clinical note with the conversation it claims to document."""
    lex = lex or load()
    said = find_mentions(transcript, lex)
    written = find_mentions(note, lex, note=True)
    issues: list[Issue] = []
    misheard = {i.drug: i.evidence for i in possible_mishearings(transcript, lex, said)}
    note_active = [m for m in written if m.status in ACTIVE]
    for w in note_active:
        hits = _match(w, said)
        if not hits and (w.drug in misheard or lex.ingredients(w.drug) & set().union(
                *(lex.ingredients(d) for d in misheard)) if misheard else False):
            word = misheard.get(w.drug) or next(v for d, v in misheard.items() if lex.ingredients(d) & lex.ingredients(w.drug))
            issues.append(Issue("transcript_mishearing", "low",
                                f'The note has {w.drug}; the transcript has "{word}", probably the same drug misheard',
                                w.drug, word))
            continue
        if not hits:
            issues.append(Issue("unsupported_drug", "high",
                                f"The note lists {w.drug}, but no matching medicine was said in the visit",
                                w.drug, w.text))
            continue
        active_hits = [h for h in hits if h.status in ACTIVE | {"hypothetical"}]  # optional advice may be noted
        if not active_hits:
            status = sorted({h.status for h in hits})
            issues.append(Issue("contradicts_conversation", "high",
                                f"The note records {w.drug} as active, but in the visit it was {' / '.join(status)}",
                                w.drug, hits[-1].text))
            continue
        if w.dose is not None and w.unit in ("mg", "mcg", "g", "units", "ml"):
            said_doses = {h.dose for h in hits if h.dose is not None and h.status != "retracted" and h.unit == w.unit}
            pre_correction = {h.corrected_from for h in active_hits if h.corrected_from is not None}
            if w.dose in pre_correction and w.dose not in said_doses:
                issues.append(Issue("pre_correction_dose", "high",
                                    f"The note has {w.drug} {w.dose:g}, the dose the speaker corrected away from",
                                    w.drug, w.text))
            elif said_doses and w.dose not in said_doses:
                issues.append(Issue("dose_mismatch", "high",
                                    f"The note has {w.drug} {w.dose:g}{' ' + w.unit if w.unit else ''}; the visit said "
                                    f"{', '.join(f'{d:g}' for d in sorted(said_doses))}", w.drug, w.text))
    for s in said:
        if s.status == "plan" and s.speaker in (None, "doctor", "clinician") and not _match(s, written):
            issues.append(Issue("omitted_drug", "medium",
                                f"{s.drug} was planned in the visit but is missing from the note", s.drug, s.text))
    if remote:
        low_t, found = transcript.lower(), []
        for pat in EXAM_PHRASES:
            m = re.search(pat, note.lower())
            if m and not re.search(pat, low_t):
                found.append(note[m.start():m.end()])
        if found:
            issues.append(Issue("exam_in_remote_visit", "high",
                                "Physical-exam findings in a remote visit that were not said in the conversation: "
                                + "; ".join(dict.fromkeys(found)), evidence=found[0]))
    return _dedupe(issues)


def _dedupe(issues):
    seen, out = set(), []
    for i in issues:
        key = (i.code, i.drug, i.evidence)
        if key not in seen:
            seen.add(key)
            out.append(i)
    return out


def review_queue(issues: list[Issue], top: int = 3) -> dict:
    """Rank findings so the doctor sees the few that matter first."""
    ranked = sorted(issues, key=lambda i: -SEVERITY[i.severity])
    must = [i for i in ranked if i.severity == "high"]
    return {"needs_your_eyes": [i.as_dict() for i in (must or ranked)[:top]],
            "total": len(issues), "high": len(must),
            "other": [i.as_dict() for i in ranked if i not in (must or ranked)[:top]]}
