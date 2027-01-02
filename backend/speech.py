"""Speech to text with NVIDIA's pretrained Parakeet TDT 0.6b v2 model (CC BY 4.0).

It runs with sherpa-onnx, so there is no PyTorch or system FFmpeg to install. The first call downloads it
(about 480 MB) into backend/models/. It was chosen on real voices: see evaluation/evaluate_audio.py.
"""
import hashlib
import ssl
import tarfile
import tempfile
import threading
import urllib.error
import urllib.request
from pathlib import Path

import av
import certifi
import numpy as np

SAMPLE_RATE = 16_000
MAX_SECONDS = 28  # short pieces keep memory low, and Whisper reads at most 30 seconds
MODEL = "sherpa-onnx-nemo-parakeet-tdt-0.6b-v2-int8"  # evaluation/evaluate_audio.py --model compares others
MODEL_URL = "https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/"
MODELS = Path(__file__).parent / "models"
LISTEN_FOR_NAMES = True  # False: the model is not told any medicine names (evaluation only)
NAME_SCORE = 1.5  # chosen on the "dev" recordings. From about 2.5 it hears medicines that nobody said

_recognizer = None
_lock = threading.Lock()
_finished = {}  # text of the finished pieces of a recording that is still going on. Kept in memory only


class AudioError(ValueError):
    """The upload is not audio we can read, or it contains no sound."""


def _open_url(url):
    try:
        return urllib.request.urlopen(url)
    except urllib.error.URLError as exc:
        if not isinstance(exc.reason, ssl.SSLError):
            raise
        # Python from python.org on a Mac starts without any certificates
        return urllib.request.urlopen(url, context=ssl.create_default_context(cafile=certifi.where()))


def ensure_model():
    if list((MODELS / MODEL).glob("*tokens.txt")):
        return
    MODELS.mkdir(parents=True, exist_ok=True)
    print("Downloading the speech model (first run only)...", flush=True)
    with tempfile.NamedTemporaryFile(suffix=".tar.bz2") as tmp:
        with _open_url(f"{MODEL_URL}{MODEL}.tar.bz2") as response:
            while chunk := response.read(1 << 20):
                tmp.write(chunk)
        tmp.flush()
        with tarfile.open(tmp.name) as archive:
            archive.extractall(MODELS, filter="data")


def _name_options():
    """Settings that make the model prefer medicine names when the sound fits."""
    from drug_names import listed_names

    file = MODELS / "medicine_names.txt"
    file.write_text("".join(f"{name}\n{name.capitalize()}\n" for name in listed_names()))
    return dict(decoding_method="modified_beam_search", max_active_paths=8, hotwords_file=str(file),
                hotwords_score=NAME_SCORE, modeling_unit="bpe", bpe_vocab=str(MODELS / MODEL / "bpe.vocab"))


def _get_recognizer():
    global _recognizer
    if _recognizer is None:
        import sherpa_onnx

        ensure_model()
        def file(part):
            return str(next((MODELS / MODEL).glob(part)))

        if "whisper" in MODEL:
            _recognizer = sherpa_onnx.OfflineRecognizer.from_whisper(
                encoder=file("*encoder.int8.onnx"), decoder=file("*decoder.int8.onnx"), tokens=file("*tokens.txt"),
                language="en",
                task="transcribe",
                num_threads=2,
                tail_paddings=3000,  # fill Whisper's 30-second window: short clips sometimes came back as nonsense
            )
        else:
            _recognizer = sherpa_onnx.OfflineRecognizer.from_transducer(
                encoder=file("encoder*.onnx"), decoder=file("decoder*.onnx"), joiner=file("joiner*.onnx"),
                tokens=file("tokens.txt"), model_type="nemo_transducer", num_threads=2,
                **(_name_options() if LISTEN_FOR_NAMES else {}),
            )
    return _recognizer


def load_audio(source):
    """Decode any browser or file format (webm, mp4, wav, mp3...) to 16 kHz mono."""
    try:
        with av.open(source) as container:
            resampler = av.AudioResampler(format="flt", layout="mono", rate=SAMPLE_RATE)
            frames = [
                out.to_ndarray().reshape(-1)
                for frame in container.decode(audio=0)
                for out in resampler.resample(frame)
            ]
            frames += [out.to_ndarray().reshape(-1) for out in resampler.resample(None)]
    except (av.error.FFmpegError, IndexError, ValueError) as exc:
        raise AudioError("This file could not be read as audio.") from exc
    samples = np.concatenate(frames) if frames else np.zeros(0, dtype=np.float32)
    if len(samples) < SAMPLE_RATE * 0.3 or np.abs(samples).max() < 1e-3:
        raise AudioError("No speech was found in the recording.")
    return samples.astype(np.float32)


def sound_problem(samples):
    """Why this recording may be misheard, or None. Limits come from damaging real recordings on purpose: hiss 20 dB
    below the voice or heavy distortion cost many medicine names, a quiet voice almost none until it is nearly silent."""
    frames = samples[: len(samples) // 400 * 400].reshape(-1, 400)
    loudness = np.sqrt((frames**2).mean(axis=1))
    quiet, loud = np.percentile(loudness, [10, 95])
    if loud < 0.001:
        return "The recording is almost silent. Move closer to the microphone and record again."
    if (np.abs(samples) >= 0.985 * np.abs(samples).max()).mean() > 0.1:
        return "The recording is distorted because it is too loud. Move away from the microphone and record again."
    if 20 * np.log10(loud / max(quiet, 1e-6)) < 20:
        return "There is a lot of background noise, so medicines may be misheard. Record again in a quieter place if you can."
    return None


def split_audio(samples):
    """Cut long recordings at the quietest moment before each 28-second limit."""
    limit, window = MAX_SECONDS * SAMPLE_RATE, SAMPLE_RATE // 5
    start = 0
    while len(samples) - start > limit:
        search_from = start + limit - 8 * SAMPLE_RATE
        region = samples[search_from : start + limit]
        blocks = region[: len(region) // window * window].reshape(-1, window)
        quietest = int(np.argmin((blocks**2).mean(axis=1)))
        cut = search_from + quietest * window + window // 2
        yield samples[start:cut]
        start = cut
    yield samples[start:]


def transcribe_audio(source, unfinished=False):
    """`source` is a file, a path, or samples from load_audio.

    An unfinished recording is cut exactly as the finished one will be, and its last piece is left out because it can
    still grow. So the text is the same as when everything is transcribed after Stop."""
    samples = source if isinstance(source, np.ndarray) else load_audio(source)
    parts = []
    with _lock:  # the recognizer is shared between requests
        recognizer = _get_recognizer()
        pieces = list(split_audio(samples))
        for piece in pieces[:-1] if unfinished else pieces:
            key = hashlib.sha256(piece.tobytes()).digest()
            text = _finished.get(key)
            if text is None:
                stream = recognizer.create_stream()
                stream.accept_waveform(SAMPLE_RATE, piece)
                recognizer.decode_stream(stream)
                text = stream.result.text.strip()
            if unfinished:
                _finished[key] = text
            parts.append(text)
        if not unfinished:
            _finished.clear()
    return " ".join(p for p in parts if p)
