"""Flask API: audio or text in, structured patient record out."""
import os
import threading

import numpy as np
from flask import Flask, jsonify, request
from flask_cors import CORS

from drug_names import correct_medicines
from missing import allergy_check, not_mentioned
from nlp_pipeline import analyse
from safety.facts import lookup
from safety.guard import check_medicines
from speech import SAMPLE_RATE, AudioError, load_audio, sound_problem, transcribe_audio

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 25 * 1024 * 1024
CORS(app, origins=[r"http://localhost:\d+", r"http://127\.0\.0\.1:\d+"])


def build_reply(transcript, corrections, problem=None, spoken=False):
    record, checks = analyse(transcript, corrections)
    if problem:
        checks.insert(0, {"code": "sound_problem", "severity": "low", "message": problem})
    if spoken and record["name"]:
        checks.append({"code": "name_check", "severity": "high",
                       "message": f'Is the patient\'s name "{record["name"]}"? Names are often misheard.'})
    if asked := allergy_check(transcript, record):
        checks.append(asked)
    return jsonify(transcript=transcript, insights=record, checks=checks, questions=not_mentioned(transcript, record))


@app.errorhandler(413)
def too_large(_):
    return jsonify(error="This file is larger than 25 MB. Use a shorter recording, or save it as m4a or mp3."), 413


@app.get("/health")
def health():
    return jsonify(status="ok")


@app.post("/transcribe")
def transcribe():
    if "audio" not in request.files:
        return jsonify(error="Attach a recording in the 'audio' field."), 400
    try:
        samples = load_audio(request.files["audio"].stream)
        transcript = transcribe_audio(samples)
    except AudioError as exc:
        return jsonify(error=str(exc)), 422
    return build_reply(*correct_medicines(transcript), sound_problem(samples), spoken=True)


@app.post("/listen")
def listen():
    """The recording so far, sent while the person still speaks. What is finished now is not waited for after Stop."""
    if "audio" not in request.files:
        return jsonify(error="Attach a recording in the 'audio' field."), 400
    try:
        return jsonify(transcript=transcribe_audio(request.files["audio"].stream, unfinished=True))
    except AudioError as exc:
        return jsonify(error=str(exc)), 422


@app.post("/extract")
def extract():
    text = (request.get_json(silent=True) or {}).get("text", "")
    if not isinstance(text, str) or not text.strip():
        return jsonify(error="Send some text in the 'text' field."), 400
    return build_reply(text, [])


@app.post("/check")
def check():
    """Allergy and duplicate checks on the medicines as the person left them."""
    rows = (request.get_json(silent=True) or {}).get("medications")
    if not isinstance(rows, list) or not all(
            isinstance(r, dict) and isinstance(r.get("name"), str) and isinstance(r.get("status"), str) for r in rows):
        return jsonify(error="Send a list of medicines, each with a name and a status."), 400
    return jsonify(checks=[issue.as_dict() for issue in check_medicines(rows)])


@app.get("/facts")
def facts():
    """What a medicine is for and who must not take it, from its official label."""
    name = request.args.get("name", "").strip()
    if not name:
        return jsonify(error="Send the name of a medicine."), 400
    return jsonify(lookup(name, request.args.get("dose", "")))


def warm_up():
    """Load the models at the start, so the first person does not wait for them."""
    transcribe_audio(np.zeros(SAMPLE_RATE, dtype=np.float32))
    analyse("John Smith is 45.")


if __name__ == "__main__":
    threading.Thread(target=warm_up, daemon=True).start()
    # 5001, because macOS AirPlay already uses port 5000
    app.run(port=int(os.environ.get("PORT", 5001)))
