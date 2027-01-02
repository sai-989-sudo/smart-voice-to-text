import pytest
from missing import allergy_check, not_mentioned
from nlp_pipeline import analyse


def asked(text):
    record = analyse(text)[0]
    return {q["topic"] for q in not_mentioned(text, record)}, bool((allergy_check(text, record) or {}).get("severity") == "high")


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
    ("No fever.", True), ("She has no known allergies.", False),
    ("No allergy to penicillin.", True), ("He is not allergic to any antibiotics.", True), ("No known allergies except penicillin.", False),
    ("His mother has no known allergies.", True), ("Any allergies? Yes.", True), ("His mother is allergic to penicillin.", True),
])
def test_allergies_are_asked_unless_the_patient_has_an_answer(text, allergy):
    assert asked(text)[1] == allergy


@pytest.mark.parametrize("text, topic", [
    ("Ravi is a 30-year-old male with fever. Prescribed paracetamol 500 mg for five days.", "Since when"),
    ("Ravi is a 30-year-old male with fever. His blood pressure today is 130 over 80.", "Since when"),
    ("Ravi is a 6-year-old male with weight loss. Prescribed paracetamol 250 mg.", "Weight"),
    ("Ravi is a 6-year-old male. His mother says he has a fever.", "Family history"),
    ("Ravi is a 30-year-old male with fever. Prescribed two tablets of paracetamol 500 mg.", "Medicines now"),
    ("Ravi is a 30-year-old male with fever for the past 3 days.", "In the past"),
    ("Ravi is a 30-year-old male. He drinks a lot of water.", "Tobacco and alcohol"),
])
def test_ordinary_words_do_not_switch_a_question_off(text, topic):
    assert topic in asked(text)[0]


def test_time_before_a_prescription_is_about_the_symptom():
    assert "Since when" not in asked("Ravi is a 30-year-old male with fever for 3 days, prescribed paracetamol 500 mg for five days.")[0]
