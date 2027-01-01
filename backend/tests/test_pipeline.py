import pytest

from nlp_pipeline import analyse, extract_insights


def test_full_record():
    r = extract_insights(
        "Patient John Smith is a 45 year old male with fever and dry cough. "
        "He takes metformin. He was prescribed paracetamol and azithromycin."
    )
    assert (r["name"], r["age"], r["gender"]) == ("John Smith", 45, "male")
    assert r["symptoms"] == ["fever", "cough"]
    assert r["prescribed_medications"] == ["paracetamol", "azithromycin"]
    assert r["other_medications"] == ["metformin"]


@pytest.mark.parametrize("text, present, denied", [
    ("She denies fever and chills.", [], ["fever", "chills"]),
    ("No fever but has a cough.", ["cough"], ["fever"]),
    ("No chest pain. She has nausea.", ["nausea"], ["chest pain"]),
])
def test_denied_symptoms_are_not_recorded_as_present(text, present, denied):
    r = extract_insights(text)
    assert r["symptoms"] == present and r["denied_symptoms"] == denied


@pytest.mark.parametrize("text, prescribed", [
    ("Prescribed 500 mg of metformin.", ["metformin"]),
    ("She is allergic to penicillin.", []),
    ("He stopped ranitidine last month.", []),
    ("She takes metformin. Started on amoxicillin.", ["amoxicillin"]),
    ("Give him ibuprofen, not aspirin.", ["ibuprofen"]),
])
def test_prescribed_is_separate_from_mentioned(text, prescribed):
    assert extract_insights(text)["prescribed_medications"] == prescribed


@pytest.mark.parametrize("text, age", [
    ("a 60-year-old man", 60), ("seventy two years old", 72), ("aged 52", 52),
    ("he was sick for 3 days", None),
])
def test_age(text, age):
    assert extract_insights(text)["age"] == age


def test_missing_details_stay_empty():
    r = extract_insights("Follow up next week.")
    assert r["name"] is None and r["age"] is None and r["symptoms"] == []


def test_medicine_in_general_talk_is_only_mentioned():
    # a sentence about a disease, not a prescription
    found = extract_insights("Tuberculosis is treated with isoniazid or rifampin.")
    assert {"isoniazid", "rifampin"} & set(found["other_medications"])


@pytest.mark.parametrize("text, words", [
    # what Whisper wrote for "metformin", "azithromycin" and "ondansetron"
    ("He is taking med form in. He was prescribed paracetamol and as a thromising.", ["med form in", "as a thromising"]),
    ("She was prescribed on dancer-tron.", ["on dancer-tron"]),
    ("He was prescribed paracetamol and as a pharmacine.", ["as a pharmacine"]),
    ("He is taking metformin, he was prescribed azithromycin and he has a cough.", []),
])
def test_medicine_that_was_not_recognised_is_reported(text, words):
    assert [c["evidence"] for c in analyse(text)[1] if c["code"] == "possible_mishearing"] == words


def test_patient_name_is_not_a_medicine():
    record, checks = analyse("Patient Suresh Reddy, 41 year old male, has fatigue.")
    assert record["medications"] == [] and checks == []


def test_repaired_name_must_be_checked():
    checks = analyse("Prescribed azithromycin.", [{"heard": "azifromycin", "recorded_as": "azithromycin"}])[1]
    assert [(c["code"], c["severity"], c["evidence"], c["names"]) for c in checks] == [
        ("name_corrected", "high", "azifromycin", ["azithromycin"])]
