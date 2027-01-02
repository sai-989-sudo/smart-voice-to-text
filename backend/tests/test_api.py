import io
import wave
from types import SimpleNamespace
from pathlib import Path

import numpy as np
import pytest

from app import app
from speech import MODEL, MODELS, SAMPLE_RATE, sound_problem, split_audio

SAMPLES = Path(__file__).parents[2] / "samples"
needs_model = pytest.mark.skipif(
    not (MODELS / MODEL).exists(), reason="speech model not downloaded yet; run the app once")


@pytest.fixture
def client():
    return app.test_client()


def upload(client, data, name="a.wav"):
    return client.post("/transcribe", data={"audio": (io.BytesIO(data), name)})


def test_extract(client):
    r = client.post("/extract", json={"text": "Anna Brown is 9 years old. She has asthma."})
    assert r.status_code == 200 and r.json["insights"]["symptoms"] == ["asthma"]


def test_risky_medicine_is_returned_with_its_reason(client):
    r = client.post("/extract", json={"text": "Allergic to penicillin. Prescribed amoxicillin 500 mg."}).json
    assert [(m["name"], m["status"], m["dose"]) for m in r["insights"]["medications"]] == [
        ("penicillin", "allergy", None), ("amoxicillin", "plan", 500)]
    check = r["checks"][0]
    assert (check["code"], check["severity"], check["names"]) == ("allergy_class_conflict", "high", ["amoxicillin"])
    assert "penicillin" in check["evidence"]


def test_typed_medicines_are_checked(client):
    rows = [{"name": "Penicillin", "status": "allergy"}, {"name": "amoxicillin", "status": "plan"}]
    checks = client.post("/check", json={"medications": rows}).json["checks"]
    assert [(c["code"], c["severity"], c["names"]) for c in checks] == [("allergy_class_conflict", "high", ["amoxicillin"])]
    for bad in ({}, {"medications": "x"}, {"medications": [{"name": 5, "status": "plan"}]}):
        assert client.post("/check", json=bad).status_code == 400


def test_bad_requests_get_clear_errors(client):
    assert client.post("/transcribe").status_code == 400
    assert client.post("/extract", json={"text": " "}).status_code == 400
    assert client.post("/extract", json={"text": 5}).status_code == 400
    r = upload(client, b"this is not audio")
    assert r.status_code == 422 and "audio" in r.json["error"]


def test_a_file_that_is_too_large_says_so(client):
    response = upload(client, bytes(26 * 1024 * 1024))
    assert response.status_code == 413 and "25 MB" in response.get_json()["error"]


def test_silence_is_rejected(client):
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as w:
        w.setnchannels(1), w.setsampwidth(2), w.setframerate(SAMPLE_RATE)
        w.writeframes(bytes(SAMPLE_RATE * 4))
    assert upload(client, buffer.getvalue()).status_code == 422


def test_long_audio_is_split_without_losing_samples():
    samples = np.random.default_rng(0).normal(size=SAMPLE_RATE * 95).astype(np.float32)
    pieces = list(split_audio(samples))
    assert all(len(p) <= 28 * SAMPLE_RATE for p in pieces)
    assert np.array_equal(np.concatenate(pieces), samples)


@needs_model
def test_speech_to_record(client):
    r = upload(client, (SAMPLES / "dictation.wav").read_bytes()).json["insights"]
    assert (r["name"], r["age"], r["gender"]) == ("John Smith", 45, "male")
    assert r["symptoms"] == ["fever", "cough", "headache"]
    assert r["denied_symptoms"] == ["chest pain"]
    assert [(m["name"], m["status"]) for m in r["medications"]] == [
        ("metformin", "current"), ("paracetamol", "plan"), ("azithromycin", "plan")]


@needs_model
def test_recording_longer_than_one_piece(client):
    r = upload(client, (SAMPLES / "long_visit.wav").read_bytes()).json["insights"]
    assert "nausea" in r["symptoms"] and r["denied_symptoms"] == ["fever", "vomiting"]
    assert [(m["name"], m["status"]) for m in r["medications"]] == [("penicillin", "allergy"), ("ondansetron", "plan")]


def test_bad_sound_is_noticed():
    time = np.arange(SAMPLE_RATE * 4) / SAMPLE_RATE
    voice = (0.2 * np.sin(2 * np.pi * 200 * time) * (np.sin(2 * np.pi * time) > 0)).astype(np.float32)  # speech has pauses
    noise = np.random.default_rng(0).normal(0, 0.03, len(voice))
    assert sound_problem(voice) is None
    assert sound_problem(voice * 0.05) is None
    assert "silent" in sound_problem(voice * 0.002)
    assert "noise" in sound_problem(voice + noise)
    assert "distorted" in sound_problem(np.clip(voice * 20, -1, 1))


@needs_model
def test_a_spoken_name_is_asked_about_and_a_typed_one_is_not(client):
    spoken = upload(client, (SAMPLES / "dictation.wav").read_bytes()).get_json()["checks"]
    typed = client.post("/extract", json={"text": "John Smith is 45."}).get_json()["checks"]
    assert "name_check" in {c["code"] for c in spoken} and "name_check" not in {c["code"] for c in typed}


def test_a_recording_heard_while_it_grows_gives_the_same_text(monkeypatch):
    import speech

    heard = []

    class Recognizer:  # names each piece by its length and sound, and counts the work
        def create_stream(self):
            return SimpleNamespace(accept_waveform=lambda rate, piece: heard.append(piece), result=SimpleNamespace(text=""))

        def decode_stream(self, stream):
            stream.result.text = f"{len(heard[-1])}:{heard[-1].sum():.3f}"

    monkeypatch.setattr(speech, "_get_recognizer", Recognizer)
    samples = np.random.default_rng(0).normal(0, 0.1, SAMPLE_RATE * 100).astype(np.float32)
    whole = speech.transcribe_audio(samples)
    pieces = len(heard)
    heard.clear()
    for seconds in range(5, 100, 5):
        assert whole.startswith(speech.transcribe_audio(samples[: seconds * SAMPLE_RATE], unfinished=True))
    assert len(heard) == pieces - 1  # each finished piece is heard once
    heard.clear()
    assert speech.transcribe_audio(samples) == whole
    assert len(heard) == 1 and not speech._finished  # only the end was left, and nothing is kept
