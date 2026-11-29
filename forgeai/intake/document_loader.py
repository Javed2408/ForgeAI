"""Load PDF, TXT, Markdown and CSV files into `Document`s with structure metadata."""
from __future__ import annotations

import csv
import io
import re
from pathlib import Path

from pypdf import PdfReader

from forgeai.core.models import Document, KnowledgeSource

SUPPORTED = {".pdf": "pdf", ".txt": "txt", ".md": "md", ".markdown": "md", ".csv": "csv"}


class DocumentError(ValueError):
    pass


def is_heading(line: str, doc_type: str) -> bool:
    s = line.strip()
    if doc_type == "md":
        return s.startswith("#")
    return 3 < len(s) < 80 and s.upper() == s and bool(re.search(r"[A-Z]", s))


def _headings(text: str, doc_type: str) -> list[str]:
    return [line.strip().lstrip("#").strip() for line in text.splitlines() if is_heading(line, doc_type)]


def load_document(path: str | Path) -> Document:
    path = Path(path)
    doc_type = SUPPORTED.get(path.suffix.lower())
    if doc_type is None:
        raise DocumentError(f"unsupported file type: {path.name}")
    meta: dict = {"size_bytes": path.stat().st_size}
    rows: list[dict[str, str]] = []
    if doc_type == "pdf":
        try:
            reader = PdfReader(str(path))
            pages = [p.extract_text() or "" for p in reader.pages]
        except Exception as e:  # pypdf raises many types on corrupt files
            raise DocumentError(f"cannot read PDF {path.name}: {e}") from e
        text = "\n\n".join(pages)
        meta["pages"] = len(pages)
    else:
        try:
            raw = path.read_text(encoding="utf-8-sig")
        except UnicodeDecodeError as e:
            raise DocumentError(f"{path.name} is not UTF-8 text") from e
        if doc_type == "csv":
            reader = csv.DictReader(io.StringIO(raw))
            if not reader.fieldnames:
                raise DocumentError(f"{path.name} has no header row")
            rows = [{k.strip(): (v or "").strip() for k, v in r.items() if k} for r in reader]
            meta["columns"] = [c.strip() for c in reader.fieldnames]
            meta["row_count"] = len(rows)
            text = "\n".join(" | ".join(f"{k}: {v}" for k, v in r.items()) for r in rows)
        else:
            text = raw
    if not text.strip():
        raise DocumentError(f"{path.name} has no extractable text")
    meta["word_count"] = len(text.split())
    if doc_type != "csv":
        meta["headings"] = _headings(text, doc_type)
    return Document(name=path.name, path=str(path.resolve()), doc_type=doc_type, text=text, metadata=meta, rows=rows)


def load_folder(folder: str | Path) -> tuple[list[Document], list[str]]:
    """Return (documents, skipped-file reasons). Raises if nothing usable is found."""
    folder = Path(folder)
    if not folder.is_dir():
        raise DocumentError(f"document folder not found: {folder}")
    docs, skipped = [], []
    for p in sorted(folder.iterdir()):
        if not p.is_file() or p.name.startswith("."):
            continue
        try:
            docs.append(load_document(p))
        except DocumentError as e:
            skipped.append(str(e))
    if not docs:
        raise DocumentError(f"no supported documents in {folder} (skipped: {skipped})")
    return docs, skipped


def describe(doc: Document) -> KnowledgeSource:
    """A summary built only from what is in the file."""
    m = doc.metadata
    if doc.doc_type == "csv":
        summary = f"CSV, {m['row_count']} rows, columns: {', '.join(m['columns'])}"
    else:
        heads = "; ".join(m.get("headings", [])[:12]) or "no headings"
        summary = f"{doc.doc_type.upper()}, {m['word_count']} words" + (f", {m['pages']} pages" if "pages" in m else "") + f". Sections: {heads}"
    return KnowledgeSource(name=doc.name, doc_type=doc.doc_type, summary=summary)
