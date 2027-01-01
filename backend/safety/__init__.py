"""Med-Voice safety layer: medication extraction in context, safety checks, note audit, teach-back.

    from safety import analyse_visit, audit_note, reconcile

Everything here is rule-based and explainable on purpose: every finding names the words it
rests on. It is a research prototype evaluated on public data, not a clinical device.
"""
from __future__ import annotations

import re

from .extract import NEG_CUES, NEG_PHRASES, active_plan, find_mentions, summarise
from .guard import audit_note, check_conversation, review_queue
from .teachback import make_questions, reconcile

__all__ = ["analyse_visit", "audit_note", "reconcile", "make_questions", "is_negated", "review_queue",
           "find_mentions", "check_conversation"]


def is_negated(text: str, start: int, window: int = 6) -> bool:
    """True if the term starting at `start` is denied: 'denies fever', 'no chest pain', 'without any nausea'."""
    words = re.findall(r"[a-z']+", text[:start].lower().split(".")[-1])[-window:]
    joined = " ".join(words)
    return bool(set(words[-4:]) & NEG_CUES) or any(p in joined for p in NEG_PHRASES)


def analyse_visit(transcript: str) -> dict:
    """Medications with their context, the safety findings, what the doctor must review, teach-back questions."""
    mentions, issues = check_conversation(transcript)
    plan = [m for m in active_plan(mentions) if m.status == "plan"]
    return {
        "medications": summarise(mentions),
        "plan": summarise(plan),
        "review": review_queue(issues),
        "teach_back_questions": make_questions(plan),
    }
