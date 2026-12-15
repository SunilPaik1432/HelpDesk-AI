"""Local multilingual Whisper speech-to-text (English, Hindi, Marathi) via faster-whisper."""

import re
import threading
import wave
from pathlib import Path
from typing import Any, Optional

import av
import numpy as np

from app.config import get_settings


class SpeechToTextError(RuntimeError):
    """Raised when local audio transcription fails."""


_MODEL_LOCK = threading.Lock()
_MODEL_CACHE: dict[str, Any] = {}
SUPPORTED_STT_LANGUAGES = {"en", "hi", "mr"}


def _get_whisper_model():
    settings = get_settings()
    key = f"{settings.whisper_model_size}:{settings.whisper_device}"
    with _MODEL_LOCK:
        if key not in _MODEL_CACHE:
            from faster_whisper import WhisperModel

            _MODEL_CACHE[key] = WhisperModel(
                settings.whisper_model_size,
                device=settings.whisper_device,
                compute_type="int8",
            )
        return _MODEL_CACHE[key]


def _decode_to_16k_mono_float32(audio_path: Path) -> np.ndarray:
    """Decode WAV/WebM/MP3/OGG/M4A into 16kHz mono float32 PCM."""
    if audio_path.suffix.lower() == ".wav":
        with wave.open(str(audio_path), "rb") as wf:
            channels = wf.getnchannels()
            sample_width = wf.getsampwidth()
            src_rate = wf.getframerate()
            raw_frames = wf.readframes(wf.getnframes())
        if sample_width == 2:
            audio = np.frombuffer(raw_frames, dtype=np.int16).astype(np.float32) / 32768.0
        elif sample_width == 4:
            audio = np.frombuffer(raw_frames, dtype=np.int32).astype(np.float32) / 2147483648.0
        else:
            audio = np.frombuffer(raw_frames, dtype=np.uint8).astype(np.float32) / 128.0 - 1.0
        if channels > 1:
            audio = audio.reshape(-1, channels).mean(axis=1)
        if src_rate != 16000 and len(audio) > 0:
            target_len = max(1, int(round(len(audio) * 16000 / src_rate)))
            x_old = np.linspace(0.0, 1.0, num=len(audio), endpoint=False)
            x_new = np.linspace(0.0, 1.0, num=target_len, endpoint=False)
            audio = np.interp(x_new, x_old, audio).astype(np.float32)
        return audio

    resampler = av.AudioResampler(format="flt", layout="mono", rate=16000)
    chunks: list[np.ndarray] = []
    with av.open(str(audio_path), mode="r") as container:
        audio_stream = next((s for s in container.streams if s.type == "audio"), None)
        if audio_stream is None:
            raise SpeechToTextError("No audio stream found in uploaded file.")
        for frame in container.decode(audio_stream):
            for resampled in resampler.resample(frame):
                arr = resampled.to_ndarray().reshape(-1).astype(np.float32)
                if arr.size:
                    chunks.append(arr)
    for flushed in resampler.resample(None):
        arr = flushed.to_ndarray().reshape(-1).astype(np.float32)
        if arr.size:
            chunks.append(arr)
    return np.concatenate(chunks) if chunks else np.zeros(0, dtype=np.float32)


def _normalize_transcript(text: str) -> str:
    cleaned = re.sub(r"\s+", " ", (text or "")).strip()
    if cleaned and cleaned[0].isascii() and cleaned[0].isalpha():
        cleaned = cleaned[0].upper() + cleaned[1:]
    return cleaned


def transcribe_audio_file(audio_path: Path, language: Optional[str] = None) -> dict[str, Any]:
    """Transcribe audio locally via faster-whisper with optional manual language ('en','hi','mr')."""
    if not audio_path.exists() or audio_path.stat().st_size == 0:
        raise SpeechToTextError("Audio file is missing or empty.")

    lang_arg = language.strip().lower() if language and language.strip().lower() in SUPPORTED_STT_LANGUAGES else None

    try:
        audio_pcm = _decode_to_16k_mono_float32(audio_path)
        if audio_pcm.size == 0:
            raise SpeechToTextError("Decoded audio contains no samples.")
        model = _get_whisper_model()
        segments, info = model.transcribe(audio_pcm, beam_size=1, vad_filter=True, language=lang_arg)
        text_parts = [seg.text.strip() for seg in segments if seg.text and seg.text.strip()]
        transcript = _normalize_transcript(" ".join(text_parts))
        return {
            "transcript": transcript,
            "language": getattr(info, "language", lang_arg or "en"),
            "language_probability": round(float(getattr(info, "language_probability", 0.0) or 0.0), 3),
            "duration_seconds": round(float(getattr(info, "duration", 0.0) or 0.0), 2),
        }
    except SpeechToTextError:
        raise
    except Exception as exc:
        raise SpeechToTextError(f"Local Whisper transcription failed: {exc}") from exc
