from __future__ import annotations

from pydantic import BaseModel, Field

from forgeai.core.models import Document
from forgeai.tools.registry import Tool


class CsvLookupInput(BaseModel):
    file: str = Field(description="CSV file name from the knowledge base")
    query: str = Field(min_length=1, description="value to search for (case-insensitive substring)")
    column: str | None = Field(None, description="restrict the match to this column")
    max_rows: int = Field(5, ge=1, le=25)


def lookup(args: CsvLookupInput, csv_docs: dict[str, Document] | None = None) -> dict:
    csv_docs = csv_docs or {}
    doc = csv_docs.get(args.file)
    if doc is None:
        raise ValueError(f"unknown CSV '{args.file}'; available: {sorted(csv_docs)}")
    if args.column and args.column not in doc.metadata["columns"]:
        raise ValueError(f"unknown column '{args.column}'; columns: {doc.metadata['columns']}")
    q = args.query.lower()
    hits = [r for r in doc.rows if any(q in v.lower() for k, v in r.items() if args.column in (None, k))]
    return {"file": args.file, "matches": len(hits), "rows": hits[: args.max_rows]}


TOOL = Tool(
    name="csv_lookup",
    description="Exact row lookup in a CSV knowledge-base file (part numbers, suppliers, stock levels).",
    input_model=CsvLookupInput,
    fn=lookup,
    signals=("part number", "lookup", "look up", "catalogue", "catalog", "inventory", "stock", "supplier", "sku", "spreadsheet"),
    needs_csv=True,
)
