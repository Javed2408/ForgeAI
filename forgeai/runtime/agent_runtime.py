"""Generic runtime for any generated AgentDefinition JSON. Knows nothing about demos or the factory."""
from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field, ValidationError

from forgeai.core.llm import LLM, extract_json
from forgeai.core.models import AgentDefinition, AgentResponse, RetrievedChunk
from forgeai.generation.prompt_templates import AGENT_TURN_USER
from forgeai.intake.document_loader import load_document
from forgeai.retrieval.chunker import chunk_all
from forgeai.retrieval.retriever import BM25Index
from forgeai.tools.registry import registry

MAX_STEPS = 4  # at most 3 tool calls, then a final answer


class _Step(BaseModel):
    action: Literal["final", "tool"] = "final"
    tool: str = ""
    arguments: dict = Field(default_factory=dict)
    answer: str = ""
    citations: list[str] = Field(default_factory=list)
    refused: bool = False


def load_agent(path: str | Path) -> tuple[AgentDefinition, Path]:
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(f"agent definition not found: {path}")
    return AgentDefinition.model_validate_json(path.read_text()), path.parent


class AgentRuntime:
    def __init__(self, agent: AgentDefinition, base_dir: Path, llm: LLM):
        self.agent, self.llm = agent, llm
        docs = []
        for rel in agent.knowledge_base.documents:
            p = (base_dir / rel.replace("\\", "/")).resolve()  # definitions written on Windows use backslashes
            if not p.is_file():
                raise FileNotFoundError(f"knowledge-base document missing: {p}")
            docs.append(load_document(p))
        self.index = BM25Index(chunk_all(docs, agent.chunking))
        reg = registry()
        unknown = [t.name for t in agent.tools if t.name not in reg]
        if unknown:
            raise ValueError(f"agent selects unknown tools: {unknown}")
        csv_docs = {d.name: d for d in docs if d.doc_type == "csv"}
        # Register ONLY the tools this agent selected.
        self.tools = {t.name: replace(reg[t.name], context={"csv_docs": csv_docs} if t.name == "csv_lookup" else {}) for t in agent.tools}

    @classmethod
    def from_file(cls, path: str | Path, llm: LLM) -> "AgentRuntime":
        agent, base = load_agent(path)
        return cls(agent, base, llm)

    def ask(self, query: str) -> AgentResponse:
        cfg, contract = self.agent.retrieval, self.agent.output_contract
        hits = self.index.search(query, cfg.top_k, cfg.source_filter or None)
        retrieved = [RetrievedChunk(source=c.source, chunk_id=c.id, score=round(s, 3), text=c.text) for c, s in hits]
        if (not hits or hits[0][1] < cfg.min_score) and not self.tools:
            return AgentResponse(answer=f"{contract.refusal_message} No relevant passage was found in the documents.",
                                 refused=True, gated=True, retrieved=retrieved)
        context = "\n\n".join(f"[source: {r.source}]\n{r.text}" for r in retrieved) or "(no matching passages)"
        messages = [
            {"role": "system", "content": self.agent.full_prompt()},
            {"role": "user", "content": AGENT_TURN_USER.format(context=context, query=query)},
        ]
        schema, tool_calls, errors = _Step.model_json_schema(), [], []
        step = _Step(answer="")
        for i in range(MAX_STEPS):
            raw = self.llm.chat(messages, schema)
            try:
                step = _Step.model_validate_json(extract_json(raw))
            except (ValidationError, ValueError):
                errors.append("output was not valid contract JSON")
                step = _Step(answer=raw.strip())
                break
            if step.action != "tool":
                break
            if i == MAX_STEPS - 1:
                errors.append("tool-call limit reached without a final answer")
                break
            tool = self.tools.get(step.tool)
            result = tool.run(step.arguments) if tool else {"ok": False, "error": f"tool '{step.tool}' is not available; available: {sorted(self.tools)}"}
            tool_calls.append({"tool": step.tool, "arguments": step.arguments, "result": result})
            messages += [
                {"role": "assistant", "content": raw},
                {"role": "user", "content": f"TOOL RESULT ({step.tool}): {json.dumps(result, default=str)[:3000]}\nContinue."},
            ]
        refused = step.refused or step.answer.strip().startswith(contract.refusal_message)
        valid_sources = {r.source for r in retrieved} | {f"tool:{c['tool']}" for c in tool_calls if c["result"].get("ok")}
        citations, invalid = [], []
        for c in step.citations:
            # exact name, or the name inside a longer citation ("leave_policy.md, section 4"); a fragment like "policy" is not a citation
            match = next((s for s in valid_sources if c.strip() in (s, s.rsplit(".", 1)[0]) or s in c), None)
            (citations if match else invalid).append(match or c)
        citations = list(dict.fromkeys(citations))
        if not step.answer.strip():
            errors.append("empty answer")
        if not refused and contract.require_citations and not citations:
            errors.append("no valid citation for a non-refusal answer")
        if len(step.answer.split()) > contract.max_words:
            errors.append(f"answer longer than {contract.max_words} words")
        return AgentResponse(answer=step.answer, citations=citations, refused=refused, retrieved=retrieved,
                             tool_calls=tool_calls, invalid_citations=invalid, contract_errors=errors)
