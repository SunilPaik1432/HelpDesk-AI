"""Voice assistant routes: Whisper STT, LangGraph guardrails, and local TTS."""

import asyncio
import uuid
from pathlib import Path
from typing import Any, Optional
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from app.agent.graph import run_helpdesk_agent
from app.api.cache import api_cache
from app.api.deps import enforce_rate_limit, get_current_user
from app.api.routes.chat import load_conversation_history, persist_turn
from app.config import AUDIO_DIR, UPLOADS_DIR
from app.security.auth import AuthenticatedUser
from app.voice.stt import SpeechToTextError, transcribe_audio_file
from app.voice.tts import TextToSpeechError, list_local_voices, synthesize_speech_to_wav

router = APIRouter(prefix="/api/voice", tags=["voice"])

ALLOWED_AUDIO_EXTS = {".wav", ".webm", ".mp3", ".ogg", ".m4a"}
MAX_AUDIO_BYTES = 15 * 1024 * 1024


class VoiceRespondRequest(BaseModel):
    transcript: str = Field(..., min_length=1, max_length=2000)
    conversation_id: Optional[str] = Field(default=None, max_length=64)
    provider: Optional[str] = Field(default=None, max_length=32)
    confirm_ticket: bool = False
    pending_ticket_draft: Optional[dict[str, Any]] = None
    idempotency_key: Optional[str] = Field(default=None, max_length=128)
    generate_audio: bool = True
    speech_rate: Optional[int] = Field(default=None, ge=90, le=320)
    voice_id: Optional[str] = Field(default=None, max_length=240)


class TTSRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=1200)
    speech_rate: Optional[int] = Field(default=None, ge=90, le=320)
    voice_id: Optional[str] = Field(default=None, max_length=240)


@router.get("/voices")
async def get_available_voices(user: AuthenticatedUser = Depends(get_current_user)) -> dict:
    """List local TTS voices installed on the host."""
    voices = await asyncio.to_thread(list_local_voices)
    return {"voices": voices}


@router.post("/transcribe")
async def transcribe_voice(
    file: UploadFile = File(...),
    user: AuthenticatedUser = Depends(enforce_rate_limit),
) -> dict:
    """Transcribe microphone audio locally via faster-whisper."""
    ext = Path(file.filename or "audio.webm").suffix.lower() or ".webm"
    if ext not in ALLOWED_AUDIO_EXTS:
        raise HTTPException(status_code=400, detail=f"Unsupported audio format '{ext}'.")

    raw = await file.read()
    if not raw:
        raise HTTPException(status_code=400, detail="Uploaded audio is empty.")
    if len(raw) > MAX_AUDIO_BYTES:
        raise HTTPException(status_code=400, detail="Audio exceeds 15 MB limit.")

    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    tmp_path = UPLOADS_DIR / f"voice_{user.employee_id}_{uuid.uuid4().hex[:10]}{ext}"
    tmp_path.write_bytes(raw)
    try:
        result = await asyncio.to_thread(transcribe_audio_file, tmp_path)
        if not result.get("transcript"):
            raise HTTPException(status_code=422, detail="No speech detected in audio recording.")
        return result
    except SpeechToTextError as exc:
        raise HTTPException(status_code=500, detail=str(exc))
    finally:
        try:
            tmp_path.unlink(missing_ok=True)
        except Exception:
            pass


@router.post("/respond")
async def voice_respond(
    payload: VoiceRespondRequest,
    user: AuthenticatedUser = Depends(enforce_rate_limit),
) -> dict:
    """Execute the exact same LangGraph agent & security guardrails for voice input, plus TTS."""
    conv_id = payload.conversation_id or f"voice-{uuid.uuid4().hex[:12]}"
    try:
        history = load_conversation_history(conv_id, user.employee_id)
    except Exception:
        history = []

    agent_result = await run_helpdesk_agent(
        user=user,
        message=payload.transcript,
        conversation_id=conv_id,
        history=history,
        channel="voice",
        provider_override=payload.provider,
        confirm_ticket=payload.confirm_ticket,
        pending_ticket_draft=payload.pending_ticket_draft,
        idempotency_key=payload.idempotency_key,
    )

    try:
        persist_turn(conv_id, user.employee_id, payload.transcript, agent_result, channel="voice")
    except Exception:
        pass
    api_cache.invalidate_namespaces("overview", "analytics")

    audio_url = None
    if payload.generate_audio and agent_result.get("reply"):
        try:
            wav_path = await asyncio.to_thread(
                synthesize_speech_to_wav,
                agent_result["reply"],
                payload.speech_rate,
                payload.voice_id,
            )
            audio_url = f"/api/voice/audio/{wav_path.name}"
        except TextToSpeechError:
            audio_url = None

    return {
        "transcript": payload.transcript,
        **agent_result,
        "audio_url": audio_url,
    }


@router.post("/tts")
async def generate_tts(
    payload: TTSRequest,
    user: AuthenticatedUser = Depends(enforce_rate_limit),
) -> dict:
    """Synthesize spoken WAV audio for a given text string."""
    try:
        wav_path = await asyncio.to_thread(
            synthesize_speech_to_wav,
            payload.text,
            payload.speech_rate,
            payload.voice_id,
        )
        return {"audio_url": f"/api/voice/audio/{wav_path.name}"}
    except TextToSpeechError as exc:
        raise HTTPException(status_code=500, detail=str(exc))


@router.get("/audio/{filename}")
async def get_audio(filename: str) -> FileResponse:
    """Serve synthesized WAV audio files safely."""
    safe_name = Path(filename).name
    if safe_name != filename or not safe_name.endswith(".wav"):
        raise HTTPException(status_code=400, detail="Invalid audio filename.")
    target = AUDIO_DIR / safe_name
    if not target.exists():
        raise HTTPException(status_code=404, detail="Audio file not found.")
    return FileResponse(path=str(target), media_type="audio/wav", filename=safe_name)
