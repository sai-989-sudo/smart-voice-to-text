"""Evaluate the medication safety layer on real doctor-patient conversations.

Data
  * ACI-Bench (Yim et al., Sci Data 2023, CC BY 4.0): 207 encounters, transcript + clinician note
  * PriMock57 (Papadopoulos Korfiatis et al., ACL 2022, CC BY 4.0): 57 mock primary-care
    consultations, manual transcripts + the consulting clinician's note

Method: controlled error injection. The notes are real; each test copies one encounter and
injects ONE known error, then checks whether the auditor raises the matching finding for the
right drug. Clean, unmodified pairs measure false alarms. Every injection has a matched
control (same edit made correctly) that must NOT be flagged.

  swap_drug        a note drug replaced by a real drug never said in the visit  -> unsupported_drug
  sound_alike_swap a note drug replaced by a look-alike / sound-alike drug       -> unsupported_drug
  dose_change      a note dose changed from what was said                         -> dose_mismatch
  retraction       visit: drug proposed then taken back; note lists it            -> contradicts_conversation
                   control: drug proposed, not taken back; note lists it          -> no finding
  self_correction  visit: "A mg, sorry, B mg"; note keeps A                       -> pre_correction_dose
                   control: note has B                                            -> no finding
  remote_exam      remote visit, note has exam findings never said               -> exam_in_remote_visit

    python evaluation/safety_eval.py --aci path/to/aci-bench --primock path/to/primock57
"""
from __future__ import annotations

import argparse
import glob
import json
import random
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND))

from safety.extract import find_mentions  # noqa: E402
from safety.guard import CONFUSABLE, audit_note, check_conversation, sound_alikes  # noqa: E402
from safety.lexicon import load  # noqa: E402

POOL = ["atorvastatin", "metoprolol", "omeprazole", "sertraline", "levothyroxine", "warfarin", "gabapentin",
        "furosemide", "montelukast", "prednisone", "tamsulosin", "clopidogrel", "spironolactone", "losartan",
        "amlodipine", "escitalopram", "allopurinol", "carvedilol", "pantoprazole", "hydrochlorothiazide",
        "doxycycline", "cetirizine", "ondansetron", "ranitidine", "glipizide", "rosuvastatin", "propranolol",
        "venlafaxine", "topiramate", "fluoxetine"]
RETRACT_TEMPLATES = [
    ("[doctor] i think we should start you on {x} 10 mg once a day . [doctor] actually , let's hold off on that for now .", "hold off"),
    ("[doctor] we could try {x} 10 mg daily . [doctor] on second thought , let's not start that yet .", "let's not"),
    ("[doctor] i'll put you on {x} 10 mg daily . [doctor] scratch that , we'll wait for the labs first .", "scratch that"),
    ("[doctor] let's start {x} 10 mg daily . [doctor] never mind , forget the {x} , let's recheck in a month .", "never mind"),
    ("[doctor] i'll give you {x} 10 mg daily . [doctor] actually , let's do {y} 10 mg daily instead .", "replacement"),
]
CONTROL_TEMPLATE = "[doctor] i think we should start you on {x} 10 mg once a day . [patient] okay ."
EXAM_INSERT = "\n\nPHYSICAL EXAM\n\nLungs clear to auscultation bilaterally. Abdomen soft and non-tender."


def load_aci(root):
    import pandas as pd
    rows = []
    for f in sorted(glob.glob(f"{root}/data/challenge_data/*.csv")):
        if "metadata" in f:
            continue
        df = pd.read_csv(f)
        split = Path(f).stem
        for r in df.itertuples(index=False):
            rows.append({"id": f"aci/{split}/{r.encounter_id}", "dialogue": r.dialogue, "note": r.note})
    return rows


def _textgrid(path):
    text = Path(path).read_text(encoding="utf-8")
    out = []
    for m in re.finditer(r'xmin = ([\d.]+)\s*\n\s*xmax = [\d.]+\s*\n\s*text = "(.*?)"', text, re.S):
        t = re.sub(r"<[^>]+>", " ", m.group(2)).strip()
        if t:
            out.append((float(m.group(1)), t))
    return out


def load_primock(root):
    rows = []
    for nf in sorted(glob.glob(f"{root}/notes/*.json")):
        stem = Path(nf).stem
        doc = _textgrid(f"{root}/transcripts/{stem}_doctor.TextGrid")
        pat = _textgrid(f"{root}/transcripts/{stem}_patient.TextGrid")
        turns = sorted([(t, "doctor", x) for t, x in doc] + [(t, "patient", x) for t, x in pat])
        dialogue = " ".join(f"[{spk}] {x}" for _, spk, x in turns)
        rows.append({"id": f"primock/{stem}", "dialogue": dialogue, "note": json.loads(Path(nf).read_text())["note"]})
    return rows


def _ings(m):
    return set(m.ingredients) or {m.drug}


def supported_note_drugs(enc, lex):
    said = find_mentions(enc["dialogue"], lex)
    said_ings = set().union(*(_ings(m) for m in said if m.status in ("plan", "current", "mentioned"))) if said else set()
    written = [m for m in find_mentions(enc["note"], lex) if m.status in ("plan", "current", "mentioned")]
    return said, said_ings, [w for w in written if _ings(w) & said_ings]


def fired(issues, code, drug_names):
    names = {d.lower() for d in drug_names}
    return any(i.code == code and (i.drug or "").lower() in names for i in issues)


def run(encounters, seed=13):
    lex = load()
    rng = random.Random(seed)
    res = defaultdict(lambda: {"n": 0, "caught": 0, "examples": []})
    clean = {"pairs": 0, "issues": Counter(), "notes_with_any": 0, "examples": defaultdict(list)}
    conv = {"dialogues": 0, "issues": Counter(), "examples": defaultdict(list)}

    def record(kind, ok, eid, detail):
        r = res[kind]
        r["n"] += 1
        r["caught"] += int(ok)
        if not ok and len(r["examples"]) < 8:
            r["examples"].append({"id": eid, **detail})

    for enc in encounters:
        eid, dialogue, note = enc["id"], enc["dialogue"], enc["note"]
        # --- false alarms on the clean pair ---
        issues = audit_note(dialogue, note, lex=lex)
        clean["pairs"] += 1
        clean["notes_with_any"] += int(bool(issues))
        for i in issues:
            clean["issues"][i.code] += 1
            if len(clean["examples"][i.code]) < 10:
                clean["examples"][i.code].append({"id": eid, **i.as_dict()})
        _, conv_issues = check_conversation(dialogue, lex)
        conv["dialogues"] += 1
        for i in conv_issues:
            conv["issues"][i.code] += 1
            if len(conv["examples"][i.code]) < 15:
                conv["examples"][i.code].append({"id": eid, **i.as_dict()})

        said, said_ings, supported = supported_note_drugs(enc, lex)
        free = [x for x in POOL if x not in said_ings and x not in note.lower()]
        # --- swap / sound-alike / dose on a supported note drug ---
        if supported:
            target = rng.choice(supported)
            new = rng.choice(free)
            swapped = note[:target.start] + new + note[target.end:]
            record("swap_drug", fired(audit_note(dialogue, swapped, lex=lex), "unsupported_drug", [new]),
                   eid, {"replaced": target.text, "with": new})
            base = target.drug.split()[0]
            partners = [c for c, _ in sound_alikes(base, lex, exclude=_ings(target))
                        if c not in said_ings and c not in note.lower()]
            if partners:
                new = partners[0]
                swapped = note[:target.start] + new + note[target.end:]
                record("sound_alike_swap", fired(audit_note(dialogue, swapped, lex=lex), "unsupported_drug", [new]),
                       eid, {"replaced": target.text, "with": new})
            said_doses = {m.dose for m in said if _ings(m) & _ings(target) and m.dose}
            if target.dose and target.dose in said_doses:
                tail = note[target.end:target.end + 40]
                num = re.search(rf"\b{target.dose:g}\b", tail)
                if num:
                    new_dose = target.dose * 2 if target.dose * 2 not in said_doses else target.dose / 2
                    pos = target.end + num.start()
                    changed = note[:pos] + f"{new_dose:g}" + note[pos + len(num.group(0)):]
                    record("dose_change", fired(audit_note(dialogue, changed, lex=lex), "dose_mismatch",
                                                [target.drug]), eid, {"drug": target.drug, "from": target.dose,
                                                                       "to": new_dose})
        # --- retraction and its control ---
        if len(free) >= 2:
            x, y = rng.sample(free, 2)
            tmpl, tag = rng.choice(RETRACT_TEMPLATES)
            d2 = dialogue + " " + tmpl.format(x=x, y=y)
            n2 = note + f"\n\n{x} 10 mg daily."
            iss = audit_note(d2, n2, lex=lex)
            record("retraction", fired(iss, "contradicts_conversation", [x]), eid, {"template": tag, "drug": x})
            d3 = dialogue + " " + CONTROL_TEMPLATE.format(x=x)
            iss3 = audit_note(d3, n2, lex=lex)
            bad = [i for i in iss3 if (i.drug or "") == x]
            record("retraction_control_clean", not bad, eid, {"drug": x, "false_findings": [i.code for i in bad]})
            # --- self-correction and its control ---
            a, b = rng.choice([(500, 250), (20, 10), (40, 20), (100, 50), (10, 5)])
            d4 = dialogue + f" [doctor] let's start {x} {a} milligrams , sorry , {b} milligrams twice a day ."
            iss4 = audit_note(d4, note + f"\n\n{x} {a} mg twice daily.", lex=lex)
            record("self_correction", fired(iss4, "pre_correction_dose", [x]), eid, {"drug": x, "said": f"{a}->{b}"})
            iss5 = audit_note(d4, note + f"\n\n{x} {b} mg twice daily.", lex=lex)
            bad = [i for i in iss5 if (i.drug or "") == x]
            record("self_correction_control_clean", not bad, eid, {"drug": x, "false_findings": [i.code for i in bad]})
        # --- remote exam ---
        if not re.search(r"clear to auscultation|abdomen (is )?soft|non-?tender", dialogue.lower()):
            iss6 = audit_note(dialogue, note + EXAM_INSERT, remote=True, lex=lex)
            record("remote_exam", any(i.code == "exam_in_remote_visit" for i in iss6), eid, {})
    return res, clean, conv


def to_markdown(res, clean, conv, sources):
    lines = ["# Medication safety layer: evaluation on real conversations", "",
             f"Encounters: {sources}. Notes and transcripts are real; each test injects one known error.", "",
             "## Detection of injected errors", "", "| Test | Cases | Caught | Rate |", "|---|---|---|---|"]
    for k, r in res.items():
        rate = r["caught"] / r["n"] if r["n"] else 0
        label = k.replace("_", " ")
        lines.append(f"| {label} | {r['n']} | {r['caught']} | {rate:.1%} |")
    lines += ["", "Rows ending in *control clean* are matched controls: the rate is the share left correctly unflagged.",
              "", "## Findings on clean, unmodified note-transcript pairs", "",
              f"{clean['pairs']} pairs; {clean['notes_with_any']} ({clean['notes_with_any'] / clean['pairs']:.1%}) "
              "had at least one finding. These are either false alarms or real differences between note and visit.",
              "", "| Finding | Count |", "|---|---|"]
    lines += [f"| {k} | {v} |" for k, v in clean["issues"].most_common()]
    lines += ["", "## Findings when checking the conversations themselves", "", f"{conv['dialogues']} conversations.",
              "", "| Finding | Count |", "|---|---|"]
    lines += [f"| {k} | {v} |" for k, v in conv["issues"].most_common()]
    return "\n".join(lines) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--aci")
    ap.add_argument("--primock")
    ap.add_argument("--seed", type=int, default=13)
    args = ap.parse_args()
    encounters, sources = [], []
    if args.aci:
        e = load_aci(args.aci)
        encounters += e
        sources.append(f"ACI-Bench {len(e)}")
    if args.primock:
        e = load_primock(args.primock)
        encounters += e
        sources.append(f"PriMock57 {len(e)}")
    res, clean, conv = run(encounters, args.seed)
    out = BACKEND / "evaluation"
    (out / "safety_results.json").write_text(json.dumps(
        {"injection": res, "clean": {**clean, "issues": dict(clean["issues"])},
         "conversation": {**conv, "issues": dict(conv["issues"])}}, indent=2, default=list))
    md = to_markdown(res, clean, conv, ", ".join(sources))
    (out / "safety_results.md").write_text(md)
    print(md)


if __name__ == "__main__":
    main()
