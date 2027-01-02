"""Score speech recognition on long, natural speech: 57 acted visits (PriMock57), doctor and patient recorded apart.

python evaluation/evaluate_visits.py              transcribe what is not done yet (about an hour), then score
python evaluation/evaluate_visits.py --visits 2   a quick look
Transcripts are kept in data/heard/, so a second run only scores.
"""
import argparse
import re
import sys
import time
from collections import Counter
from difflib import SequenceMatcher
from pathlib import Path

sys.path[:0] = [str(Path(__file__).parents[1]), str(Path(__file__).parent)]
import speech
from drug_names import correct_medicines
from nlp_pipeline import analyse
from evaluate_audio import word_errors, words
from safety.extract import find_mentions
from safety.lexicon import load
from safety_eval import _textgrid

DATA = Path(__file__).parents[1] / "data"
# The people who typed the visits wrote these down, and the speech models leave them out on purpose
FILLERS = {"um", "uh", "er", "erm", "ah", "hmm", "mm", "mmm", "mhm", "uhm"}


# The same words written another way: "ok" and "okay" are not a mishearing
SAME = {"ok": "okay", "ohh": "oh", "alright": "all right", "gonna": "going to", "wanna": "want to", "gotta": "got to",
        "kinda": "kind of", "cause": "because", "cos": "because", "dr": "doctor", "diarrhea": "diarrhoea"}


def spoken(text):
    return " ".join(SAME.get(w, w) for w in words(text) if w not in FILLERS).split()


def mishearings(said, heard):
    """Short stretches that were replaced by something else: ("ache", "egg")."""
    for kind, a, b, c, d in SequenceMatcher(None, said, heard, autojunk=False).get_opcodes():
        if kind == "replace" and b - a <= 3 and d - c <= 3:
            yield " ".join(said[a:b]), " ".join(heard[c:d])


def hear(audio):
    """The transcript, and the seconds of work if it was made now."""
    kept = DATA / "heard" / (speech.MODEL + "-names" * speech.LISTEN_FOR_NAMES) / f"{audio.stem}.txt"
    if kept.exists():
        return kept.read_text(), None
    start = time.time()
    text = speech.transcribe_audio(str(audio))
    kept.parent.mkdir(parents=True, exist_ok=True)
    kept.write_text(text)
    return text, time.time() - start


def not_asked_about(heard, said):
    """Medicines in the finished record that nobody said, and that no question names."""
    record, checks = analyse(*correct_medicines(heard))
    asked = " ".join(f"{c.get('names')} {c.get('evidence')}" for c in checks if c["severity"] == "high").lower()
    typed = "".join(spoken(said))
    return [m["name"] for m in record["medications"] if "".join(spoken(m["name"])) not in typed and m["name"].lower() not in asked]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", default=speech.MODEL)
    parser.add_argument("--visits", type=int, default=57)
    parser.add_argument("--days", default="12345", help="12 to study mistakes, 345 for a fair score")
    parser.add_argument("--no-names", action="store_true", help="do not tell the model any medicine names")
    args = parser.parse_args()
    speech.MODEL, speech.LISTEN_FOR_NAMES = args.model, not args.no_names
    root, lexicon = DATA / "primock57", load()
    files = sorted((root / "audio").glob(f"day[{args.days}]_*.wav"))[: args.visits * 2]
    if not files or files[0].stat().st_size < 1000:
        raise SystemExit("Run ./evaluation/get_data.sh --audio first.")
    strict, strict_total = Counter(), Counter()
    unclear = work = minutes = 0
    silent = []
    total, wrong, names, heard_names, invented, swaps, missed = Counter(), Counter(), Counter(), Counter(), Counter(), Counter(), Counter()
    for audio in files:
        role = audio.stem.split("_")[-1]
        typed = root / "transcripts" / f"{audio.stem}.TextGrid"
        said = " ".join(text for _, text in _textgrid(typed))
        unclear += len(re.findall(r"<UNIN/>|<INAUDIBLE_SPEECH/>", typed.read_text(encoding="utf-8")))
        heard, seconds = hear(audio)
        if seconds:
            print(f"{audio.stem}: {seconds:.0f} s of work", flush=True)
            work, minutes = work + seconds, minutes + len(speech.load_audio(str(audio))) / speech.SAMPLE_RATE / 60
        a, b = spoken(said), spoken(heard)
        total[role] += len(a)
        wrong[role] += word_errors(a, b)
        swaps.update(mishearings(a, b))
        fixed = correct_medicines(heard)[0]
        drugs = {m.drug for m in find_mentions(said, lexicon)}
        heard_drugs = {m.drug for m in find_mentions(fixed, lexicon)}  # "thyroxine" counts as levothyroxine on both sides
        got = drugs & heard_drugs
        names[role] += len(drugs)
        heard_names[role] += len(got)
        missed.update(drugs - got)
        invented.update(heard_drugs - drugs)
        silent += not_asked_about(heard, said)
        strict[role] += word_errors(words(said), words(heard))
        strict_total[role] += len(words(said))
    print(f"{args.model}{' without names' * args.no_names}, days {args.days}: {len(files) // 2} visits, {sum(total.values())} words")
    for role in total:
        print(f"  {role:8} words wrong {wrong[role] / total[role]:.1%}   medicines heard {heard_names[role]} of {names[role]}")
    print(f"  both     words wrong {sum(wrong.values()) / sum(total.values()):.1%}   medicines heard "
          f"{sum(heard_names.values())} of {sum(names.values())} ({sum(heard_names.values()) / max(1, sum(names.values())):.0%})")
    print(f"  counting every spelling and filler word: words wrong {sum(strict.values()) / sum(strict_total.values()):.1%}")
    print(f"  places the typists could not make out: {unclear}")
    if minutes:
        print(f"  seconds of work for one minute of audio: {work / minutes:.1f}")
    print(f"  medicines heard that are not in that recording's transcript: {sum(invented.values())}", dict(invented))
    print(f"  of the medicines in the records, nobody said these and the app does not ask about them: {len(silent)}", silent)
    print("  medicines missed:", dict(missed))
    print("  most common mishearings:")
    for (said, heard), n in swaps.most_common(10):
        print(f"    {n:4}  {said} -> {heard}")


if __name__ == "__main__":
    main()
