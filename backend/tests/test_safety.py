"""Regression tests for the safety layer. Each test is one behaviour a reviewer can read."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from safety import analyse_visit, is_negated  # noqa: E402
from safety.extract import active_plan, find_mentions  # noqa: E402
from safety.guard import audit_note, check_conversation, sound_alikes  # noqa: E402
from safety.lexicon import load  # noqa: E402
from safety.teachback import reconcile  # noqa: E402


def status(text, drug):
    return [m.status for m in find_mentions(text) if m.drug == drug]


def codes(issues):
    return {i.code for i in issues}


# ---- lexicon ----

@pytest.mark.parametrize("name,ingredient", [("dolo 650", "paracetamol"), ("pan d", "pantoprazole"),
                                             ("augmentin", "amoxicillin"), ("albuterol", "salbutamol"),
                                             ("tylenol", "paracetamol"), ("advils", "ibuprofen")])
def test_lexicon_maps_brands_and_spellings(name, ingredient):
    assert ingredient in load().ingredients(name)


@pytest.mark.parametrize("word", ["gastric", "reflux", "edema", "gon", "i don", "abdo"])
def test_lexicon_ignores_words_that_are_not_drugs(word):
    assert not find_mentions(f"[doctor] {word} pain since monday")


# ---- context ----

def test_retraction_with_pronoun():
    t = "[doctor] let's start you on metformin 500 mg twice a day . [doctor] actually , let's hold off on that ."
    assert status(t, "metformin") == ["retracted"]


def test_retraction_by_replacement():
    t = "[doctor] i'll give you amoxicillin . [doctor] actually , let's do azithromycin 500 mg once a day instead ."
    assert status(t, "amoxicillin") == ["retracted"] and status(t, "azithromycin") == ["plan"]


def test_instead_of_the():
    t = "[doctor] i'm going to prescribe meloxicam instead of the ibuprofen"
    assert status(t, "ibuprofen") == ["retracted"] and status(t, "meloxicam") == ["plan"]


@pytest.mark.parametrize("t", [
    "[doctor] continue lisinopril 20 mg daily . [patient] okay . [doctor] actually your pressure looks great .",
    "[doctor] take ibuprofen 600 mg with food and hold off on doing any pottery for two weeks",
])
def test_no_false_retraction(t):
    assert "retracted" not in {m.status for m in find_mentions(t)}


def test_dose_self_correction():
    m = find_mentions("[doctor] lisinopril 10 , no , 20 milligrams once a day .")[0]
    assert (m.dose, m.corrected_from) == (20, 10)
    m = find_mentions("[doctor] take dolo 650 , sorry , 500 mg three times a day .")[0]
    assert (m.dose, m.corrected_from) == (500, 650)


@pytest.mark.parametrize("phrase,dose", [("eighty one milligrams", 81), ("three hundred twenty five milligrams", 325),
                                         ("zero point four milligrams", 0.4), ("a thousand milligrams", 1000),
                                         ("six hundred six hundred milligrams", 600), ("1,000 mg", 1000)])
def test_spoken_numbers(phrase, dose):
    assert find_mentions(f"[doctor] take aspirin {phrase} daily")[0].dose == pytest.approx(dose)


def test_dose_before_drug():
    assert find_mentions("[doctor] we have you on five hundred milligrams of metformin twice a day")[0].dose == 500


@pytest.mark.parametrize("t,drug,expected", [
    ("[patient] i'm allergic to penicillin .", "penicillin", "allergy"),
    ("[doctor] no aspirin for now .", "aspirin", "negated"),
    ("[doctor] please stop the atorvastatin .", "atorvastatin", "stopped"),
    ("[doctor] i would avoid the dexamethasone .", "dexamethasone", "stopped"),
    ("[doctor] if the pain gets worse you could take tramadol .", "tramadol", "hypothetical"),
    ("[doctor] do you take any nonsteroidals like advil or motrin or aleve", "aleve", "mentioned"),
    ("[patient] i take lisinopril 20 mg daily .", "lisinopril", "current"),
])
def test_status_in_context(t, drug, expected):
    assert status(t, drug) == [expected]


def test_symptom_negation():
    t = "patient denies fever and has a cough"
    assert is_negated(t, t.index("fever")) and not is_negated(t, t.index("cough"))


# ---- safety checks ----

def test_allergy_class_conflict():
    _, issues = check_conversation("[patient] i'm allergic to penicillin . [doctor] i'll give you augmentin 625 twice a day .")
    assert "allergy_class_conflict" in codes(issues)


def test_possible_mishearing():
    _, issues = check_conversation("[doctor] continue metforman 500 mg twice a day .")
    assert any(i.code == "possible_mishearing" and i.drug == "metformin" for i in issues)


def test_known_sound_alike_pair():
    assert "hydralazine" in [c for c, _ in sound_alikes("hydroxyzine", load())]


# ---- note auditor ----

VISIT = ("[patient] i'm allergic to penicillin . [doctor] take dolo 650 , sorry , 500 mg three times a day . "
         "[doctor] let's start metformin . [doctor] actually , let's hold off on that .")


def test_audit_catches_the_three_core_errors():
    note = "Plan: Metformin 500 mg daily. Paracetamol 650 mg TID. Atorvastatin 20 mg nightly."
    found = codes(audit_note(VISIT, note))
    assert {"contradicts_conversation", "pre_correction_dose", "unsupported_drug"} <= found


def test_audit_clean_note_has_no_findings():
    assert not audit_note(VISIT, "Allergies: penicillin. Plan: Paracetamol 500 mg three times daily.")


def test_remote_exam_guard():
    note = "Plan: Paracetamol 500 mg TID. Exam: lungs clear to auscultation."
    assert "exam_in_remote_visit" in codes(audit_note(VISIT, note, remote=True))
    assert "exam_in_remote_visit" not in codes(audit_note(VISIT, note, remote=False))


# ---- teach-back ----

def test_teachback_mismatch_and_retracted_belief():
    ms = find_mentions("[doctor] let's start metformin . [doctor] actually , let's hold off on that . "
                       "[doctor] take azithromycin 500 mg once a day for 3 days .")
    plan = [m for m in active_plan(ms) if m.status == "plan"]
    retracted = [m for m in ms if m.status == "retracted"]
    out = reconcile(plan, "azithromycin 500 twice a day for 3 days and the metformin", retracted)
    assert {i["code"] for i in out["issues"]} == {"teachback_mismatch", "teachback_retracted"}
    assert reconcile(plan, "azithromycin 500 mg once a day for 3 days", retracted)["all_clear"]


def test_analyse_visit_shape():
    out = analyse_visit(VISIT)
    assert set(out) == {"medications", "plan", "review", "teach_back_questions"}
