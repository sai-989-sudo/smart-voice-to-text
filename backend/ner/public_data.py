"""Public training text, turned into the labels the team chose: MEDICALCONDITION and MEDICINE.

BC5CDR: 1,500 medical abstracts labelled by experts. Eka: sentences read by doctors and students in India.
Download both with evaluation/get_data.sh --speech.
"""
import json
import random
import re
import sys
from pathlib import Path

BACKEND = Path(__file__).parents[1]
sys.path.insert(0, str(BACKEND))
BC5CDR = BACKEND / "data" / "bc5cdr" / "CDR_Data" / "CDR.Corpus.v010516"
LABELS = {"Chemical": "MEDICINE", "Disease": "MEDICALCONDITION", "drugs": "MEDICINE", "clinical_findings": "MEDICALCONDITION"}


def _without_overlaps(spans):
    kept, last = [], 0
    for start, end, label in sorted(spans, key=lambda s: (s[0], -s[1])):
        if start >= last:
            kept.append((start, end, label))
            last = end
    return kept


def bc5cdr(part):
    """part: "Training", "Development" or "Test"."""
    data = []
    for block in (BC5CDR / f"CDR_{part}Set.PubTator.txt").read_text().strip().split("\n\n"):
        lines = block.split("\n")
        text = lines[0].split("|", 2)[2] + " " + lines[1].split("|", 2)[2]
        rows = [line.split("\t") for line in lines[2:]]
        spans = [(int(r[1]), int(r[2]), LABELS[r[4]]) for r in rows if len(r) >= 5 and r[4] in LABELS]
        data.append((text, {"entities": _without_overlaps(spans)}))
    return data


def eka_text(split):
    """What was said, with its labels. The test half has other speakers and other sentences."""
    from evaluation import eka

    data, seen = [], set()
    for row in eka.load(split):
        if row["text"] in seen:
            continue
        seen.add(row["text"])
        spans = [(start, end, LABELS[kind]) for label, kind, places in json.loads(row["medical_entities"] or "[]")
                 for start, end in places
                 if kind in LABELS and not re.fullmatch(r"[\d.\s]*(?:mg|mcg|ml|g|tablets?|capsules?)?", label.lower())]
        data.append((row["text"], {"entities": _without_overlaps(spans)}))
    return data


_FIRST = """Aarav Aditi Ajay Amit Ananya Asha Balaji Bhavna Chetan Divya Ganesh Gita Harish Isha Jaya Karan Kiran Leela Manoj Meera
Nandini Naveen Neha Nikhil Pooja Prakash Rahul Ramesh Rekha Rohan Sanjay Shreya Sneha Sunil Swati Tarun Usha Varun Vijay Yasmin
Alice Amy Andrew Ben Charlotte Claire Daniel David Edward Ella Ethan Harry Jack James Julia Karen Lucy Mark Megan Nina Paul Robert
Rose Sam Sophie Steven Thomas Tom Zoe Ahmed Aisha Omar Zainab Carlos Elena Hiro Mei""".split()
_LAST = """Agarwal Banerjee Bhat Bose Chatterjee Chaudhary Chopra Das Deshmukh Dutta Gandhi Ghosh Goswami Gowda Gupta Hegde Jain Kapoor
Kaur Kulkarni Malhotra Menon Mishra Mukherjee Naidu Narayan Pandey Patil Pillai Prasad Rao Rathore Sahu Saxena Sethi Shetty Shukla Sinha
Srinivasan Tiwari Trivedi Varma Venkatesh Verma Yadav Adams Allen Baker Bell Brown Campbell Clark Collins Cook Cooper Davies Edwards Evans
Foster Green Harris Hill Jackson Jones King Lee Lewis Martin Mitchell Moore Parker Phillips Roberts Robinson Scott Smith Taylor Turner
Walker Watson Wood Wright Young Ahmed Hussain Rahman Garcia Lopez Tanaka Zhang""".split()
_TOWNS = """Mumbai Delhi Bengaluru Kolkata Mysuru Jaipur Nagpur Kochi Vizag Guntur Warangal Tirupati Indore Lucknow Patna Surat
Hyderabad Chennai Vijayawada Secunderabad Visakhapatnam Coimbatore Madurai Salem Bhopal Chandigarh Noida Gurgaon Kakinada Nellore Kurnool
Karimnagar Nizamabad Rajahmundry Thane Nashik Ranchi Raipur Amritsar Mangaluru Hubli Vellore Trichy Birmingham Glasgow Houston Seattle
Manchester Leeds Bristol Boston Chicago Dallas""".split()
_INTRODUCTIONS = [
    "Patient {name} is a {age} year old {sex} with {a} and {b}.", "{title} {last} is {age} years old and has {a} and {b}.",
    "This is {name}, {age} year old {sex}, with {a}.", "{name} came from {town} with {a} and {b}. Referred by Dr. {other}.",
    "Patient name is {name}. {pronoun} lives in {town} and complains of {a}.", "{name}, {age}, {sex}. {pronoun} denies {a} but has {b}.",
    "Seen with Dr. {other} today. {title} {last} still has {a}.", "My name is {name} and I have {a} and {b}.",
]

_ARRANGEMENTS = [  # nothing to find in these
    "Come back in {age} days.", "Review after {age} weeks with the reports.", "Call the clinic if it gets worse.",
    "See Dr. {other} on Monday morning.", "Bring the old papers to the next visit.", "{title} {last} lives in {town} and works in a bank.",
    "Blood test tomorrow, then we will decide.", "{name}, {age} years old, {sex}. Here for a routine visit.",
    "Thank you, {first}. Please wait outside.", "{first} travelled from {town} by train last night.",
]


def introductions(count=1000):
    """Invented patients, because public medical text has no names or appointments: without them the model takes a
    surname for a disease."""
    from vocabulary import SYMPTOMS

    rng, phrases, data = random.Random(0), [p for group in SYMPTOMS.values() for p in group], []
    for _ in range(count):
        a, b = rng.sample(phrases, 2)
        last = rng.choice(_LAST)
        first = rng.choice(_FIRST)
        text = rng.choice(_INTRODUCTIONS + _ARRANGEMENTS).format(
            name=f"{first} {last}", first=first, last=last, other=rng.choice(_LAST), town=rng.choice(_TOWNS), age=rng.randint(2, 90),
            sex=rng.choice(["male", "female", "man", "woman"]), title=rng.choice(["Mr.", "Mrs.", "Ms."]),
            pronoun=rng.choice(["He", "She"]), a=f"\1{a}\2", b=f"\1{b}\2")
        plain, spans = "", []
        for piece in re.split("(\1[^\2]*\2)", text):
            if piece.startswith("\1"):
                spans.append((len(plain), len(plain) + len(piece) - 2, "MEDICALCONDITION"))
                piece = piece[1:-1]
            plain += piece
        data.append((plain, {"entities": spans}))
    return data
