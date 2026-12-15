"""Unit tests for RAG loaders, chunking, upload validation, and ticket inference."""

from pathlib import Path

from app.config import POLICIES_DIR
from app.rag.chunker import chunk_document
from app.rag.loader import load_policy_file
from app.security.guardrails import validate_uploaded_file


def test_load_all_policy_formats_txt_pdf_docx():
    txt_doc = load_policy_file(POLICIES_DIR / "hr_annual_leave_policy.txt")
    pdf_doc = load_policy_file(POLICIES_DIR / "hr_ergonomics_stipend_guide.pdf")
    docx_doc = load_policy_file(POLICIES_DIR / "it_zero_trust_quickref.docx")

    assert txt_doc.policy_code == "HR-POL-001"
    assert "22 days" in txt_doc.text
    assert pdf_doc.file_type == "pdf"
    assert "USD 500" in pdf_doc.text
    assert docx_doc.file_type == "docx"
    assert "BitLocker" in docx_doc.text


def test_chunk_document_preserves_sections():
    text = "1. Eligibility\nLine A.\n\n2. Carryover\nLine B."
    chunks = chunk_document(text, max_chars=500, overlap_chars=50)
    assert len(chunks) == 2
    assert chunks[0].section_title == "1. Eligibility"
    assert chunks[1].section_title == "2. Carryover"


def test_upload_validation_blocks_executables_and_bad_headers():
    ok_exe, msg_exe, _ = validate_uploaded_file("evil.exe", b"MZ\x90\x00", {".pdf", ".docx", ".txt"}, 1024 * 1024)
    assert not ok_exe
    assert "Unsupported file extension" in msg_exe

    ok_masq, msg_masq, _ = validate_uploaded_file("fake.pdf", b"MZ\x90\x00not a pdf", {".pdf", ".docx", ".txt"}, 1024 * 1024)
    assert not ok_masq
    assert "Executable" in msg_masq

    ok_bad_pdf, msg_pdf, _ = validate_uploaded_file("bad.pdf", b"plain text pretending pdf", {".pdf", ".docx", ".txt"}, 1024 * 1024)
    assert not ok_bad_pdf
    assert "%PDF-" in msg_pdf

    ok_big, msg_big, _ = validate_uploaded_file("big.txt", b"a" * 2048, {".pdf", ".docx", ".txt"}, 1024)
    assert not ok_big
    assert "maximum size" in msg_big

    ok_valid, _, safe = validate_uploaded_file("valid_policy.txt", b"POLICY ID: HR-99\n1. Rule\nBe kind.", {".pdf", ".docx", ".txt"}, 1024 * 1024)
    assert ok_valid
    assert safe == "valid_policy.txt"
