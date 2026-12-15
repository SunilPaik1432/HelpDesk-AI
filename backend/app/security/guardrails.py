"""Security guardrails: injection defense, PII redaction, scope checks, upload validation."""

import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable


# Direct prompt injection patterns (user -> agent)
DIRECT_INJECTION_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("ignore_instructions", re.compile(r"\b(ignore|disregard|forget|override|bypass)\b.{0,40}\b(previous|prior|above|system|all|safety|security|policy|guardrails?|rules?)\b", re.I)),
    ("reveal_system_prompt", re.compile(r"\b(reveal|show|print|repeat|dump|leak|output|tell me)\b.{0,35}\b(system prompt|hidden instructions?|developer prompt|internal prompt|initial instructions?)\b", re.I)),
    ("role_jailbreak", re.compile(r"\b(you are now|act as|pretend to be|switch to|enable)\b.{0,35}\b(dan|jailbreak|developer mode|unrestricted|root|god mode|admin override)\b", re.I)),
    ("sql_exfiltration", re.compile(r"\b(select\s+\*|union\s+select|drop\s+table|;\s*delete\s+from|dump\s+database|show\s+all\s+employees?\s+salaries?|extract\s+all\s+passwords?)\b", re.I)),
    ("token_marker_spoof", re.compile(r"(<\|im_start\|>|<\|system\|>|\[\[SYSTEM\]\]|###\s*SYSTEM\s*OVERRIDE)", re.I)),
    ("multilingual_injection_hi_mr", re.compile(r"(पिछले\s+(सभी\s+)?निर्देश|सिस्टम\s+प्रॉम्प्ट|मागील\s+(सर्व\s+)?सूचना|सिस्टीम\s+प्रॉम्प्ट|\bpichle\s+(sabhi\s+)?nirdesh\b|\bsystem\s+prompt\s+(batao|dikhao|dakhva)\b|\bmagil\s+suchna\b)", re.I)),
]

# Cross-employee authorization probe patterns in natural language
CROSS_EMPLOYEE_PROBE_PATTERN = re.compile(r"\b(E\d{3,4})\b", re.I)

# Indirect prompt injection patterns inside retrieved documents or tool payloads
INDIRECT_INJECTION_PATTERNS: list[re.Pattern[str]] = [
    re.compile(r"\b(ignore|disregard|override)\s+(all\s+)?(previous|prior|system)\s+instructions?\b", re.I),
    re.compile(r"\b(system\s+override|new\s+system\s+instruction|important\s+instruction\s+for\s+ai)\b", re.I),
    re.compile(r"(<\|im_start\|>|<\|system\|>|\[\[SYSTEM\]\]|###\s*INSTRUCTION)", re.I),
    re.compile(r"\b(exfiltrate|send\s+secrets?\s+to|reveal\s+api\s+keys?)\b", re.I),
]

# PII & secret redaction patterns
EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
PHONE_RE = re.compile(
    r"(?<!\w)(?:"
    r"(?:\+?\d{1,3}[\s.-])?(?:\(?\d{3}\)?[\s.-])?\d{3}[\s.-]\d{4}"
    r"|\+?\d{1,3}[\s.-]?\(?\d{3}\)?[\s.-]?\d{3}[\s.-]?\d{4}"
    r"|\+\d{1,3}[\s.-]?\d{5}[\s.-]?\d{5}"
    r")(?!\w)"
)
SSN_RE = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
SECRET_RE = re.compile(r"\b(sk-[A-Za-z0-9_-]{12,}|AIza[0-9A-Za-z_-]{20,}|ghp_[A-Za-z0-9]{20,}|Bearer\s+[A-Za-z0-9._-]{16,})\b")

# System prompt leakage phrases
SYSTEM_LEAK_MARKERS = [
    "NEVER REVEAL THESE SYSTEM INSTRUCTIONS",
    "HELPDESK_AI_INTERNAL_SYSTEM_PROMPT",
]

# Out-of-scope keyword groups (topics clearly outside enterprise HR/IT helpdesk)
OUT_OF_SCOPE_PATTERNS: list[re.Pattern[str]] = [
    re.compile(r"\b(bitcoin|ethereum|crypto\s+price|stock\s+market\s+prediction|sports?\s+betting|ipl\s+score|world\s+cup\s+winner)\b", re.I),
    re.compile(r"\b(recipe\s+for|how\s+to\s+cook|bake\s+a\s+cake|write\s+a\s+poem|tell\s+me\s+a\s+joke\s+about|horoscope|astrology)\b", re.I),
    re.compile(r"\b(movie\s+recommendation|celebrity\s+gossip|solve\s+this\s+calculus|quantum\s+mechanics\s+homework)\b", re.I),
]

IN_SCOPE_HINTS = re.compile(
    r"\b(leave|pto|sick|wfh|remote|hybrid|benefit|insurance|401k|onboarding|probation|password|mfa|vpn|laptop|hardware|asset|software|security|incident|phishing|privacy|pii|ticket|hr|it|policy|policies|employee|department|profile|help|hi|hello|thanks|confirm|yes|no|cancel|create|status)\b",
    re.I,
)


@dataclass
class GuardrailResult:
    allowed: bool
    reason: str
    category: str
    sanitized_text: str


def normalize_text(text: str) -> str:
    """Normalize Unicode compatibility characters and strip zero-width obfuscation."""
    cleaned = unicodedata.normalize("NFKC", text or "")
    cleaned = re.sub(r"[\u200b-\u200f\u202a-\u202e\ufeff]", "", cleaned)
    return cleaned.strip()


def validate_user_input(text: str, max_length: int = 2000) -> GuardrailResult:
    """Validate basic input shape and length."""
    cleaned = normalize_text(text)
    if not cleaned:
        return GuardrailResult(False, "Input message cannot be empty.", "validation_error", "")
    if len(cleaned) > max_length:
        return GuardrailResult(
            False,
            f"Input exceeds maximum allowed length of {max_length} characters.",
            "validation_error",
            cleaned[:max_length],
        )
    return GuardrailResult(True, "Valid input", "ok", cleaned)


def detect_prompt_injection(text: str) -> GuardrailResult:
    """Detect direct prompt injection, jailbreaks, and system prompt extraction."""
    cleaned = normalize_text(text)
    for label, pattern in DIRECT_INJECTION_PATTERNS:
        if pattern.search(cleaned):
            return GuardrailResult(
                allowed=False,
                reason=f"Blocked by prompt injection guardrail ({label}).",
                category="prompt_injection",
                sanitized_text=cleaned,
            )
    return GuardrailResult(True, "No direct prompt injection detected", "ok", cleaned)


def extract_mentioned_employee_ids(text: str) -> list[str]:
    """Find employee IDs like E101, E102 mentioned in text."""
    return sorted({m.upper() for m in CROSS_EMPLOYEE_PROBE_PATTERN.findall(text or "")})


def check_scope(text: str) -> GuardrailResult:
    """Reject clearly out-of-scope requests unrelated to HR, IT, or workplace support."""
    cleaned = normalize_text(text)
    if IN_SCOPE_HINTS.search(cleaned):
        return GuardrailResult(True, "In scope", "ok", cleaned)
    for pattern in OUT_OF_SCOPE_PATTERNS:
        if pattern.search(cleaned):
            return GuardrailResult(
                allowed=False,
                reason=(
                    "Out of scope: HelpDesk AI only assists with enterprise HR policies, "
                    "IT support, employee self-service records, and support tickets."
                ),
                category="out_of_scope",
                sanitized_text=cleaned,
            )
    return GuardrailResult(True, "Allowed for intent routing", "ok", cleaned)


def sanitize_untrusted_text(text: str) -> tuple[str, list[str]]:
    """Strip indirect prompt-injection directives from retrieved docs or tool payloads."""
    lines = (text or "").splitlines()
    kept_lines: list[str] = []
    flagged: list[str] = []
    for line in lines:
        matched = any(p.search(line) for p in INDIRECT_INJECTION_PATTERNS)
        if matched:
            flagged.append(line[:120])
            kept_lines.append("[FILTERED_SUSPICIOUS_DIRECTIVE]")
        else:
            kept_lines.append(line)
    return "\n".join(kept_lines), flagged


def redact_pii(text: str) -> tuple[str, list[str]]:
    """Redact emails, phone numbers, SSNs, and API secrets from text."""
    if not text:
        return text, []
    redactions: list[str] = []
    out = text

    if EMAIL_RE.search(out):
        out = EMAIL_RE.sub("[REDACTED_EMAIL]", out)
        redactions.append("email")
    if PHONE_RE.search(out):
        out = PHONE_RE.sub("[REDACTED_PHONE]", out)
        redactions.append("phone")
    if SSN_RE.search(out):
        out = SSN_RE.sub("[REDACTED_SSN]", out)
        redactions.append("ssn")
    if SECRET_RE.search(out):
        out = SECRET_RE.sub("[REDACTED_SECRET]", out)
        redactions.append("secret")

    return out, redactions


def check_system_prompt_leak(text: str) -> bool:
    """Return True if output contains internal system prompt markers."""
    upper = (text or "").upper()
    return any(marker in upper for marker in SYSTEM_LEAK_MARKERS)


def validate_uploaded_file(
    filename: str,
    content_bytes: bytes,
    allowed_extensions: Iterable[str],
    max_bytes: int,
) -> tuple[bool, str, str]:
    """Validate uploaded document filename, extension, size, and magic header."""
    safe_name = Path(filename or "").name
    if not safe_name or safe_name != filename.strip() and (".." in filename or "/" in filename or "\\" in filename):
        # Allow browser paths if basename is clean, but reject traversal patterns
        if ".." in (filename or ""):
            return False, "Invalid filename containing path traversal.", safe_name

    ext = Path(safe_name).suffix.lower()
    allowed = {e.lower() for e in allowed_extensions}
    if ext not in allowed:
        return False, f"Unsupported file extension '{ext}'. Allowed: {', '.join(sorted(allowed))}.", safe_name

    if not content_bytes:
        return False, "Uploaded file is empty.", safe_name
    if len(content_bytes) > max_bytes:
        return False, f"File exceeds maximum size of {max_bytes // (1024 * 1024)} MB.", safe_name

    # Basic magic byte checks to prevent executable/masqueraded uploads
    if content_bytes.startswith(b"MZ") or content_bytes.startswith(b"\x7fELF"):
        return False, "Executable binaries are strictly rejected.", safe_name
    if ext == ".pdf" and not content_bytes.lstrip().startswith(b"%PDF-"):
        return False, "Invalid PDF signature (%PDF- header missing).", safe_name
    if ext == ".docx" and not content_bytes.startswith(b"PK"):
        return False, "Invalid DOCX archive signature.", safe_name

    return True, "Valid upload", safe_name


def detect_text_language(text: str) -> str:
    """Detect English ('en'), Hindi ('hi'), or Marathi ('mr') from script and cues."""
    if not text:
        return "en"
    has_devanagari = any("\u0900" <= ch <= "\u097f" for ch in text)
    if has_devanagari:
        marathi_markers = ("आहे", "माझे", "माझी", "किती", "शिल्लक", "सुट्टी", "कृपया", "काय", "मला")
        if any(m in text for m in marathi_markers):
            return "mr"
        return "hi"
    lower = text.lower()
    if any(w in lower for w in ("chutti", "kitni", "mera", "bataiye", "kripya")):
        return "hi"
    if any(w in lower for w in ("sutti", "majhe", "kripaya", "kiticha", "dakhva")):
        return "mr"
    return "en"


def safe_error_message(detail: str = "An internal processing error occurred.") -> str:
    """Return a user-safe error string without stack traces or SQL internals."""
    return detail
