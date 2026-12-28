"""PDF to pages. Uses pymupdf, not the deprecated fitz alias."""

from __future__ import annotations

import pymupdf

from esg_analyser.models import Page
from esg_analyser.textutil import clean_extracted, normalize


class PdfReadError(Exception):
    """The file is not a readable text PDF."""


def pages_from_bytes(data: bytes) -> list[Page]:
    try:
        document = pymupdf.open(stream=data, filetype="pdf")
    except Exception as exc:  # noqa: BLE001 — surface a single readable error
        message = str(exc).lower()
        if "encrypt" in message or "password" in message:
            raise PdfReadError("This PDF is encrypted or password-protected.") from exc
        raise PdfReadError("The file could not be read as a PDF.") from exc
    try:
        if document.is_encrypted and document.needs_pass:
            raise PdfReadError("This PDF is encrypted or password-protected.")
        pages: list[Page] = []
        for index, page in enumerate(document, start=1):
            text = clean_extracted(page.get_text("text") or "")
            pages.append(Page(number=index, text=text, norm=normalize(text)))
        return pages
    finally:
        document.close()


def pages_from_path(path: str) -> list[Page]:
    with open(path, "rb") as handle:
        return pages_from_bytes(handle.read())
