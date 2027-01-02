"""Score speech recognition on real voices: doctors and students in India saying medical words.

python evaluation/evaluate_audio.py                        the app's model, on the test half
python evaluation/evaluate_audio.py --split dev --model X  compare models on the half meant for choosing
"""
import argparse
import io
import random
import re
import sys
import time
from pathlib import Path

sys.path[:0] = [str(Path(__file__).parents[1]), str(Path(__file__).parent)]
import eka
import speech
from drug_names import correct_medicines


def words(text):
    return re.findall(r"[a-z]+|\d+(?:\.\d+)?", text.lower())


def word_errors(said, heard):
    row = list(range(len(heard) + 1))
    for i, a in enumerate(said, 1):
        last, row[0] = row[0], i
        for j, b in enumerate(heard, 1):
            last, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, last + (a != b))
    return row[-1]


def found(names, text):
    joined = "".join(words(text))  # "panto cid" counts as "pantocid"
    return {n for n in names if n in joined}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--split", choices=["dev", "test"], default="test")
    parser.add_argument("--model", default=speech.MODEL)
    parser.add_argument("--no-names", action="store_true", help="do not tell the model any medicine names")
    parser.add_argument("--limit", type=int, default=300)
    parser.add_argument("-v", action="store_true", help="show each missed medicine")
    args = parser.parse_args()
    speech.MODEL, speech.LISTEN_FOR_NAMES = args.model, not args.no_names
    rows = [r for r in eka.load(args.split, audio=True) if eka.medicines(r)]
    random.Random(0).shuffle(rows)
    rows = rows[: args.limit]
    speech.transcribe_audio(io.BytesIO(rows[0]["audio"]))  # load the model before the clock starts
    errors = total = raw = repaired = named = 0
    start = time.time()
    for r in rows:
        heard = speech.transcribe_audio(io.BytesIO(r["audio"]))
        names = eka.medicines(r)
        fixed = correct_medicines(heard)[0]
        errors += word_errors(words(r["text"]), words(heard))
        total += len(words(r["text"]))
        raw, repaired, named = raw + len(found(names, heard)), repaired + len(found(names, fixed)), named + len(names)
        if args.v and (missed := names - found(names, fixed)):
            print(sorted(missed), "|", fixed)
    minutes = sum(r["duration"] for r in rows) / 60
    print(f"{args.model}{' without names' * args.no_names}, {args.split}: {len(rows)} recordings, {len({r['speaker'] for r in rows})} speakers, {minutes:.0f} minutes")
    print(f"  words wrong            {errors / total:.1%}")
    print(f"  medicine names heard   {raw} of {named} ({raw / named:.0%})")
    print(f"  after spelling repair  {repaired} of {named} ({repaired / named:.0%})")
    print(f"  seconds of work for one minute of speech: {(time.time() - start) / minutes:.1f}")


if __name__ == "__main__":
    main()
