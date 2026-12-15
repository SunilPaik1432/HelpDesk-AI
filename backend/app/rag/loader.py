"""Document loaders for TXT, PDF, and DOCX policy documents."""

import re
from dataclasses import dataclass
from pathlib import Path
from docx import Document as DocxDocument
from pypdf import PdfReader

from app.security.guardrails import sanitize_untrusted_text


@dataclass
class LoadedDocument:
    filename: str
    file_type: str
    title: str
    policy_code: str
    category: str
    text: str
    injection_flags: list[str]


def _extract_header_field(text: str, field_name: str) -> str:
    pattern = re.compile(rf"^{re.escape(field_name)}\s*:\s*(.+)$", re.IGNORECASE | re.MULTILINE)
    match = pattern.search(text)
    return match.group(1).strip() if match else ""


def _infer_category(filename: str, department: str, policy_code: str) -> str:
    combined = f"{filename} {department} {policy_code}".lower()
    if "security" in combined or "incident" in combined:
        return "Security"
    if "it" in combined or "vpn" in combined or "password" in combined or "laptop" in combined or "software" in combined:
        return "IT"
    return "HR"


def load_policy_file(file_path: Path) -> LoadedDocument:
    """Load and sanitize text from a .txt, .pdf, or .docx document."""
    ext = file_path.suffix.lower()
    if ext == ".txt":
        raw_text = file_path.read_text(encoding="utf-8", errors="replace")
    elif ext == ".pdf":
        reader = PdfReader(str(file_path))
        pages = [page.extract_text() or "" for page in reader.pages]
        raw_text = "\n\n".join(pages)
    elif ext == ".docx":
        doc = DocxDocument(str(file_path))
        paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
        raw_text = "\n".join(paragraphs)
    else:
        raise ValueError(f"Unsupported file extension: {ext}")

    sanitized_text, flags = sanitize_untrusted_text(raw_text)
    policy_code = _extract_header_field(sanitized_text, "POLICY ID") or file_path.stem.upper()[:24]
    title = _extract_header_field(sanitized_text, "TITLE") or file_path.stem.replace("_", " ").title()
    department = _extract_header_field(sanitized_text, "DEPARTMENT")
    category = _infer_category(file_path.name, department, policy_code)

    return LoadedDocument(
        filename=file_path.name,
        file_type=ext.lstrip("."),
        title=title,
        policy_code=policy_code,
        category=category,
        text=sanitized_text.strip(),
        injection_flags=flags,
    )
