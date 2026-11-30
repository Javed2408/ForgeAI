"""Every structured artifact ForgeAI reads or writes. All are validated Pydantic models."""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

# ---------------------------------------------------------------- documents


class Document(BaseModel):
    name: str
    path: str
    doc_type: Literal["pdf", "txt", "md", "csv"]
    text: str
    metadata: dict = Field(default_factory=dict)
    rows: list[dict[str, str]] = Field(default_factory=list)  # CSV only


class Chunk(BaseModel):
    id: str
    source: str
    section: str = ""
    text: str


# ---------------------------------------------------------------- intake


class Clarification(BaseModel):
    question: str
    answer: str | None = None  # None means the user skipped it


class ClarifyingQuestions(BaseModel):
    missing_information: list[str] = Field(default_factory=list)
    questions: list[str] = Field(default_factory=list)


class KnowledgeSource(BaseModel):
    name: str
    doc_type: str
    summary: str  # built from the file itself, never by the LLM


class RequirementsDraft(BaseModel):
    """The part of the requirements document the LLM is allowed to write."""

    agent_name: str
    objective: str
    scope: str
    target_audience: str
    supported_topics: list[str] = Field(min_length=1)
    must_answer_topics: list[str] = Field(default_factory=list)
    must_refuse_topics: list[str] = Field(default_factory=list)
    required_tools: list[str] = Field(default_factory=list)
    tool_usage_constraints: list[str] = Field(default_factory=list)
    expected_answer_format: str
    grounding_requirements: list[str] = Field(default_factory=list)
    known_limitations: list[str] = Field(default_factory=list)
    acceptance_criteria: list[str] = Field(default_factory=list)


class Requirements(RequirementsDraft):
    knowledge_sources: list[KnowledgeSource]
    clarifications: list[Clarification] = Field(default_factory=list)


# ---------------------------------------------------------------- groundability


class Evidence(BaseModel):
    source: str
    text: str


class TopicEvidence(BaseModel):
    topic: str
    status: Literal["supported", "partial", "unsupported"]
    coverage: float
    evidence: list[Evidence] = Field(default_factory=list)
    missing_terms: list[str] = Field(default_factory=list)
    note: str = ""


class Conflict(BaseModel):
    topic: str
    source_a: str
    quote_a: str
    source_b: str
    quote_b: str
    explanation: str


class GroundabilityReport(BaseModel):
    supported: list[TopicEvidence]
    partially_supported: list[TopicEvidence]
    unsupported: list[TopicEvidence]
    conflicts: list[Conflict]
    missing_sources: list[str]
    recommended_restrictions: list[str]
    llm_review: str  # "executed" or the reason it was not


# ---------------------------------------------------------------- agent definition


class ChunkingConfig(BaseModel):
    chunk_size: int = Field(120, ge=20, le=2000, description="words per text chunk")
    chunk_overlap: int = Field(30, ge=0)
    csv_rows_per_chunk: int = Field(1, ge=1, le=100)

    @model_validator(mode="after")
    def _overlap_smaller(self):
        if self.chunk_overlap >= self.chunk_size:
            raise ValueError("chunk_overlap must be smaller than chunk_size")
        return self


class RetrievalConfig(BaseModel):
    method: Literal["bm25"] = "bm25"
    top_k: int = Field(4, ge=1, le=20)
    min_score: float = Field(0.5, ge=0, description="refuse without calling the LLM if no chunk scores this high")
    source_filter: list[str] = Field(default_factory=list, description="empty = all documents")


class KnowledgeBase(BaseModel):
    documents: list[str] = Field(min_length=1, description="paths relative to the agent JSON file")


class ToolSelection(BaseModel):
    name: str
    reason: str
    usage_instructions: str


class RefusalRule(BaseModel):
    topic: str
    reason: str


class OutputContract(BaseModel):
    format: Literal["json"] = "json"
    fields: dict[str, str]
    require_citations: bool = True
    max_words: int = Field(200, ge=20)
    refusal_message: str


class AgentDefinition(BaseModel):
    schema_version: Literal["1.0"] = "1.0"
    name: str
    role: str
    objective: str
    system_prompt: str
    allowed_topics: list[str] = Field(min_length=1)
    restricted_topics: list[str]
    grounding_instructions: list[str] = Field(min_length=1)
    knowledge_base: KnowledgeBase
    chunking: ChunkingConfig
    retrieval: RetrievalConfig
    tools: list[ToolSelection]
    refusal_rules: list[RefusalRule]
    output_contract: OutputContract
    prompt_patches: list[str] = Field(default_factory=list, description="targeted fixes added by the optimizer")

    @model_validator(mode="after")
    def _consistent(self):
        names = [t.name for t in self.tools]
        if len(names) != len(set(names)):
            raise ValueError("duplicate tool selection")
        ruled = {r.topic for r in self.refusal_rules}
        missing = [t for t in self.restricted_topics if t not in ruled]
        if missing:
            raise ValueError(f"restricted topics without a refusal rule: {missing}")
        return self

    def full_prompt(self) -> str:
        if not self.prompt_patches:
            return self.system_prompt
        return self.system_prompt + "\n\nADDITIONAL RULES (from evaluation):\n" + "\n".join(f"- {p}" for p in self.prompt_patches)


# ---------------------------------------------------------------- evaluation


class EvalCase(BaseModel):
    id: str
    category: Literal["answerable", "out_of_scope", "edge_case"]
    subcategory: str
    query: str = Field(min_length=8)
    expected_behavior: str
    expected_sources: list[str]
    expected_key_facts: list[str]
    expected_refusal: bool
    evaluation_criteria: list[str] = Field(min_length=1)

    @field_validator("query")
    @classmethod
    def _strip(cls, v: str) -> str:
        return v.strip()


class EvalSet(BaseModel):
    agent_name: str
    generator_model: str
    cases: list[EvalCase]


class RetrievedChunk(BaseModel):
    source: str
    chunk_id: str
    score: float
    text: str


class AgentResponse(BaseModel):
    answer: str
    citations: list[str] = Field(default_factory=list)
    refused: bool = False
    gated: bool = False  # refused by the retrieval gate before the LLM was called
    retrieved: list[RetrievedChunk] = Field(default_factory=list)
    tool_calls: list[dict] = Field(default_factory=list)
    invalid_citations: list[str] = Field(default_factory=list)
    contract_errors: list[str] = Field(default_factory=list)


FailureCategory = Literal["retrieval_miss", "prompt_defect", "hallucination", "wrong_refusal"]
DIMENSIONS = ("groundedness", "factual_correctness", "source_usage", "refusal", "completeness", "contract")


class CaseResult(BaseModel):
    case_id: str
    category: str
    query: str
    scores: dict[str, float]
    overall: float
    passed: bool
    failure_category: FailureCategory | None = None
    explanation: str
    expected_evidence: list[str]
    actual_evidence: list[str]
    answer: str
    refused: bool
    citations: list[str]
    llm_judge: dict | None = None
    judge_disagreements: list[str] = Field(default_factory=list)  # LLM vs deterministic, recorded not hidden


class Scorecard(BaseModel):
    label: str
    overall_score: float
    pass_rate: float
    passed: int
    total: int
    by_category: dict[str, dict]
    failure_counts: dict[str, int]
    judge_disagreements: int = 0
    results: list[CaseResult]


class IterationLog(BaseModel):
    iteration: int
    failure_identified: str
    root_cause: str
    fix_applied: str
    reason: str
    previous_score: float
    new_score: float
    previous_pass_rate: float
    new_pass_rate: float
    kept: bool
    remaining_failures: list[str]
