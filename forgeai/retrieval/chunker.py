"""Split documents into retrievable chunks: word windows within sections for prose, row groups for CSV."""
from __future__ import annotations

from forgeai.core.models import Chunk, ChunkingConfig, Document
from forgeai.intake.document_loader import is_heading


def _sections(doc: Document) -> list[tuple[str, str]]:
    """(heading, body) pairs, split on markdown headings or upper-case heading lines."""
    out, heading, body = [], "", []
    for line in doc.text.splitlines():
        if is_heading(line, doc.doc_type):
            if " ".join(body).strip():
                out.append((heading, "\n".join(body).strip()))
            heading, body = line.strip().lstrip("#").strip(), []
        else:
            body.append(line)
    if " ".join(body).strip():
        out.append((heading, "\n".join(body).strip()))
    return out


def chunk_document(doc: Document, cfg: ChunkingConfig) -> list[Chunk]:
    chunks: list[Chunk] = []
    if doc.doc_type == "csv":
        cols = ", ".join(doc.metadata["columns"])
        for i in range(0, len(doc.rows), cfg.csv_rows_per_chunk):
            group = doc.rows[i : i + cfg.csv_rows_per_chunk]
            body = "\n".join(" | ".join(f"{k}: {v}" for k, v in r.items()) for r in group)
            chunks.append(Chunk(id=f"{doc.name}#r{i + 1}", source=doc.name, section=f"columns: {cols}", text=body))
        return chunks
    step = cfg.chunk_size - cfg.chunk_overlap
    for s_idx, (heading, body) in enumerate(_sections(doc)):
        words = body.split()
        for start in range(0, max(len(words) - cfg.chunk_overlap, 1), step):
            text = " ".join(words[start : start + cfg.chunk_size])
            prefix = f"[{heading}] " if heading else ""
            chunks.append(Chunk(id=f"{doc.name}#s{s_idx}w{start}", source=doc.name, section=heading, text=prefix + text))
    return chunks


def chunk_all(docs: list[Document], cfg: ChunkingConfig) -> list[Chunk]:
    return [c for d in docs for c in chunk_document(d, cfg)]
