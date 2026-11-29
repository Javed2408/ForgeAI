import pytest

from forgeai.core.models import ChunkingConfig
from forgeai.intake.document_loader import DocumentError, load_document, load_folder
from forgeai.retrieval.chunker import chunk_all, chunk_document
from forgeai.retrieval.retriever import BM25Index, fact_in_text, normalize, term_coverage
from tests.conftest import HR_DOCS, PROC_DOCS


def test_loads_all_four_formats_with_metadata():
    docs = load_folder(HR_DOCS)[0] + load_folder(PROC_DOCS)[0]
    types = {d.doc_type for d in docs}
    assert types == {"pdf", "txt", "md", "csv"}
    pdf = next(d for d in docs if d.name == "employee_benefits.pdf")
    assert pdf.metadata["pages"] >= 1 and "INR 500,000" in pdf.text
    csv = next(d for d in docs if d.name == "parts_catalogue.csv")
    assert csv.metadata["row_count"] == 18 and "lead_time_days" in csv.metadata["columns"]
    assert csv.rows[0]["part_number"] == "MSP-1001"
    md = next(d for d in docs if d.name == "leave_policy.md")
    assert "4. Sick leave" in md.metadata["headings"]


def test_failure_conditions(tmp_path):
    with pytest.raises(DocumentError):
        load_folder(tmp_path / "missing")
    with pytest.raises(DocumentError):
        load_folder(tmp_path)  # empty folder
    (tmp_path / "notes.docx").write_text("x")
    (tmp_path / "empty.txt").write_text("   ")
    (tmp_path / "broken.pdf").write_text("not a pdf")
    (tmp_path / "ok.md").write_text("# Title\nreal content")
    docs, skipped = load_folder(tmp_path)
    assert [d.name for d in docs] == ["ok.md"]
    assert len(skipped) == 3 and any("unsupported" in s for s in skipped)
    with pytest.raises(DocumentError):
        load_document(tmp_path / "empty.txt")


def test_chunking_overlap_and_csv_rows(hr_docs, proc_docs):
    leave = next(d for d in hr_docs if d.name == "leave_policy.md")
    small = chunk_document(leave, ChunkingConfig(chunk_size=30, chunk_overlap=10))
    assert all(len(c.text.split()) <= 30 + 6 for c in small)  # + heading prefix
    assert any(c.section == "4. Sick leave" for c in small)
    cat = next(d for d in proc_docs if d.name == "parts_catalogue.csv")
    assert len(chunk_document(cat, ChunkingConfig(csv_rows_per_chunk=1))) == 18
    assert len(chunk_document(cat, ChunkingConfig(csv_rows_per_chunk=5))) == 4
    with pytest.raises(ValueError):
        ChunkingConfig(chunk_size=50, chunk_overlap=50)


def test_bm25_ranks_relevant_chunk_first(hr_docs, proc_docs):
    idx = BM25Index(chunk_all(hr_docs, ChunkingConfig()))
    top = idx.search("how many days of sick leave do I get", 3)
    assert top[0][0].source in {"leave_policy.md", "attendance_policy.txt"}
    pidx = BM25Index(chunk_all(proc_docs, ChunkingConfig()))
    assert "MSP-1004" in pidx.search("turbocharger cartridge TPL65 price", 1)[0][0].text
    assert idx.search("zzzz qqqq", 3) == []


def test_fact_matching_is_strict_on_numbers():
    text = "Employees receive 12 days of paid sick leave per year. Sum insured INR 500,000."
    assert fact_in_text("12 days of paid sick leave", text)
    assert not fact_in_text("10 days of paid sick leave", text)
    assert fact_in_text("INR 500000", text)
    assert normalize("USD 10,000") == "usd 10000"
    assert term_coverage("stock options", text)[0] == 0
