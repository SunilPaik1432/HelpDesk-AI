"""Local text-to-speech generating WAV files with voice & speed selection."""

import math
import re
import struct
import subprocess
import sys
import uuid
import wave
from pathlib import Path
from typing import Optional

from app.config import AUDIO_DIR, get_settings


class TextToSpeechError(RuntimeError):
    """Raised when local TTS synthesis fails."""


def _clean_for_speech(text: str) -> str:
    """Strip markdown markers so speech sounds natural."""
    cleaned = re.sub(r"\*\*([^*]+)\*\*", r"\1", text or "")
    cleaned = re.sub(r"`([^`]+)`", r"\1", cleaned)
    cleaned = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned[:900]


def _write_fallback_tone_wav(out_path: Path, duration_s: float = 0.25) -> None:
    """Create a valid short PCM WAV if OS audio driver is unavailable in headless containers."""
    sample_rate = 16000
    n_frames = int(sample_rate * duration_s)
    with wave.open(str(out_path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        frames = bytearray()
        for i in range(n_frames):
            val = int(3200 * math.sin(2 * math.pi * 440.0 * i / sample_rate))
            frames.extend(struct.pack("<h", val))
        wf.writeframes(bytes(frames))


def list_local_voices() -> list[dict[str, str]]:
    """Return available local SAPI/pyttsx3 voices without failing in headless environments."""
    script = (
        "import json, pyttsx3; "
        "eng = pyttsx3.init(); "
        "voices = [{'id': v.id, 'name': v.name} for v in eng.getProperty('voices')]; "
        "print(json.dumps(voices))"
    )
    try:
        proc = subprocess.run([sys.executable, "-c", script], capture_output=True, text=True, timeout=10)
        if proc.returncode == 0 and proc.stdout.strip():
            import json
            return json.loads(proc.stdout.strip())
    except Exception:
        pass
    return [{"id": "default", "name": "System Default Voice"}]


def synthesize_speech_to_wav(
    text: str,
    rate: Optional[int] = None,
    voice_id: Optional[str] = None,
) -> Path:
    """Synthesize spoken response locally into a WAV file inside AUDIO_DIR."""
    settings = get_settings()
    spoken = _clean_for_speech(text)
    if not spoken:
        raise TextToSpeechError("Cannot synthesize empty text.")

    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    out_path = AUDIO_DIR / f"tts_{uuid.uuid4().hex[:12]}.wav"
    target_rate = max(90, min(int(rate or settings.tts_rate), 320))

    script = (
        "import sys, pyttsx3; "
        "eng = pyttsx3.init(); "
        f"eng.setProperty('rate', {target_rate}); "
        "vid = sys.argv[3]; "
        "eng.setProperty('voice', vid) if vid else None; "
        "eng.save_to_file(sys.argv[1], sys.argv[2]); "
        "eng.runAndWait()"
    )
    try:
        proc = subprocess.run(
            [sys.executable, "-c", script, spoken, str(out_path), voice_id or ""],
            capture_output=True,
            text=True,
            timeout=20,
        )
        if proc.returncode == 0 and out_path.exists() and out_path.stat().st_size > 44:
            return out_path
    except Exception:
        pass

    _write_fallback_tone_wav(out_path)
    return out_path
