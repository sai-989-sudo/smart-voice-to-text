"""The status of a symptom. These sentences were written while building, so passing them is not a score."""
import pytest

from nlp_pipeline import extract_insights

FIELDS = {"present": "symptoms", "denied": "denied_symptoms", "past": "past_symptoms", "uncertain": "uncertain_symptoms",
          "family": "family_history"}


def statuses(text):
    record = extract_insights(text)
    return {item: status for status, field in FIELDS.items() for item in record[field]}


@pytest.mark.parametrize("text, want", [
    # relatives
    ("Her mother has diabetes. She has a cough.", {"mother: diabetes": "family", "cough": "present"}),
    ("Her mother has diabetes and she has a cough.", {"mother: diabetes": "family", "cough": "present"}),
    ("He has a headache and his father has hypertension.", {"headache": "present", "father: hypertension": "family"}),
    ("Asthma runs in the family.", {"family: asthma": "family"}),
    ("Family history of diabetes and hypertension.", {"family: diabetes": "family", "family: hypertension": "family"}),
    ("No family history of diabetes. He has a rash.", {"rash": "present"}),
    ("There is migraine in her sister.", {"sister: migraine": "family"}),
    ("Brought by his mother with fever and vomiting.", {"fever": "present", "vomiting": "present"}),
    ("Mother says he has had a fever since yesterday.", {"fever": "present"}),
    ("My son has a fever and a cough.", {"fever": "present", "cough": "present"}),
    ("Mary, wife of John Thomas, has knee pain.", {"joint pain": "present"}),
    # over now
    ("He had a fever last week but it is gone now. He has a headache.", {"fever": "past", "headache": "present"}),
    ("She had a rash last week. It has cleared now.", {"rash": "past"}),
    ("The vomiting has stopped but the nausea continues.", {"vomiting": "past", "nausea": "present"}),
    ("He had pneumonia two years ago.", {"pneumonia": "past"}),
    ("She used to get migraines.", {"migraine": "past"}),
    ("He had asthma as a child. Now he has a cough.", {"asthma": "past", "cough": "present"}),
    ("He no longer has chest pain.", {"chest pain": "past"}),
    # not over
    ("He has had a fever for three days.", {"fever": "present"}),
    ("The cough started two weeks ago.", {"cough": "present"}),
    ("Diagnosed with diabetes five years ago.", {"diabetes": "present"}),
    ("The fever has not gone.", {"fever": "present"}),
    ("Known history of hypertension.", {"hypertension": "present"}),
    ("Asthma since childhood.", {"asthma": "present"}),
    ("The patient had vomiting twice this morning.", {"vomiting": "present"}),
    # questions
    ("Do you have any chest pain? No. Any cough? Yes.", {"chest pain": "denied", "cough": "present"}),
    ("Any fever? Yes, since Monday. Any vomiting or diarrhoea? No, nothing like that.",
     {"fever": "present", "vomiting": "denied", "diarrhea": "denied"}),
    ("Does anyone in the family have diabetes? Yes, my father.", {"father: diabetes": "family"}),
    # possibilities
    ("If the fever comes back, take ibuprofen.", {}),
    ("Come back if there is vomiting or a rash.", {}),
    ("Watch for swelling and wheezing.", {}),
    ("This can cause nausea.", {}),
    ("If he climbs stairs, he gets chest pain.", {"chest pain": "present"}),
    # not sure
    ("Not sure if she has asthma.", {"asthma": "uncertain"}),
    ("Cough for a week, possible pneumonia.", {"cough": "present", "pneumonia": "uncertain"}),
    ("Suspected pneumonia with fever and cough.", {"pneumonia": "uncertain", "fever": "present", "cough": "present"}),
    ("Pneumonia cannot be ruled out.", {"pneumonia": "uncertain"}),
    # denied or not
    ("No cough, cold or fever.", {"cough": "denied", "cold": "denied", "fever": "denied"}),
    ("Patient reports no improvement in his cough.", {"cough": "present"}),
    ("The back pain is not getting better.", {"back pain": "present"}),
    ("He is not eating because of nausea.", {"nausea": "present"}),
    ("She could not sleep due to itching.", {"itching": "present"}),
    ("No fever, cough since two days.", {"fever": "denied", "cough": "present"}),
    ("No fever or chills, mild headache.", {"fever": "denied", "chills": "denied", "headache": "present"}),
    ("No complaints other than back pain.", {"back pain": "present"}),
    ("Fever is not there. Cough is there.", {"fever": "denied", "cough": "present"}),
    ("She never had asthma.", {"asthma": "denied"}),
    ("She doesn't have a fever.", {"fever": "denied"}),
    ("Both parents are diabetic. He himself has no diabetes.", {"parents: diabetes": "family", "diabetes": "denied"}),
    ("His wife has asthma but he does not.", {"wife: asthma": "family"}),
    ("Father has hypertension, mother has diabetes, and the patient has epilepsy.",
     {"father: hypertension": "family", "mother: diabetes": "family", "epilepsy": "present"}),
    ("No one else at home has a cough.", {}),
    ("Patient had a stroke in 2019 and since then has weakness of the right arm.",
     {"stroke": "past", "weakness of the right arm": "present"}),
    ("Tonsillitis last month, resolved with antibiotics. Now sore throat again.", {"tonsillitis": "past", "sore throat": "present"}),
    ("She was suspected to have appendicitis.", {"appendicitis": "uncertain"}),
    ("Nothing to suggest meningitis.", {"meningitis": "denied"}),
    ("The headache could be from sinusitis.", {"headache": "present", "sinusitis": "uncertain"}),
    ("Ulcer was ruled out by endoscopy.", {"ulcer": "denied"}),
    ("Not a diabetic. Cough present, fever absent.", {"diabetes": "denied", "cough": "present", "fever": "denied"}),
    ("His mother is worried about his bed wetting.", {"bed wetting": "present"}),
    # a word or a date about something else must not move a symptom that is there
    ("A 38-year-old anaemic woman with asthma.", {"anaemic": "present", "asthma": "present"}),
    ("She had a fall two days ago and has wrist pain.", {"wrist pain": "present"}),
    ("He had surgery last year and has a cough.", {"cough": "present"}),
    ("He was discharged last week and has a cough.", {"cough": "present"}),
    ("Two years ago he had pneumonia.", {"pneumonia": "past"}),
    ("None of the tablets helped his headache.", {"headache": "present"}),
    ("No one else at home is sick but he has a cough.", {"cough": "present"}),
    ("He asked if the tablets are safe and still has a cough.", {"cough": "present"}),
    ("Her family doctor started treatment for hypertension.", {"hypertension": "present"}),
    ("No drug allergies, known diabetic on metformin.", {"diabetes": "present"}),
    # found by the fair test: "on the left side" is not a side of the family
    ("He has knee pain on the left side.", {"joint pain": "present"}),
    ("Migraine on her mother's side.", {"mother: migraine": "family"}),
    ("Migraine on the paternal side.", {"paternal side: migraine": "family"}),
    ("Gout is a possibility.", {"gout": "uncertain"}),
    ("Any vomiting? Yes, twice, and my brother has asthma.", {"vomiting": "present", "brother: asthma": "family"}),
    ("He had asthma as a child but has been free of it since school.", {"asthma": "past"}),
    ("He has back pain. He is allergic to penicillin.", {"back pain": "present"}),
    # the speech model often writes one long sentence with commas
    ("No weight loss, an uncle had colon cancer.", {"weight loss": "denied", "uncle: colon cancer": "family"}),
    ("No weight loss, his elder brother has colon cancer.", {"weight loss": "denied", "brother: colon cancer": "family"}),
    ("No weight loss, breast cancer in her maternal aunt.", {"weight loss": "denied", "aunt: breast cancer": "family"}),
    ("No diabetes, hypertension or cancer in the family.", {}),
    ("No diabetes, no cancer in her aunt.", {"diabetes": "denied"}),
    ("No cancer in his father, mother or brother.", {}),
    ("His father has no diabetes.", {}),
    ("No history of diabetes or hypertension.", {"diabetes": "denied", "hypertension": "denied"}),
])
def test_status(text, want):
    assert statuses(text) == want


@pytest.mark.parametrize("text, name, age, gender", [
    ("54 year old Ramesh Iyer, known diabetic for 10 years, came with a cough.", "Ramesh Iyer", 54, None),
    ("I have a 23 year old student, Imran Sheikh, with acne.", "Imran Sheikh", 23, None),
    ("My daughter Priya is 5 years old. She has ear pain.", "Priya", 5, "female"),
    ("Mr. Venkat Rao's wife Padma, 58 years old, has varicose veins.", "Padma", 58, "female"),
    ("Mrs. D'Souza, 66, has gout.", "D'Souza", 66, "female"),
    ("John is 45. His father is 70 and has diabetes.", "John", 45, "male"),
    ("The patient is a 28 year old gentleman by the name of Farhan Qureshi.", "Farhan Qureshi", 28, "male"),
    ("Forty year old shopkeeper Anil Mehta has a cough.", "Anil Mehta", 40, None),
    ("Next patient, Sara Khan, she is 31.", "Sara Khan", 31, "female"),
    ("My son Dev has a fever. He is 6.", "Dev", 6, "male"),
    ("Man of 52, Joseph Kurien, with a cough.", "Joseph Kurien", 52, "male"),
    ("Reviewing Anil Mehta, 61.", "Anil Mehta", 61, None),
    ("Patient June Thomas, 40 years old.", "June Thomas", 40, None),
    ("Theresa May is a 60 year old woman.", "Theresa May", 60, "female"),
    ("Referred by Dr. Meena Shah. Haemoglobin is 8. Headache for 5 years.", None, None, None),
    ("His uncle Mahesh, 60 years old, had leprosy.", None, None, "male"),
])
def test_person(text, name, age, gender):
    record = extract_insights(text)
    assert (record["name"], record["age"], record["gender"]) == (name, age, gender)


def test_no_sorry_corrects_a_dose_and_denies_nothing():
    record = extract_insights("Prescribed prednisolone 20 mg no sorry 10 mg once a day he is here for review osteoarthritis of both knees")
    assert record["symptoms"] == ["osteoarthritis"] and record["denied_symptoms"] == []
