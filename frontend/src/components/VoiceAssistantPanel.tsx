"use client";

import React, { useEffect, useRef, useState } from "react";
import {
  Mic,
  Square,
  Volume2,
  Loader2,
  CheckCircle2,
  Play,
  Pause,
  ShieldAlert,
} from "lucide-react";
import { apiFetch, getApiBase } from "@/lib/api";
import { SafeMarkdown } from "@/lib/markdown";
import type { ChatResponse } from "@/lib/types";

type VoiceState = "idle" | "listening" | "transcribing" | "thinking" | "speaking";

export function VoiceAssistantPanel({
  token,
  onDataChanged,
}: {
  token: string;
  onDataChanged: () => void;
}) {
  const [voiceState, setVoiceState] = useState<VoiceState>("idle");
  const [recordingSeconds, setRecordingSeconds] = useState(0);
  const [micPermission, setMicPermission] = useState<"prompt" | "granted" | "denied">("prompt");
  const [transcript, setTranscript] = useState("");
  const [language, setLanguage] = useState<"auto" | "en" | "hi" | "mr">("auto");
  const [ttsSupport, setTtsSupport] = useState<Record<string, boolean>>({ en: true, hi: false, mr: false });
  const [voiceHistory, setVoiceHistory] = useState<{ conversation_id: string; title: string; language: string; updated_at: string }[]>([]);
  const [response, setResponse] = useState<ChatResponse | null>(null);
  const [voices, setVoices] = useState<{ id: string; name: string }[]>([]);
  const [selectedVoice, setSelectedVoice] = useState("");
  const [playbackSpeed, setPlaybackSpeed] = useState(1.0);
  const [isPlaying, setIsPlaying] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const chunksRef = useRef<Blob[]>([]);
  const timerRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const audioRef = useRef<HTMLAudioElement | null>(null);
  const waveCanvasRef = useRef<HTMLCanvasElement | null>(null);
  const analyserRef = useRef<AnalyserNode | null>(null);
  const audioCtxRef = useRef<AudioContext | null>(null);
  const waveRafRef = useRef<number>(0);

  useEffect(() => {
    apiFetch<{ voices: { id: string; name: string }[]; tts_language_support?: Record<string, boolean> }>("/api/voice/voices", {}, token)
      .then((res) => {
        const list = res.voices || [];
        setVoices(list);
        if (list[0]) setSelectedVoice(list[0].id);
        if (res.tts_language_support) setTtsSupport(res.tts_language_support);
      })
      .catch(() => {});

    apiFetch<{ conversations: { conversation_id: string; title: string; language: string; updated_at: string }[] }>("/api/voice/history", {}, token)
      .then((res) => setVoiceHistory(res.conversations || []))
      .catch(() => {});

    if (navigator.permissions?.query) {
      navigator.permissions
        .query({ name: "microphone" as PermissionName })
        .then((status) => {
          if (status.state === "granted" || status.state === "denied") {
            setMicPermission(status.state);
          }
        })
        .catch(() => {});
    }

    return () => {
      if (timerRef.current) clearInterval(timerRef.current);
      if (waveRafRef.current) cancelAnimationFrame(waveRafRef.current);
      audioCtxRef.current?.close().catch(() => {});
    };
  }, [token]);

  useEffect(() => {
    if (audioRef.current) {
      audioRef.current.playbackRate = playbackSpeed;
    }
  }, [playbackSpeed]);

  function drawIdleWave() {
    const canvas = waveCanvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    ctx.strokeStyle = "rgba(148, 163, 184, 0.35)";
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.moveTo(0, canvas.height / 2);
    ctx.lineTo(canvas.width, canvas.height / 2);
    ctx.stroke();
  }

  useEffect(() => {
    drawIdleWave();
  }, []);

  function startWaveformLoop(stream: MediaStream) {
    try {
      const AudioCtx = window.AudioContext || (window as unknown as { webkitAudioContext: typeof AudioContext }).webkitAudioContext;
      const actx = new AudioCtx();
      audioCtxRef.current = actx;
      const source = actx.createMediaStreamSource(stream);
      const analyser = actx.createAnalyser();
      analyser.fftSize = 256;
      source.connect(analyser);
      analyserRef.current = analyser;

      const dataArray = new Uint8Array(analyser.frequencyBinCount);
      const draw = () => {
        const canvas = waveCanvasRef.current;
        const ctx = canvas?.getContext("2d");
        if (!canvas || !ctx || !analyserRef.current) return;
        analyserRef.current.getByteTimeDomainData(dataArray);
        ctx.clearRect(0, 0, canvas.width, canvas.height);
        ctx.lineWidth = 2.2;
        ctx.strokeStyle = "#38bdf8";
        ctx.beginPath();
        const sliceWidth = canvas.width / dataArray.length;
        let x = 0;
        for (let i = 0; i < dataArray.length; i++) {
          const v = dataArray[i] / 128.0;
          const y = (v * canvas.height) / 2;
          if (i === 0) ctx.moveTo(x, y);
          else ctx.lineTo(x, y);
          x += sliceWidth;
        }
        ctx.lineTo(canvas.width, canvas.height / 2);
        ctx.stroke();
        waveRafRef.current = requestAnimationFrame(draw);
      };
      waveRafRef.current = requestAnimationFrame(draw);
    } catch {
      // fallback silently if Web Audio analyser unavailable
    }
  }

  function stopWaveformLoop() {
    if (waveRafRef.current) cancelAnimationFrame(waveRafRef.current);
    analyserRef.current = null;
    audioCtxRef.current?.close().catch(() => {});
    audioCtxRef.current = null;
    drawIdleWave();
  }

  async function startRecording() {
    setError(null);
    if (!navigator.mediaDevices?.getUserMedia) {
      setError("Browser microphone capture is unavailable here. Use the transcription box or upload an audio clip.");
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      setMicPermission("granted");
      chunksRef.current = [];
      const recorder = new MediaRecorder(stream);
      mediaRecorderRef.current = recorder;

      startWaveformLoop(stream);

      recorder.ondataavailable = (e) => {
        if (e.data.size > 0) chunksRef.current.push(e.data);
      };
      recorder.onstop = async () => {
        stream.getTracks().forEach((t) => t.stop());
        stopWaveformLoop();
        const blob = new Blob(chunksRef.current, { type: recorder.mimeType || "audio/webm" });
        await uploadForTranscription(blob, "recording.webm");
      };

      recorder.start();
      setVoiceState("listening");
      setRecordingSeconds(0);
      timerRef.current = setInterval(() => setRecordingSeconds((s) => s + 1), 1000);
    } catch (err) {
      setMicPermission("denied");
      setVoiceState("idle");
      setError(
        err instanceof Error
          ? `Microphone permission error: ${err.message}. Check browser permissions or upload/type your prompt below.`
          : "Microphone access denied.",
      );
    }
  }

  function stopRecording() {
    if (timerRef.current) {
      clearInterval(timerRef.current);
      timerRef.current = null;
    }
    mediaRecorderRef.current?.stop();
  }

  async function uploadForTranscription(blob: Blob, filename: string) {
    setVoiceState("transcribing");
    setError(null);
    try {
      const fd = new FormData();
      fd.append("file", blob, filename);
      fd.append("language", language);
      const res = await apiFetch<{ transcript: string; language?: string }>("/api/voice/transcribe", { method: "POST", body: fd }, token);
      setTranscript(res.transcript);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Local Whisper transcription failed.");
    } finally {
      setVoiceState("idle");
    }
  }

  async function executeVoiceTurn(confirmTicket = false) {
    if (!transcript.trim()) return;
    setVoiceState("thinking");
    setError(null);
    try {
      const res = await apiFetch<ChatResponse>(
        "/api/voice/respond",
        {
          method: "POST",
          body: JSON.stringify({
            transcript,
            conversation_id: response?.conversation_id || null,
            language,
            confirm_ticket: confirmTicket,
            pending_ticket_draft: confirmTicket ? response?.pending_confirmation : null,
            generate_audio: true,
            speech_rate: Math.round(175 * playbackSpeed),
            voice_id: selectedVoice || undefined,
          }),
        },
        token,
      );
      setResponse(res);
      onDataChanged();
      if (res.audio_url && audioRef.current) {
        audioRef.current.src = `${getApiBase()}${res.audio_url}`;
        audioRef.current.playbackRate = playbackSpeed;
        audioRef.current.play().catch(() => {});
      } else {
        setVoiceState("idle");
      }
    } catch (err) {
      setVoiceState("idle");
      setError(err instanceof Error ? err.message : "Voice agent request failed.");
    }
  }

  const orbClasses: Record<VoiceState, string> = {
    idle: "from-slate-500/40 via-blue-500/40 to-indigo-500/40 scale-100",
    listening: "from-cyan-400 via-blue-500 to-emerald-400 scale-110 animate-pulse shadow-cyan-500/40",
    transcribing: "from-indigo-400 via-violet-500 to-blue-500 scale-105 animate-pulse",
    thinking: "from-violet-500 via-fuchsia-500 to-blue-500 scale-105 animate-pulse shadow-violet-500/40",
    speaking: "from-emerald-400 via-cyan-500 to-blue-600 scale-110 animate-pulse shadow-emerald-500/40",
  };

  const formattedTimer = `${String(Math.floor(recordingSeconds / 60)).padStart(2, "0")}:${String(
    recordingSeconds % 60,
  ).padStart(2, "0")}`;

  return (
    <div className="space-y-6">
      <div className="rounded-3xl glass-panel p-6 space-y-6 shadow-lg">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="font-semibold text-lg">Immersive Voice Assistant</h2>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Local faster-whisper STT + identical LangGraph security guardrails + local WAV TTS
            </p>
          </div>
          <div className="flex items-center gap-2 text-xs">
            <span className="px-3 py-1 rounded-full glass-panel">
              Mic: <strong className="capitalize">{micPermission}</strong>
            </span>
            <span className="px-3 py-1 rounded-full bg-blue-500/10 text-blue-600 dark:text-cyan-300 font-medium capitalize">
              State: {voiceState}
            </span>
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-12 gap-6 items-center">
          <div className="md:col-span-4 flex flex-col items-center justify-center py-4 space-y-3">
            <div className="relative flex items-center justify-center">
              <div
                className={`w-28 h-28 rounded-full bg-gradient-to-br shadow-2xl transition-all duration-300 flex items-center justify-center ${orbClasses[voiceState]}`}
              >
                <div className="w-20 h-20 rounded-full bg-slate-950/75 backdrop-blur-md flex items-center justify-center text-white">
                  {voiceState === "listening" ? (
                    <Mic className="w-8 h-8 text-cyan-300" />
                  ) : voiceState === "thinking" || voiceState === "transcribing" ? (
                    <Loader2 className="w-8 h-8 animate-spin text-violet-300" />
                  ) : (
                    <Volume2 className="w-8 h-8 text-blue-300" />
                  )}
                </div>
              </div>
            </div>
            <p className="text-xs font-mono text-slate-500">
              {voiceState === "listening" ? `Recording ${formattedTimer}` : `Status: ${voiceState}`}
            </p>
          </div>

          <div className="md:col-span-8 space-y-4">
            <div className="rounded-2xl bg-slate-950/5 dark:bg-slate-950/60 border border-slate-200/60 dark:border-slate-800 p-3">
              <p className="text-[11px] font-medium text-slate-500 mb-1">Live Microphone Waveform</p>
              <canvas ref={waveCanvasRef} width={560} height={68} className="w-full h-16" />
            </div>

            <div className="flex flex-wrap items-center gap-2.5">
              {voiceState !== "listening" ? (
                <button
                  type="button"
                  onClick={startRecording}
                  disabled={voiceState === "transcribing" || voiceState === "thinking"}
                  className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-gradient-to-r from-blue-600 to-indigo-600 text-white text-sm font-medium shadow-md"
                >
                  <Mic className="w-4 h-4" />
                  Start Recording
                </button>
              ) : (
                <button
                  type="button"
                  onClick={stopRecording}
                  className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-rose-600 hover:bg-rose-700 text-white text-sm font-medium"
                >
                  <Square className="w-4 h-4" />
                  Stop ({formattedTimer})
                </button>
              )}

              <label className="text-xs px-3.5 py-2.5 rounded-xl glass-panel cursor-pointer hover:bg-slate-200/50 dark:hover:bg-slate-800/60">
                Upload Audio Clip
                <input
                  type="file"
                  accept=".wav,.webm,.mp3,.ogg,.m4a"
                  className="hidden"
                  onChange={(e) => {
                    const file = e.target.files?.[0];
                    if (file) uploadForTranscription(file, file.name);
                  }}
                />
              </label>

              <select
                aria-label="Voice language"
                value={language}
                onChange={(e) => setLanguage(e.target.value as "auto" | "en" | "hi" | "mr")}
                className="text-xs rounded-xl glass-panel px-3 py-2"
              >
                <option value="auto">Lang: Auto</option>
                <option value="en">English (STT+TTS)</option>
                <option value="hi">Hindi ({ttsSupport.hi ? "STT+TTS" : "STT+Text"})</option>
                <option value="mr">Marathi ({ttsSupport.mr ? "STT+TTS" : "STT+Text"})</option>
              </select>

              {voices.length > 0 && (
                <select
                  aria-label="Voice selection"
                  value={selectedVoice}
                  onChange={(e) => setSelectedVoice(e.target.value)}
                  className="text-xs rounded-xl glass-panel px-3 py-2 max-w-[200px]"
                >
                  {voices.map((v) => (
                    <option key={v.id} value={v.id}>
                      {v.name}
                    </option>
                  ))}
                </select>
              )}

              <select
                aria-label="Playback speed"
                value={playbackSpeed}
                onChange={(e) => setPlaybackSpeed(Number(e.target.value))}
                className="text-xs rounded-xl glass-panel px-3 py-2"
              >
                <option value={0.85}>0.85x</option>
                <option value={1}>1.0x</option>
                <option value={1.25}>1.25x</option>
                <option value={1.5}>1.5x</option>
              </select>
            </div>
          </div>
        </div>

        <div className="space-y-2">
          <label className="block text-xs font-semibold uppercase tracking-wider text-slate-500">
            Transcription Preview
          </label>
          <textarea
            rows={3}
            value={transcript}
            onChange={(e) => setTranscript(e.target.value)}
            placeholder="Record audio or type a voice test prompt (e.g. 'What is my leave balance?')..."
            className="w-full rounded-2xl border border-slate-300/80 dark:border-slate-700/80 bg-white/70 dark:bg-slate-950/70 p-3.5 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500"
          />
          <div className="flex justify-end">
            <button
              type="button"
              disabled={!transcript.trim() || voiceState === "thinking" || voiceState === "transcribing"}
              onClick={() => executeVoiceTurn(false)}
              className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl bg-emerald-600 hover:bg-emerald-700 disabled:opacity-50 text-white text-sm font-medium"
            >
              {voiceState === "thinking" ? <Loader2 className="w-4 h-4 animate-spin" /> : <Volume2 className="w-4 h-4" />}
              {voiceState === "thinking" ? "Processing & Synthesizing..." : "Run Voice Agent & Speak"}
            </button>
          </div>
        </div>

        {error && (
          <div className="rounded-xl border border-red-300/70 dark:border-red-900 bg-red-500/10 px-4 py-3 text-xs text-red-600 dark:text-red-300">
            {error}
          </div>
        )}
      </div>

      {response && (
        <div className="rounded-3xl glass-panel p-6 space-y-4 shadow-lg">
          <div className="flex items-center justify-between flex-wrap gap-2">
            <h3 className="font-semibold text-base">Voice Assistant Response</h3>
            <div className="flex items-center gap-2 text-xs">
              {response.blocked && (
                <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-amber-500/15 text-amber-600 dark:text-amber-300 font-medium">
                  <ShieldAlert className="w-3.5 h-3.5" />
                  Blocked by Guardrail
                </span>
              )}
              {response.tools_used.length > 0 && (
                <span className="px-2.5 py-1 rounded-full bg-blue-500/15 text-blue-600 dark:text-cyan-300">
                  MCP: {response.tools_used.join(", ")}
                </span>
              )}
              <span className="px-2.5 py-1 rounded-full bg-slate-500/10">{response.latency_ms} ms</span>
            </div>
          </div>

          <SafeMarkdown content={response.reply} />

          {response.tts_note && (
            <div className="rounded-xl bg-amber-500/10 border border-amber-400/40 px-3 py-2 text-xs text-amber-700 dark:text-amber-300">
              {response.tts_note}
            </div>
          )}

          {response.pending_confirmation && (
            <button
              type="button"
              onClick={() => executeVoiceTurn(true)}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-medium"
            >
              <CheckCircle2 className="w-3.5 h-3.5" />
              Confirm &amp; Create Ticket
            </button>
          )}

          <div className="pt-3 border-t border-slate-200/60 dark:border-slate-800/80 flex flex-wrap items-center gap-3">
            <button
              type="button"
              disabled={!response.audio_url}
              onClick={() => {
                if (!audioRef.current) return;
                if (isPlaying) audioRef.current.pause();
                else audioRef.current.play().catch(() => {});
              }}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl glass-panel text-xs font-medium"
            >
              {isPlaying ? <Pause className="w-3.5 h-3.5" /> : <Play className="w-3.5 h-3.5" />}
              {isPlaying ? "Pause" : "Play Audio"}
            </button>
            <audio
              ref={audioRef}
              controls
              onPlay={() => {
                setIsPlaying(true);
                setVoiceState("speaking");
              }}
              onPause={() => {
                setIsPlaying(false);
                setVoiceState("idle");
              }}
              onEnded={() => {
                setIsPlaying(false);
                setVoiceState("idle");
              }}
              src={response.audio_url ? `${getApiBase()}${response.audio_url}` : undefined}
              className="flex-1 min-w-[220px]"
            />
          </div>
        </div>
      )}

      {voiceHistory.length > 0 && (
        <div className="rounded-3xl glass-panel p-6 space-y-3">
          <h3 className="font-semibold text-sm">Recent Voice Sessions</h3>
          <div className="space-y-2 text-xs">
            {voiceHistory.slice(0, 5).map((vh) => (
              <div key={vh.conversation_id} className="flex items-center justify-between p-2.5 rounded-xl bg-slate-500/5 border border-slate-200/50 dark:border-slate-800">
                <span className="font-medium truncate">{vh.title}</span>
                <span className="font-mono text-slate-500 shrink-0">{vh.language} &bull; {vh.updated_at}</span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
