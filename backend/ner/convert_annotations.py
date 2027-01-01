"""Convert the raw annotations (Corona2.json) into spaCy training data."""
import json
from pathlib import Path

HERE = Path(__file__).parent


def remove_overlapping_entities(entities):
    cleaned, last_end = [], -1
    for start, end, label in sorted(entities, key=lambda e: e[0]):
        if start >= last_end:
            cleaned.append((start, end, label))
            last_end = end
    return cleaned


def convert(raw):
    data = []
    for example in raw["examples"]:
        entities = [(a["start"], a["end"], a["tag_name"].upper()) for a in example.get("annotations", [])]
        if entities:
            data.append((example["content"], {"entities": remove_overlapping_entities(entities)}))
    return data


if __name__ == "__main__":
    data = convert(json.loads((HERE / "Corona2.json").read_text()))
    (HERE / "train_data.py").write_text("TRAIN_DATA = " + repr(data) + "\n")
    print(f"{len(data)} texts, {sum(len(a['entities']) for _, a in data)} labels")
