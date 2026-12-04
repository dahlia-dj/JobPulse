from __future__ import annotations
import io
from pypdf import PdfReader

MAX_PAGES = 5  # un CV dépasse rarement 2 pages ; on borne la lecture


def pdf_text(data: bytes) -> str:
    reader = PdfReader(io.BytesIO(data))
    pages = reader.pages[:MAX_PAGES]
    return "\n".join((page.extract_text() or "") for page in pages)


def skills_from_cv(data: bytes) -> tuple[list[str], int]:
    from silver.enrich import extract_skills
    text = pdf_text(data)
    return sorted(set(extract_skills("", text))), len(text.strip())
