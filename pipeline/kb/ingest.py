"""Stage 1 - Ingest: pull clean text out of a URL, a PDF, or pasted text."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse

MAX_SOURCE_CHARS = 400_000  # ~100k tokens; bigger sources need chunking, which v0 does not do


@dataclass
class SourceDoc:
    text: str
    label: str
    url: str | None = None
    title: str | None = None


class IngestError(RuntimeError):
    pass


def _from_url(url: str) -> SourceDoc:
    import trafilatura

    downloaded = trafilatura.fetch_url(url)
    if not downloaded:
        raise IngestError(f"Could not download {url}")
    text = trafilatura.extract(
        downloaded,
        output_format="markdown",
        include_formatting=True,
        include_tables=True,
        include_comments=False,
        favor_precision=True,
    )
    if not text:
        raise IngestError(f"No readable article text found at {url}")
    meta = trafilatura.extract_metadata(downloaded)
    host = urlparse(url).netloc.removeprefix("www.")
    return SourceDoc(text=text, label=host, url=url, title=getattr(meta, "title", None))


def _from_pdf(path: Path) -> SourceDoc:
    import pymupdf

    with pymupdf.open(path) as doc:
        text = "\n\n".join(page.get_text() for page in doc)
        title = (doc.metadata or {}).get("title") or None
    if not text.strip():
        raise IngestError(f"{path} has no extractable text (scanned PDF?)")
    return SourceDoc(text=text, label=path.name, title=title)


def ingest(source: str) -> SourceDoc:
    """Accepts an http(s) URL, a path to a .pdf/.md/.txt file, or raw text."""
    if source.startswith(("http://", "https://")):
        doc = _from_url(source)
    else:
        p = Path(source)
        if p.suffix.lower() == ".pdf" and p.exists():
            doc = _from_pdf(p)
        elif p.exists() and p.is_file():
            doc = SourceDoc(text=p.read_text(encoding="utf-8"), label=p.name)
        else:
            doc = SourceDoc(text=source, label="pasted text")
    if len(doc.text) > MAX_SOURCE_CHARS:
        raise IngestError(
            f"Source is {len(doc.text):,} characters; v0 handles up to {MAX_SOURCE_CHARS:,}. "
            "Pass a single section or chapter instead."
        )
    return doc
