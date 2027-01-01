"""The Eka medical speech data, split by speaker so that the test half has voices and sentences never used before."""
import json
import re
from hashlib import md5
from pathlib import Path

DATA = Path(__file__).parents[1] / "data" / "eka"
# Words in a medicine label that are not its name
_NOT_NAMES = set("""tablet tablets capsule capsules injection syrup cream gel drops drop ointment lotion solution suspension
spray inhaler powder soap medicine medicines medication antibiotic antibiotics painkiller drug drugs oral forte plus
strip vaccine the and for with""".split())


def is_test(row):
    """Half of the speakers. Recordings with no speaker name are split by session."""
    return int(md5((row["speaker"] or row["session_id"]).encode()).hexdigest(), 16) % 2 == 1


def load(split, audio=False):
    """Rows of "dev" (choose and train with it) or "test" (score once). A sentence said in both stays in test only."""
    import pyarrow.parquet as pq

    columns = ["md5_text", "duration", "text", "session_id", "speaker", "recording_context", "medical_entities"]
    rows = [r for f in sorted(DATA.glob("*.parquet")) for r in pq.read_table(f, columns=columns + ["audio"] * audio).to_pylist()]
    if not rows:
        raise SystemExit("Run ./evaluation/get_data.sh --speech first.")
    test_texts = {r["text"].lower() for r in rows if is_test(r)}
    if split == "test":
        return [r for r in rows if is_test(r)]
    return [r for r in rows if not is_test(r) and r["text"].lower() not in test_texts]


def medicines(row):
    """The first word of each medicine name: "Dolo 650 tablet" gives "dolo"."""
    names = set()
    for label, kind, _ in json.loads(row["medical_entities"] or "[]"):
        words = [w for w in re.findall(r"[a-z]{4,}", label.lower()) if w not in _NOT_NAMES]
        if kind == "drugs" and words:
            names.add(words[0])
    return names
