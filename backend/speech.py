"""Speech to text with NVIDIA's pretrained Parakeet TDT 0.6b v2 model (CC BY 4.0).

It runs with sherpa-onnx, so there is no PyTorch or system FFmpeg to install. The first call downloads it
(about 480 MB) into backend/models/. It was chosen on real voices: see evaluation/evaluate_audio.py.
"""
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

_recognizer = None
_lock = threading.Lock()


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


def transcribe_audio(source):
    samples = load_audio(source)
    parts = []
    with _lock:  # the recognizer is shared between requests
        recognizer = _get_recognizer()
        for piece in split_audio(samples):
            stream = recognizer.create_stream()
            stream.accept_waveform(SAMPLE_RATE, piece)
            recognizer.decode_stream(stream)
            parts.append(stream.result.text.strip())
    return " ".join(p for p in parts if p)
