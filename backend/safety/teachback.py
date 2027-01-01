"""Teach-back: the patient says the plan back in their own words, and we compare it with the record.

Teach-back ("closing the loop") is an established technique: ask the patient to explain the
plan instead of asking "do you understand?". Questions are open on purpose; a yes/no read-back
invites a reflexive "yes".

    questions = make_questions(plan)          # plan = active Mentions from the visit
    result = reconcile(plan, patient_answer)  # patient_answer = transcript of what they said back

A mismatch can mean two different things, and both matter: the patient misunderstood, or the
record is wrong. Either way the doctor is told before the patient leaves.

Language: questions are produced in English. Speaking them in the patient's language needs a
translation step (for example IndicTrans2 or Sarvam for Telugu and Hindi); that hook is
`translate`, which by default returns the text unchanged.
"""
from __future__ import annotations

from typing import Callable

from .extract import Mention, find_mentions
from .guard import Issue
from .lexicon import Lexicon, load


def make_questions(plan: list[Mention], translate: Callable[[str], str] = lambda s: s) -> list[str]:
    qs = []
    if plan:
        qs.append("Can you tell me, in your own words, which medicines you are going to take?")
    if any(m.dose for m in plan):
        qs.append("How much of each one do you take each time?")
    if any(m.frequency for m in plan):
        qs.append("How many times a day, and when?")
    if any(m.duration for m in plan):
        qs.append("For how long will you take them?")
    qs.append("Is there anything you were told to stop taking or not to start?")
    return [translate(q) for q in qs]


def _ings(m: Mention) -> set[str]:
    return set(m.ingredients) or {m.drug}


def reconcile(plan: list[Mention], answer: str, retracted: list[Mention] | None = None,
              lex: Lexicon | None = None) -> dict:
    lex = lex or load()
    said = [m for m in find_mentions(answer, lex) if m.status not in ("negated", "stopped", "allergy")]
    issues: list[Issue] = []
    confirmed = []
    for p in plan:
        hits = [s for s in said if _ings(s) & _ings(p)]
        if not hits:
            issues.append(Issue("teachback_missing", "high",
                                f"The patient did not mention {p.drug} when saying the plan back", p.drug))
            continue
        h = hits[0]
        problems = []
        if p.dose is not None and h.dose is not None and h.dose != p.dose:
            problems.append(f"dose {h.dose:g} instead of {p.dose:g}")
        if p.frequency and h.frequency and h.frequency != p.frequency:
            problems.append(f"'{h.frequency}' instead of '{p.frequency}'")
        if p.duration and h.duration and h.duration != p.duration:
            problems.append(f"{h.duration} instead of {p.duration}")
        if problems:
            issues.append(Issue("teachback_mismatch", "high",
                                f"For {p.drug} the patient said " + "; ".join(problems) +
                                ". Either the patient misunderstood or the record is wrong.", p.drug, h.text))
        else:
            confirmed.append(p.drug)
    planned = set().union(*(_ings(p) for p in plan)) if plan else set()
    for s in said:
        if _ings(s) & planned:
            continue
        if retracted and any(_ings(s) & _ings(r) for r in retracted):
            issues.append(Issue("teachback_retracted", "high",
                                f"The patient believes they should take {s.drug}, which the doctor decided against",
                                s.drug, s.text))
        else:
            issues.append(Issue("teachback_extra", "medium",
                                f"The patient mentioned {s.drug}, which is not in the plan", s.drug, s.text))
    return {"confirmed": confirmed, "issues": [i.as_dict() for i in issues], "all_clear": not issues}
