"""Train the custom NER model (conditions, medicines, pathogens).

python ner/train.py              retrain on the team's passages and public data, save to ner/model (about 10 minutes)
python ner/train.py --evaluate   score ner/model on text from speakers and abstracts it has not seen
"""
import argparse
import random
import warnings
from pathlib import Path

import spacy
from spacy.training.example import Example
from spacy.util import minibatch

from public_data import bc5cdr, eka_text, introductions
from train_data import TRAIN_DATA

MODEL = Path(__file__).parent / "model"
ROUNDS = 12
warnings.filterwarnings("ignore", message=r".*\[W030\]")  # about 1% of labels start inside a word, and are skipped


def examples(nlp, data):
    return [Example.from_dict(nlp.make_doc(text), labels) for text, labels in data]


def train(data, check, seed=0):
    """Keep the round that does best on `check`, which is not trained on."""
    random.seed(seed)
    spacy.util.fix_random_seed(seed)
    nlp = spacy.blank("en")
    ner = nlp.add_pipe("ner")
    for label in ("MEDICALCONDITION", "MEDICINE", "PATHOGEN"):
        ner.add_label(label)
    training, checking = examples(nlp, data), examples(nlp, check)
    nlp.initialize(lambda: training[:500])
    best = -1
    for n in range(ROUNDS):
        random.shuffle(training)
        for batch in minibatch(training, 16):
            nlp.update(batch, drop=0.3)
        f1 = nlp.evaluate(checking)["ents_f"]
        print(f"round {n + 1}: F1 {f1:.2f}", flush=True)
        if f1 > best:
            best = f1
            nlp.to_disk(MODEL)


def evaluate():
    nlp = spacy.load(MODEL)
    for name, data in (("Spoken medical sentences, new speakers", eka_text("test")), ("Medical abstracts", bc5cdr("Test"))):
        scores = nlp.evaluate(examples(nlp, data))["ents_per_type"]
        for label in ("MEDICALCONDITION", "MEDICINE"):
            s = scores[label]
            print(f"{name:40}{label:18}precision {s['p']:.2f}  recall {s['r']:.2f}  F1 {s['f']:.2f}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--evaluate", action="store_true")
    if parser.parse_args().evaluate:
        evaluate()
    else:
        spoken = eka_text("dev")
        random.Random(0).shuffle(spoken)
        invented = introductions()
        train(TRAIN_DATA * 5 + bc5cdr("Training") + bc5cdr("Development") + spoken[300:] + invented[100:],
              check=spoken[:300] + invented[:100])
