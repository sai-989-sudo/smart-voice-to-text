import pytest

from drug_names import correct_medicines


@pytest.mark.parametrize("heard, medicine", [
    ("azifromycin", "azithromycin"), ("matformin", "metformin"), ("paris etymol", "paracetamol"),
])
def test_misheard_names_are_fixed_and_reported(heard, medicine):
    text, corrections = correct_medicines(f"He takes {heard} daily.")
    assert text == f"He takes {medicine} daily."
    assert corrections == [{"heard": heard, "recorded_as": medicine}]


@pytest.mark.parametrize("text", [
    "He is certain the pain began on Monday.",
    "She takes citalopram and duloxetine.",  # close to other drugs, but correct
    "Start prednisolone 20 mg.",             # a real medicine, though close to prednisone
    "Takes prednisolone tablets daily.",
    "Prescribed colchicine for gout.",       # unknown to the list: leave it alone
])
def test_other_words_are_left_alone(text):
    assert correct_medicines(text) == (text, [])


@pytest.mark.parametrize("heard, medicine", [
    ("Glycomate 500 mg", "glycomet"), ("start Thyronome 50 mcg", "thyronorm"), ("Ibujesic", "ibugesic"),
])
def test_close_medicines_are_suggested(heard, medicine):
    from drug_names import close_medicines
    assert medicine in close_medicines(heard)


def test_suggestions_reach_the_person_and_the_record_is_untouched():
    from nlp_pipeline import analyse
    record, checks = analyse("He has diabetes. Prescribed Glycomate 500 mg twice daily.")
    assert record["medications"] == []
    assert any("glycomet" in c.get("close", []) for c in checks)


def test_repair_keeps_the_verb():  # "Stop amylodipine" once became "amlodipine", which is the opposite
    assert correct_medicines("Stop amylodipine 10 mg.")[0].startswith("Stop ")
    assert correct_medicines("Start amylodipine 10 mg.")[0].startswith("Start ")
