"""Text extraction, cleaning, and prompt-injection screening for PDF/TXT/MD/JSON."""

import io
import json
import re
from pathlib import Path
from typing import Any

from pypdf import PdfReader

SUPPORTED_EXTENSIONS: frozenset[str] = frozenset({"pdf", "txt", "md", "json"})

_INJECTION_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"ignore\s+(all\s+)?(previous|prior|above)\s+instructions", re.IGNORECASE),
    re.compile(r"disregard\s+system\s+prompt", re.IGNORECASE),
    re.compile(r"you\s+are\s+now\s+(a\s+)?different", re.IGNORECASE),
    re.compile(r"execute\s+shell\s+command", re.IGNORECASE),
)


def detect_content_type(filename: str) -> str:
    ext = Path(filename).suffix.lower().lstrip(".")
    if ext not in SUPPORTED_EXTENSIONS:
        raise ValueError(
            f"Unsupported file type '.{ext}'. Allowed: {sorted(SUPPORTED_EXTENSIONS)}"
        )
    return ext


def clean_text(raw: str) -> str:
    """Normalize line endings, drop null bytes, and collapse excessive blank lines."""
    text = raw.replace("\x00", "").replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def has_prompt_injection_pattern(text: str) -> bool:
    """Flag suspicious prompt-override strings in untrusted documents."""
    return any(pattern.search(text) for pattern in _INJECTION_PATTERNS)


def _flatten_json(value: Any, prefix: str = "") -> list[str]:
    lines: list[str] = []
    if isinstance(value, dict):
        for k, v in value.items():
            key_path = f"{prefix}.{k}" if prefix else str(k)
            lines.extend(_flatten_json(v, key_path))
    elif isinstance(value, list):
        for i, item in enumerate(value):
            lines.extend(_flatten_json(item, f"{prefix}[{i}]"))
    else:
        lines.append(f"{prefix}: {value}")
    return lines


def extract_text(content: bytes, content_type: str) -> str:
    """Extract readable text from supported document bytes."""
    if not content:
        raise ValueError("Uploaded file is empty.")

    if content_type in {"txt", "md"}:
        try:
            raw = content.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ValueError("Text/Markdown file must be UTF-8 encoded.") from exc
        cleaned = clean_text(raw)
    elif content_type == "json":
        try:
            parsed = json.loads(content.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValueError("Invalid UTF-8 JSON file.") from exc
        cleaned = clean_text("\n".join(_flatten_json(parsed)))
    elif content_type == "pdf":
        reader = PdfReader(io.BytesIO(content))
        pages = [page.extract_text() or "" for page in reader.pages]
        cleaned = clean_text("\n\n".join(pages))
    else:
        raise ValueError(f"Unsupported content type: {content_type}")

    if not cleaned:
        raise ValueError("No readable text could be extracted from the document.")
    return cleaned
