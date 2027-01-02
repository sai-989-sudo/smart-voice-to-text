"""Medicines in dictation: one speaker, no [doctor] or [patient] tags."""
import pytest

from safety.extract import record_medicines
from safety.guard import check_conversation


def statuses(text):
    return {m["name"]: m["status"] for m in record_medicines(check_conversation(text)[0])}


def warnings(text, severity=None):
    return sorted(i.code for i in check_conversation(text)[1] if severity in (None, i.severity))


@pytest.mark.parametrize("text, expected", [
    ("Prescribed lisinopril 10 mg.", {"lisinopril": "plan"}),
    ("He was started on Telma 20 and folic acid was added.", {"telma": "plan", "folic acid": "plan"}),
    ("Prescribed naproxen, famotidine and vitamin D3.", {"naproxen": "plan", "famotidine": "plan", "vitamin d3": "plan"}),
    ("She is already taking warfarin and was given cephalexin.", {"warfarin": "current", "cephalexin": "plan"}),
    ("He takes gabapentin at night. Increase gabapentin to 300 mg.", {"gabapentin": "plan"}),
    ("Stopped enalapril and is now on valsartan.", {"enalapril": "stopped", "valsartan": "current"}),
    ("Enalapril was stopped and valsartan was started.", {"enalapril": "stopped", "valsartan": "plan"}),
    ("Changed from enalapril to valsartan.", {"enalapril": "stopped", "valsartan": "plan"}),
    ("Switch enalapril to valsartan 80 mg.", {"enalapril": "stopped", "valsartan": "plan"}),
    ("Do not stop bisoprolol.", {"bisoprolol": "current"}),
    ("She never took fluoxetine.", {"fluoxetine": "negated"}),
    ("Prescribed naproxen, not tramadol.", {"naproxen": "plan", "tramadol": "negated"}),
    ("If the pain returns, take naproxen.", {"naproxen": "hypothetical"}),
    ("It may be viral. We might add doxycycline later.", {"doxycycline": "hypothetical"}),
    ("It may be viral, prescribed naproxen.", {"naproxen": "plan"}),
    ("Her brother takes lithium carbonate. She takes naproxen.", {"lithium carbonate": "family", "naproxen": "current"}),
    ("Brought by her mother, prescribed cephalexin.", {"cephalexin": "plan"}),
    ("Prescribed doxycycline last year.", {"doxycycline": "mentioned"}),
    ("He had a rash after taking cephalexin.", {"cephalexin": "allergy"}),
    ("No allergy to cephalexin.", {"cephalexin": "negated"}),
    ("Cephalexin allergy. Prescribed doxycycline.", {"cephalexin": "allergy", "doxycycline": "plan"}),
    ("Start doxycycline. Strike that, we will wait.", {"doxycycline": "retracted"}),
])
def test_status(text, expected):
    assert statuses(text) == expected


def test_a_medicine_said_twice_is_one_entry():
    text = "Prescribed naproxen 250 mg. Take naproxen after food. She took naproxen last month."
    assert [(m["name"], m["status"], m["dose"]) for m in record_medicines(check_conversation(text)[0])] == [("naproxen", "plan", 250)]


def test_details_and_spoken_name_are_kept():
    m = record_medicines(check_conversation("Prescribed Telma 40 once a day for ten days.")[0])[0]
    assert (m["name"], m["dose"], m["unit"], m["frequency"], m["duration"]) == ("telma", 40, "mg", "once daily", "ten days")
    # "acetaminophen" must not silently become "paracetamol"
    m = record_medicines(check_conversation("Prescribed acetaminophen 500 mg.")[0])[0]
    assert m["name"] == "acetaminophen" and m["contains"] == ["paracetamol"]


def test_increased_dose_records_the_new_dose():
    assert check_conversation("Increase gabapentin from 100 mg to 300 mg.")[0][0].dose == 300


@pytest.mark.parametrize("text, expected", [
    ("Allergic to penicillin. Prescribed cloxacillin.", ["allergy_class_conflict"]),
    ("Allergic to eggs and sulfa. Prescribed Bactrim.", ["allergy_class_conflict", "possible_mishearing"]),
    ("Allergic to penicillin. She already takes cloxacillin.", ["allergy_class_conflict"]),
    ("Not allergic to penicillin. Prescribed cloxacillin.", []),
    ("Her father is allergic to penicillin. Prescribed cloxacillin.", []),
    ("Prescribed Telma 40. He already takes telmisartan 20 mg.", ["duplicate_ingredient"]),
    ("He takes metformin. Prescribed metformin 500 mg.", []),
    ("Prescribed naproxen 250 mg. Prescribed naproxen 500 mg.", ["dose_conflict"]),
    ("Prescribed naproxen 250 mg and cephalexin 500 mg.", []),
    # words that gave no medicine
    ("He is taking med form in.", ["possible_mishearing"]),
    ("She was started on oh mepper zole.", ["possible_mishearing"]),
    ("Give her oh mepper zole 20 mg.", ["possible_mishearing"]),
    ("Allergic to pencil in.", ["possible_mishearing"]),
    ("Prescribed naproxen 250 mg and am low dip in 5 mg.", ["possible_mishearing"]),
    ("He takes no medicines. Prescribed rest and plenty of fluids.", []),
    ("Fasting sugar was 180 mg per dl.", []),
    ("Prescribed naproxen 250 mg, twice a day for 5 days, and asked to return.", []),
])
def test_warnings(text, expected):
    assert warnings(text) == expected


@pytest.mark.parametrize("text", [
    # "prednisolone" was misheard, so "scratch that" must not cancel the amoxicillin and hide its allergy warning
    "Allergic to penicillin. Prescribed amoxicillin 500 mg. Start pregnant alone 10 milligrams. Actually, scratch that.",
    "Allergic to penicillin. Prescribed amoxicillin 500 mg. Start pregnant alone. Actually, scratch that.",
])
def test_taking_back_a_misheard_medicine_does_not_cancel_another(text):
    assert statuses(text)["amoxicillin"] == "plan"
    assert {"allergy_class_conflict", "retraction_unclear"} <= set(warnings(text, "high"))


@pytest.mark.parametrize("text, expected", [
    # what Whisper wrote for "ondansetron": both words are brand names that hardly anyone uses
    ("She was prescribed on dand satron.", ["rare_brand", "rare_brand"]),
    ("She is allergic to satron.", ["possible_mishearing"]),
    ("Prescribed Janumet 50 mg.", []),  # rare in the list, but sold in this strength
    ("Prescribed Zerodol twice a day.", []),
])
def test_rare_brand_needs_a_second_reason(text, expected):
    assert warnings(text) == expected


def test_misheard_word_says_where_it_belongs():
    found = {i.evidence: i.status for i in check_conversation(
        "Allergic to pencil in. Taking med form in. Prescribed on dancer-tron.")[1]}
    assert found == {"pencil in": "allergy", "med form in": "current", "on dancer-tron": "plan"}


def test_sound_alike_needs_a_second_reason():
    # both are sold in these strengths, so a similar name alone is not a warning
    assert "sound_alike" not in warnings("Prescribed hydroxyzine 25 mg.")
    # clonazepam is sold as 2 mg and clonidine is not
    text = "Prescribed clonidine 2 mg."
    found = [i for i in check_conversation(text)[1] if i.code == "sound_alike"]
    assert found and found[0].severity == "high" and "clonazepam" in found[0].message


# ---- found by the safety review ----

def high(text):
    return warnings(text, "high")


@pytest.mark.parametrize("said", [
    "Penicillin gives her a rash.", "Penicillin causes anaphylaxis.", "Known allergy: penicillin.",
    "Drug allergies include penicillin and ibuprofen.", "No known allergies except penicillin.",
    "Reacts badly to penicillin.", "Avoid penicillin because of an allergy.", "She cannot tolerate penicillin.",
    "She broke out in hives when she took penicillin.", "She has a penicillin and sulfa allergy.",
    "Mother says the child is allergic to penicillin.",
])
def test_every_way_of_stating_an_allergy_raises_the_conflict(said):
    text = said + " Prescribed cloxacillin 500 mg."
    assert statuses(text)["penicillin"] == "allergy" and "allergy_class_conflict" in high(text)


@pytest.mark.parametrize("text", [
    "No known drug allergies, takes metformin. Prescribed cloxacillin 500 mg.",
    "He takes cetirizine for allergies.", "Allergic rhinitis, prescribed cetirizine 10 mg.",
    "Fever and rash since Monday. He takes metformin.",
])
def test_allergy_words_that_are_not_about_the_medicine(text):
    assert "allergy" not in statuses(text).values() and high(text) == []


@pytest.mark.parametrize("said, frequency", [
    ("twice daily", "twice daily"), ("three times daily", "three times daily"), ("four times daily", "four times daily"),
    ("once daily", "once daily"), ("daily", "once daily"), ("2 times a day", "twice daily"),
    ("weekly, not daily", "weekly"), ("every other day", "every other day"),
])
def test_frequency(said, frequency):
    m = record_medicines(check_conversation(f"Prescribed methotrexate 10 mg {said}.")[0])[0]
    assert m["frequency"] == frequency


@pytest.mark.parametrize("text", [
    # taken back
    "Prescribed naproxen 250 mg. Actually no, cancel it.", "Prescribed naproxen 250 mg. On second thought, do not give it.",
    "Start naproxen 250 mg. No, forget that.", "Start naproxen 250 mg and doxycycline 100 mg. Scratch both of those.",
    "Start naproxen 250 mg and doxycycline 100 mg. Scratch that.", "Prescribed naproxen 250 mg by mistake, please delete it.",
    "We discussed starting naproxen but decided against it.", "Continue naproxen 250 mg. Stop it after one week.",
    # another medicine instead
    "Prescribed naproxen 250 mg, no sorry, doxycycline 100 mg.", "Prescribed naproxen 250 mg, make that doxycycline 100 mg.",
    "Start naproxen 250 mg. Sorry, I meant doxycycline 100 mg.",
    # another dose
    "Prescribed naproxen 250 mg. Correction, 500 mg.", "Prescribed naproxen 250 mg twice daily. Make that 500 mg.",
    "Prescribed naproxen 500 mg for 5 days, then 250 mg for 5 days.", "Prescribed naproxen 250 or 500 mg.",
])
def test_an_unsettled_change_is_asked_about(text):
    names = {n for i in check_conversation(text)[1] if i.severity == "high" for n in i.names or []}
    active = {n for n, s in statuses(text).items() if s in ("plan", "current")}
    assert "naproxen" in names or "naproxen" not in active


@pytest.mark.parametrize("text", [
    "Prescribed naproxen 250 mg. No fever today.", "Prescribed naproxen 250 mg. No, he has no allergies.",
    "Prescribed naproxen 250 mg. Actually his knee looks better.", "Prescribed naproxen 250, sorry, 500 mg.",
    "Start naproxen 250 mg. Cancel that. Prescribed doxycycline 100 mg.", "Reduce prednisolone from 20 mg to 10 mg.",
    "Prescribed naproxen 250 mg to take if needed.",
])
def test_no_question_when_nothing_is_unclear(text):
    assert high(text) == []


@pytest.mark.parametrize("text, expected", [
    ("Under no circumstances give naproxen.", "negated"), ("She refused naproxen.", "negated"),
    ("Naproxen is contraindicated.", "negated"), ("Naproxen has now been stopped.", "stopped"),
    ("Naproxen should be stopped.", "stopped"), ("Naproxen and doxycycline were stopped.", "stopped"),
    ("Start naproxen if the pain stays bad.", "hypothetical"), ("Her mother is a diabetic on naproxen.", "family"),
])
def test_medicine_that_is_not_prescribed(text, expected):
    assert statuses(text)["naproxen"] == expected


def test_number_of_tablets_does_not_replace_the_strength():
    ms = record_medicines(check_conversation("Prescribed one tablet of Ecosprin 75 and two tablets of Glycomet 500.")[0])
    assert [(m["name"], m["dose"], m["unit"]) for m in ms] == [("ecosprin", 75, "mg"), ("glycomet", 500, "mg")]


@pytest.mark.parametrize("text", ["Prescribed warfarin 50 mg once a day.", "Prescribed digoxin 2.5 mg once a day.",
                                  "Prescribed levothyroxine 50 mg.", "Prescribed amoxicillin 5000 mg."])
def test_tenfold_dose_must_be_answered(text):
    assert "unusual_strength" in high(text) or "sound_alike" in high(text)


def test_medicines_typed_by_the_person_are_checked_too():
    from safety.guard import check_medicines
    row = lambda name, status: {"name": name, "status": status}
    codes = lambda *rows: [(i.code, i.names) for i in check_medicines(list(rows))]
    assert codes(row("Penicillin", "allergy"), row("Mox 500", "plan"), row("amoxicillin", "plan"))[0][0].startswith("allergy")
    assert codes(row("sulfa", "allergy"), row("bactrim", "plan")) == [("allergy_class_conflict", ["bactrim"])]
    assert codes(row("telma", "plan"), row("telmisartan", "current")) == [("duplicate_ingredient", ["telma", "telmisartan"])]
    assert codes(row("penicillin", "allergy"), row("naproxen", "plan"), row("peanuts", "allergy")) == []
    typed = check_medicines([row("penicillin", "allergy"), row("amoxicillin", "plan")])[0]
    assert typed.evidence and typed.evidence in typed.message


# ---- found by the second safety review ----

@pytest.mark.parametrize("text, expected", [
    ("If the culture is positive, naproxen 500 mg should be given twice a day.", "hypothetical"),
    ("Naproxen may need to be started after the scan.", "hypothetical"),
    ("Naproxen might have to be added later.", "hypothetical"),
    ("We talked about starting naproxen at the next visit.", "hypothetical"),
    ("Consider starting naproxen.", "hypothetical"),
    ("Naproxen 500 mg was given to her mother.", "family"),
    ("His dad takes naproxen 250 mg daily.", "family"),
    ("Her mum is allergic to naproxen.", "family"),
    ("Naproxen 500 mg was prescribed last month by another doctor.", "mentioned"),
    ("She declined to start naproxen.", "negated"),
    ("There is no need to start naproxen now.", "negated"),
    ("Advised against taking naproxen.", "negated"),
    ("He has a stomach ulcer. Avoid taking naproxen.", "negated"),
    ("Avoid giving naproxen because of her stomach ulcer.", "negated"),
    ("Continue all her tablets except naproxen.", "negated"),
    ("Naproxen should be given twice a day.", "plan"),
    ("Avoid aspirin and start naproxen 250 mg.", "plan"),
    ("Allergic to dust, takes naproxen 250 mg.", "current"),
    ("Leg swelling after standing all day, takes naproxen 250 mg daily.", "current"),
    ("Takes naproxen 250 mg daily for skin allergy.", "current"),
])
def test_status_from_the_second_review(text, expected):
    assert statuses(text)["naproxen"] == expected


@pytest.mark.parametrize("said", ["Penicillin makes her throat swell.", "No allergies except penicillin.",
                                  "She came out in a rash last time she had penicillin.",
                                  "She gets hives when taking penicillin."])
def test_more_ways_of_stating_an_allergy(said):
    text = said + " Prescribed cloxacillin 500 mg."
    assert statuses(text)["penicillin"] == "allergy" and "allergy_class_conflict" in high(text)


@pytest.mark.parametrize("text, dose, frequency", [
    ("Epileptic on levetiracetam 500 mg twice daily. Continue levetiracetam.", 500, "twice daily"),
    ("Takes levetiracetam 500 mg twice daily. Increase levetiracetam.", None, None),
    ("Start levetiracetam 500 mg twice weekly.", 500, "twice weekly"),
    ("Start levetiracetam 500 mg three times a week.", 500, "three times weekly"),
])
def test_details_that_were_lost(text, dose, frequency):
    m = record_medicines(check_conversation(text)[0])[0]
    assert (m["dose"], m["frequency"]) == (dose, frequency)


@pytest.mark.parametrize("text", ["Start prednisolone 40 mg for 5 days then 20 mg from Monday.",
                                  "Reduce prednisolone by 5 mg every week."])
def test_dose_that_needs_a_look(text):
    assert "dose_conflict" in high(text)


@pytest.mark.parametrize("text", [
    "Prescribed naproxen 250 mg after food. Do not take it on an empty stomach.",
    "Prescribed naproxen 250 mg twice daily for five days. Remove the stitches after seven days.",
    "Started sertraline 50 mg in the morning. Stop it and call us if a rash appears.",
    "Start atorvastatin 20 mg at night because LDL is 160 mg per dl.",
    "Take paracetamol 500 mg every six hours as needed, maximum 3 g a day.",
    "Start ferrous sulphate 200 mg once daily.",
])
def test_ordinary_instructions_raise_no_question(text):
    assert high(text) == []


def test_typed_allergy_with_the_word_allergy():
    from safety.guard import check_medicines
    rows = [{"name": "Penicillin allergy", "status": "allergy"}, {"name": "amoxicillin", "status": "plan"}]
    assert [i.code for i in check_medicines(rows)] == ["allergy_class_conflict"]


@pytest.mark.parametrize("text", ["Prescribed naproxen 250 mg. Check blood pressure and blood sugar next week.",
                                  "He has a migraine and heartburn. Prescribed naproxen 250 mg."])
def test_everyday_words_are_not_asked_about_as_medicines(text):
    from nlp_pipeline import analyse
    assert [c for c in analyse(text)[1] if c["severity"] == "high"] == []


@pytest.mark.parametrize("text, expected", [
    ("Hold naproxen before the scan. Restart naproxen 500 mg after two days.", "plan"),
    ("Hold naproxen for now. Resume naproxen on Monday.", "plan"),
    ("Do not restart naproxen until the surgeon has seen him.", "negated"),
    ("Start naproxen 250 mg at night, stop it slowly if it makes him sleepy.", "plan"),
    ("Take naproxen 250 mg after food, do not take it on an empty stomach.", "plan"),
])
def test_restarting(text, expected):
    assert statuses(text)["naproxen"] == expected


@pytest.mark.parametrize("text", ["Naproxen 250 mg was prescribed by her old doctor and she stopped it herself.",
                                  "Prescribed naproxen 250 mg at night. Rather doxycycline 100 mg at night."])
def test_more_unsettled_changes(text):
    assert "change_unclear" in high(text)


# ---- a dose said without its unit ----

@pytest.mark.parametrize("text, dose, unit", [
    ("Prescribed Calpol 500 for fever.", 500, "mg"), ("Prescribed Crocin 650.", 650, "mg"),
    ("Prescribed paracetamol 1000 twice daily.", 1000, "mg"), ("Start methotrexate 2.5 weekly.", 2.5, "mg"),
    ("Takes metformin 850 twice daily.", 850, "mg"), ("Start ramipril 5 daily.", 5, "mg"),
    ("Start levothyroxine 75 daily.", 75, "mcg"), ("Prescribed metformin 850, 1 tablet twice daily.", 850, "mg"),
    ("Increase amlodipine to 10 daily.", 10, "mg"), ("Increase amlodipine from 5 to 10.", 10, "mg"),
])
def test_dose_without_a_unit(text, dose, unit):
    m = record_medicines(check_conversation(text)[0])[0]
    assert (m["dose"], m["unit"]) == (dose, unit) and high(text) == []


@pytest.mark.parametrize("text, dose", [
    ("Start insulin 10 at night.", 10), ("Prescribed paracetamol 4 for fever.", 4), ("Prescribed Calpol 5000.", 5000),
    ("Prescribed naproxen 250 or 500.", 250),
])
def test_number_that_fits_no_strength_is_asked_about(text, dose):
    m = record_medicines(check_conversation(text)[0])[0]
    assert (m["dose"], m["unit"]) == (dose, None) and "dose_unit_missing" in high(text)


@pytest.mark.parametrize("text", [
    "Prescribed Calpol 5 days.", "Give amoxicillin 3 times a day.", "Takes metformin 2 years now.",
    "Takes metformin, 54 years old.", "Prescribed naproxen 2 weeks ago.", "Started ramipril 3 months back.",
    "Apply hydrocortisone 1 percent twice daily.", "Takes aspirin 6 hourly.",
])
def test_number_that_is_not_a_dose(text):
    assert record_medicines(check_conversation(text)[0])[0]["dose"] is None and "dose_unit_missing" not in high(text)


# ---- found by playing computer voices through the app ----

@pytest.mark.parametrize("text", [  # "allergic" misheard: nothing says why the medicine was named
    "He is a legic to penicillin. Prescribed amoxicillin 500 mg twice daily.",
    "She is a lurgic to aspirin. Prescribed naproxen 250 mg twice daily.",
])
def test_medicine_named_without_a_reason_is_asked_about(text):
    assert "status_unclear" in high(text)


@pytest.mark.parametrize("text", [
    "Takes naproxen 250 mg. Naproxen helps his knee.",  # the first sentence settles it
    "Allergic to penicillin. Prescribed doxycycline 100 mg.",
])
def test_medicine_with_a_reason_is_not_asked_about(text):
    assert "status_unclear" not in high(text)


def test_whisper_writes_once_daily_as_a_slash():
    assert high("Start ramiprol ess 5 mg/1 daily.") and high("Start zorbital ex 20 mg/3 times a day.")
    assert high("Her haemoglobin is 11 mg/dl.") == []


@pytest.mark.parametrize("text, dose, unit", [
    ("Prescribed naproxen in 250mg twice daily.", 250, "mg"), ("Start levothyroxine at 75mcg daily.", 75, "mcg"),
])
def test_dose_joined_to_its_unit(text, dose, unit):
    m = record_medicines(check_conversation(text)[0])[0]
    assert (m["dose"], m["unit"]) == (dose, unit)


@pytest.mark.parametrize("text, lost", [
    ("He takes a lizard pro in 10 mg at night prescribed naproxen 250 mg twice daily.", "lizard pro"),  # no comma between them
    ("Start pratniss alone 5 mg/s daily.", "pratniss alone"),
])
def test_misheard_medicine_beside_a_known_one_is_asked_about(text, lost):
    _, issues = check_conversation(text)
    assert any(lost in (i.evidence or "") for i in issues if i.severity == "high")


def test_verb_joined_to_a_medicine():
    from nlp_pipeline import analyse
    record = analyse("He has a cough. Start-naproxen 250 mg twice daily.")[0]
    assert [(m["name"], m["status"], m["dose"]) for m in record["medications"]] == [("naproxen", "plan", 250)]


@pytest.mark.parametrize("text", [  # the words before the dose look ordinary, or are joined to it
    "He has a cough, start pill set and 40 mg once daily.", "She takes the started 15 mg once daily.",
    "He has a rash. Prescribed to nappro-sin250 mg twice daily.",
])
def test_dose_without_a_medicine_is_asked_about(text):
    assert "possible_mishearing" in high(text)


@pytest.mark.parametrize("text", [
    "Prescribed naproxen 250 mg and 500 mg at night.", "Prescribed azithromycin 250 mg. Sorry, 500 mg once daily.",
])
def test_dose_of_a_known_medicine_is_not_called_missing(text):
    assert "possible_mishearing" not in high(text)


@pytest.mark.parametrize("text, dose, unit", [  # how people say a strength, and how the speech model writes it
    ("Prescribed paracetamol hundred mg daily.", 100, "mg"), ("Start metformin eight fifty mg twice daily.", 850, "mg"),
    ("Takes Dolo six fifty.", 650, "mg"), ("Start metformin five hundred twice daily.", 500, "mg"),
    ("Start gabapentin three hundred mg at night.", 300, "mg"), ("Prescribed naproxen two fifty mg.", 250, "mg"),
])
def test_strength_said_in_words(text, dose, unit):
    m = record_medicines(check_conversation(text)[0])[0]
    assert (m["dose"], m["unit"]) == (dose, unit) and high(text) == []


@pytest.mark.parametrize("text", ["Takes metformin three times a day.", "Takes metformin two years now.",
                                  "Give amoxicillin for five days.", "Takes aspirin six hourly."])
def test_number_word_that_is_not_a_dose(text):
    assert record_medicines(check_conversation(text)[0])[0]["dose"] is None and "dose_unit_missing" not in high(text)


@pytest.mark.parametrize("text, dose", [
    ("Take two 50 mg tablets of metoprolol daily.", 50), ("Take 2 50 mg tablets of metoprolol daily.", 50),
    ("Start metoprolol two 50 mg tablets daily.", 50), ("Start metoprolol 2 50 mg tablets daily.", 50),
])
def test_count_before_a_strength(text, dose):  # was recorded as 2 mg, or as 2 tablets, without a question
    m = record_medicines(check_conversation(text)[0])[0]
    assert (m["dose"], m["unit"]) == (dose, "mg") and "dose_unclear" in high(text)


def test_strength_before_tablets_of():
    m = record_medicines(check_conversation("Take 50 mg tablets of metoprolol daily.")[0])[0]
    assert (m["dose"], m["unit"]) == (50, "mg") and high("Take 50 mg tablets of metoprolol daily.") == []


@pytest.mark.parametrize("text", ["Take two fifty mg tablets of metoprolol daily.", "Start metoprolol one fifty mg tablet daily."])
def test_count_or_strength_is_asked(text):  # two tablets of 50 mg, or 250 mg?
    assert "dose_unclear" in high(text)


@pytest.mark.parametrize("text, want", [  # the speech model often writes one long sentence with commas
    ("Start Augmentin 625 twice a day, no, scratch that, prescribed azithromycin 500 mg once a day.",
     {"augmentin": "retracted", "azithromycin": "plan"}),
    ("Prescribed tramadol 50 mg, no, cancel that, prescribed paracetamol 500 mg.", {"tramadol": "retracted", "paracetamol": "plan"}),
    ("Start atorvastatin 20 mg, hold off on that, give rosuvastatin 10 mg.", {"atorvastatin": "retracted", "rosuvastatin": "plan"}),
    ("Start atorvastatin 20 mg and ramipril 5 mg. Cancel that ramipril.", {"atorvastatin": "plan", "ramipril": "retracted"}),
    ("Start Augmentin 625 twice a day, no, scratch that, azithromycin 500 mg once a day.",
     {"augmentin": "retracted", "azithromycin": "plan"}),
    ("Start Augmentin 625 twice a day, no, scratch that, switch to azithromycin 500 mg.",
     {"augmentin": "retracted", "azithromycin": "plan"}),
    ("Start atorvastatin 20 mg, never mind the ramipril.", {"atorvastatin": "plan", "ramipril": "retracted"}),
    ("Let's not start atorvastatin.", {"atorvastatin": "retracted"}),
])
def test_taking_back_in_one_breath(text, want):
    from safety import analyse_visit
    assert {m["drug"].rstrip("0123456789. "): m["status"] for m in analyse_visit(text)["medications"]} == want


@pytest.mark.parametrize("text, asked", [
    ("Prescribed ibuprofen for 100 mg three times a day.", True),  # "four hundred"
    ("Prescribed azithromycin to 150 mg once a day.", True),  # "two fifty"
    ("Increase metformin to 1000 mg twice a day.", False),
    ("Prescribed ibuprofen for 5 days.", False),
    ("Prescribed ibuprofen 400 mg for pain.", False),
])
def test_a_number_that_sounds_like_for_or_to(text, asked):
    assert ("dose_unclear" in {i.code for i in check_conversation(text)[1]}) == asked


def test_call_off_takes_a_medicine_back():
    mentions, _ = check_conversation("Start Telma 40 mg once daily. Actually, call off on that.")
    assert [m.status for m in mentions] == ["retracted"]


def test_a_rare_brand_is_asked_about_whatever_its_status():
    """In ordinary talk the speech model can hear a brand that nobody said."""
    for text in ("He took some Hypercon yesterday.", "He might take a Nipin for the pain."):
        mentions, issues = check_conversation(text)
        assert mentions and "rare_brand" in {i.code for i in issues}, text
