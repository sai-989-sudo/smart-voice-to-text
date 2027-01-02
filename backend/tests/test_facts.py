import json
import sqlite3

import pytest

from app import app
from safety.facts import DATA, NEEDED, choose, lookup, sections_of


def label(date, substance, number="ANDA1", **parts):
    return {"effective_time": date, "openfda": {"substance_name": substance, "application_number": [number]},
            "indications_and_usage": ["Used for high blood pressure"], "contraindications": ["Do not give in pregnancy"], **parts}


def test_every_card_has_a_source_a_date_and_the_needed_parts():
    rows = sqlite3.connect(DATA).execute("SELECT name, route, date, url, sections FROM facts").fetchall()
    assert len(rows) > 150
    for name, route, date, url, sections in rows:
        assert route and len(date) == 10 and url.startswith("https://dailymed.nlm.nih.gov/"), name
        assert NEEDED <= set(json.loads(sections)), name


@pytest.mark.parametrize("name, dose, unsure, ingredients", [
    ("amoxycillin", "", False, ["amoxicillin"]),
    ("Combiflam", "", False, ["ibuprofen", "paracetamol"]),
    ("Dolo", "650", False, ["paracetamol"]),
    ("crocin", "", True, ["caffeine", "paracetamol"]),
    ("notamedicine", "", False, []),
])
def test_a_name_gives_its_ingredients(name, dose, unsure, ingredients):
    found = lookup(name, dose)
    assert (found["unsure"], [i["name"] for i in found["ingredients"]]) == (unsure, ingredients)


def test_a_brand_whose_list_was_cut_says_so():
    telma = lookup("telma")
    assert telma["unsure"] and telma["incomplete"]


def test_us_name_and_missing_facts_are_told():
    assert lookup("paracetamol")["ingredients"][0]["facts"]["us_name"] == "acetaminophen"
    assert lookup("nimesulide")["ingredients"] == [{"name": "nimesulide", "facts": None}]


def test_the_newest_approved_label_with_only_this_ingredient_is_chosen():
    right = label("20250101", ["TELMISARTAN"])
    others = [
        label("20240101", ["TELMISARTAN"]),
        label("20260101", ["TELMISARTAN", "AMLODIPINE BESYLATE"]),
        label("20260102", ["TELMISARTAN"], number="unapproved homeopathic"),
        label("20260103", ["TELMISARTAN"], contraindications=["4 NONE"]),  # only a heading
        label("20260104", ["AMLODIPINE BESYLATE"]),
        label("20260105", ["TELMISARTAN SOMETHING"]),  # an unknown word may be another substance
    ]
    assert choose([*others, right], "telmisartan") is right
    assert choose(others[1:], "telmisartan") is None
    assert choose([label("20250101", ["ATORVASTATIN CALCIUM"])], "calcium") is None


def test_a_part_that_is_only_a_heading_is_missing():
    assert "Warnings" not in sections_of({"warnings": ["WARNING ."]})
    assert sections_of({"warnings_and_cautions": ["Warnings"], "warnings": ["Liver damage may occur"]}) == {"Warnings": "Liver damage may occur"}


def test_the_address():
    client = app.test_client()
    assert client.get("/facts").status_code == 400
    assert client.get("/facts?name=metformin").json["ingredients"][0]["facts"]["sections"]["Serious warning"]
