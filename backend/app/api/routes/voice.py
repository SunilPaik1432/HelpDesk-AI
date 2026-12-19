"""Multilingual voice assistant routes: Whisper STT, LangGraph guardrails, and local TTS."""

import asyncio
import hmac
import time
import uuid
from pathlib import Path
from typing import Any, Optional
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, StrictBool

from app.agent.graph import run_helpdesk_agent
from app.api.cache import api_cache
from app.api.deps import enforce_rate_limit, get_current_user
from app.api.routes.chat import load_conversation_history, persist_turn
from app.config import AUDIO_DIR, UPLOADS_DIR, get_settings
from app.db.connection import db_session
from app.security.auth import AuthenticatedUser
from app.security.guardrails import detect_text_language
from app.voice.stt import SpeechToTextError, transcribe_audio_file
from app.voice.tts import (
    TextToSpeechError,
    get_tts_language_support,
    list_local_voices,
    synthesize_speech_to_wav,
)

router = APIRouter(prefix="/api/voice", tags=["voice"])

ALLOWED_AUDIO_EXTS = {".wav", ".webm", ".mp3", ".ogg", ".m4a"}
MAX_AUDIO_BYTES = 15 * 1024 * 1024


class VoiceRespondRequest(BaseModel):
    transcript: str = Field(..., min_length=1, max_length=2000)
    conversation_id: Optional[str] = Field(default=None, max_length=64)
    language: Optional[str] = Field(default="auto", pattern="^(auto|en|hi|mr)$")
    provider: Optional[str] = Field(default=None, max_length=32)
    confirm_ticket: StrictBool = False
    pending_ticket_draft: Optional[dict[str, Any]] = None
    idempotency_key: Optional[str] = Field(default=None, max_length=128)
    generate_audio: bool = True
    speech_rate: Optional[int] = Field(default=None, ge=90, le=320)
    voice_id: Optional[str] = Field(default=None, max_length=240)


class TTSRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=1200)
    speech_rate: Optional[int] = Field(default=None, ge=90, le=320)
    voice_id: Optional[str] = Field(default=None, max_length=240)
    language: str = Field(default="en", pattern="^(en|hi|mr)$")


@router.get("/voices")
async def get_available_voices(user: AuthenticatedUser = Depends(get_current_user)) -> dict:
    """List actually installed local TTS voices and supported TTS/STT languages."""
    voices = await asyncio.to_thread(list_local_voices)
    tts_support = await asyncio.to_thread(get_tts_language_support)
    return {
        "voices": voices,
        "stt_languages": ["en", "hi", "mr"],
        "tts_language_support": tts_support,
    }


@router.get("/history")
async def get_voice_history(user: AuthenticatedUser = Depends(get_current_user)) -> dict:
    """Return voice conversation history scoped strictly to the authenticated employee."""
    with db_session(register_vec=False) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT c.conversation_id, c.title, c.language, c.updated_at::text AS updated_at,
                       COUNT(m.id)::int AS message_count
                FROM conversations c
                LEFT JOIN conversation_messages m ON m.conversation_id = c.conversation_id
                WHERE c.employee_id = %s AND c.channel = 'voice'
                GROUP BY c.conversation_id
                ORDER BY c.updated_at DESC
                LIMIT 25
                """,
                (user.employee_id,),
            )
            rows = list(cur.fetchall())
    return {"conversations": rows}


@router.post("/transcribe")
async def transcribe_voice(
    file: UploadFile = File(...),
    language: Optional[str] = Form(default="auto"),
    user: AuthenticatedUser = Depends(enforce_rate_limit),
) -> dict:
    """Transcribe microphone audio locally via multilingual faster-whisper."""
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
        lang_hint = None if (not language or language == "auto") else language
        result = await asyncio.to_thread(transcribe_audio_file, tmp_path, lang_hint)
        if not result.get("transcript"):
            raise HTTPException(status_code=422, detail="No speech detected in audio recording.")
        return result
    except SpeechToTextError:
        raise HTTPException(status_code=500, detail="Audio transcription failed.") from None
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
    """Execute identical LangGraph agent & guardrails for multilingual voice input + TTS."""
    conv_id = payload.conversation_id or f"voice-{uuid.uuid4().hex[:12]}"
    try:
        history = load_conversation_history(conv_id, user.employee_id)
    except HTTPException:
        raise
    except Exception:
        history = []

    lang_override = (
        payload.language
        if payload.language and payload.language != "auto"
        else detect_text_language(payload.transcript)
    )

    agent_result = await run_helpdesk_agent(
        user=user,
        message=payload.transcript,
        conversation_id=conv_id,
        history=history,
        channel="voice",
        language_override=lang_override,
        provider_override=payload.provider,
        confirm_ticket=payload.confirm_ticket,
        pending_ticket_draft=payload.pending_ticket_draft,
        idempotency_key=payload.idempotency_key,
    )

    try:
        persist_turn(
            conv_id,
            user.employee_id,
            payload.transcript,
            agent_result,
            channel="voice",
            language=agent_result.get("language", lang_override),
        )
    except HTTPException:
        raise
    except Exception:
        pass
    api_cache.invalidate_namespaces("overview", "analytics")

    audio_url = None
    tts_note = None
    if payload.generate_audio and agent_result.get("reply"):
        reply_lang = agent_result.get("language", "en")
        try:
            wav_path = await asyncio.to_thread(
                synthesize_speech_to_wav,
                agent_result["reply"],
                payload.speech_rate,
                payload.voice_id,
                reply_lang,
            )
            audio_url = _audio_url(wav_path.name)
        except TextToSpeechError as exc:
            audio_url = None
            tts_note = str(exc)

    return {
        "transcript": payload.transcript,
        **agent_result,
        "audio_url": audio_url,
        "tts_note": tts_note,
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
            payload.language,
        )
        return {"audio_url": _audio_url(wav_path.name)}
    except TextToSpeechError as exc:
        raise HTTPException(status_code=422, detail=str(exc))


def _audio_signature(filename: str, expires: int) -> str:
    key = get_settings().auth_secret_key.encode()
    return hmac.digest(key, f"voice:{expires}:{filename}".encode(), "sha256").hex()


def _audio_url(filename: str) -> str:
    # Native audio elements cannot attach the API's Authorization header.
    expires = int(time.time()) + 900
    return f"/api/voice/audio/{filename}?expires={expires}&sig={_audio_signature(filename, expires)}"


@router.get("/audio/{filename}")
async def get_audio(filename: str, expires: int = 0, sig: str = "") -> FileResponse:
    """Serve synthesized WAV audio files safely."""
    safe_name = Path(filename).name
    if safe_name != filename or not safe_name.endswith(".wav"):
        raise HTTPException(status_code=400, detail="Invalid audio filename.")
    if expires <= time.time() or not hmac.compare_digest(sig.encode(), _audio_signature(filename, expires).encode()):
        raise HTTPException(status_code=403, detail="Invalid or expired audio link.")
    target = AUDIO_DIR / safe_name
    if not target.exists():
        raise HTTPException(status_code=404, detail="Audio file not found.")
    return FileResponse(path=str(target), media_type="audio/wav", filename=safe_name,
                        headers={"Cache-Control": "private, no-store"})
