import pytest
from missing import allergy_check, not_mentioned
from nlp_pipeline import analyse


def asked(text):
    record = analyse(text)[0]
    return {q["topic"] for q in not_mentioned(text, record)}, bool(allergy_check(text, record))


def test_a_short_case_is_asked_about_what_was_left_out():
    topics, allergy = asked("Sara Khan is a 30-year-old female with fever. Prescribed paracetamol 500 mg.")
    assert topics == {"Since when", "Medicines now", "In the past", "Family history", "Pregnancy", "Tobacco and alcohol"}
    assert allergy


def test_a_complete_case_is_not():
    assert asked(
        "Sara Khan is a 30-year-old female with fever for three days. She takes metformin 500 mg. Past history of asthma. "
        "Her mother has diabetes. She is not pregnant. She does not smoke. She has no known drug allergies. "
        "Prescribed paracetamol 500 mg.") == (set(), False)


def test_a_child_needs_a_weight():
    topics, _ = asked("Ravi Kumar is a 4-year-old male with fever. Prescribed paracetamol 250 mg.")
    assert "Weight" in topics and not topics & {"Pregnancy", "Tobacco and alcohol"}


@pytest.mark.parametrize("text, allergy", [
    ("John is allergic to penicillin.", False), ("NKDA.", False), ("He is not allergic to anything.", False),
    ("No fever.", True), ("His mother is allergic to penicillin.", True),
])
def test_allergies_are_asked_unless_the_patient_has_an_answer(text, allergy):
    assert asked(text)[1] == allergy
