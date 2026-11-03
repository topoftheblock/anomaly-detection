"""Parsing Agent.

Turns an uploaded file into plain text and splits it into numbered lines. Line
numbers are the addressing scheme for the whole system: every extracted fact,
every detected inconsistency, and every benchmark ground-truth label points at
lines, so findings stay auditable against the original document.
"""

from __future__ import annotations

import io

from .base import AgentContext

AGENT_NAME = "Parsing Agent"

SUPPORTED_EXTENSIONS = (".txt", ".md", ".csv", ".pdf")


class UnsupportedDocument(ValueError):
    pass


def file_to_text(filename: str, content: bytes) -> str:
    name = filename.lower()
    if name.endswith(".pdf"):
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(content))
        return "\n".join((page.extract_text() or "") for page in reader.pages)
    if name.endswith(SUPPORTED_EXTENSIONS):
        return content.decode("utf-8", errors="replace")
    raise UnsupportedDocument(f"Unsupported file type '{filename}'. Use one of: {', '.join(SUPPORTED_EXTENSIONS)}.")


def segment(ctx: AgentContext, text: str) -> list[str]:
    lines = text.replace("\r\n", "\n").replace("\r", "\n").rstrip("\n").split("\n")
    lines = [line.rstrip() for line in lines]
    non_blank = sum(1 for line in lines if line.strip())
    ctx.trace.log(
        AGENT_NAME,
        "segment",
        f"Split document into {len(lines)} numbered lines ({non_blank} non-blank).",
        {"line_count": len(lines)},
    )
    return lines
