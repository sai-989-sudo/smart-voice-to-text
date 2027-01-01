"""The speech scores are only worth publishing if the scoring itself is right."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parents[1] / "evaluation"))
from evaluate_audio import word_errors  # noqa: E402
from evaluate_visits import mishearings, spoken  # noqa: E402
from volunteers import CASES, mistakes, result  # noqa: E402


def test_words_and_mishearings():
    said, heard = spoken("Um, my tummy aches a lot."), spoken("My tommy aches lot")
    assert word_errors(said, heard) == 2  # one changed, one missing
    assert spoken("OK, gonna rest") == spoken("Okay, going to rest")
    assert list(mishearings(said, heard)) == [("tummy", "tommy")]


@pytest.mark.parametrize("case", CASES, ids=lambda c: c["id"])
def test_volunteer_case_is_right_when_typed(case):
    assert mistakes(case, case["text"]) == []


def test_wrong_records_are_told_apart():
    case = next(c for c in CASES if c["id"] == "allergy-3")
    assert result(case, case["text"])[0] == "right"
    assert result(case, "Allergic to ibuprofen. Prescribed water after food.")[0] == "silent"
    case = next(c for c in CASES if c["id"] == "uti-woman")
    assert result(case, case["text"].replace("Farzana", "Farhana"))[0] == "name"
