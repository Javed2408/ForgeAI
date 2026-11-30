"""Agent generator: requirements + groundability report -> declarative AgentDefinition.

Deliberately deterministic: every unsupported or must-refuse topic becomes a refusal rule, and the
system prompt is rendered from those lists, so no generation step can drop or soften a restriction.
"""
from __future__ import annotations

import os
from pathlib import Path

from forgeai.core.models import (
    AgentDefinition, ChunkingConfig, Document, GroundabilityReport, KnowledgeBase, OutputContract,
    RefusalRule, Requirements, RetrievalConfig, ToolSelection,
)
from forgeai.tools.registry import registry

REFUSAL_MESSAGE = "I can't answer that from the available documents."

USAGE = {
    "csv_lookup": "Use for exact row lookups in {csvs}. Pass the exact file name and the value to find "
    "(part number, supplier ID, item name). Prefer it over reading numbers from partial context.",
    "calculator": "Use for every arithmetic step (totals, quantity x unit price, differences). Only use numbers "
    "taken from CONTEXT or earlier tool results; never do arithmetic in your head.",
    "date_time": "Use to get today's date or a date N days ahead (e.g. today + lead time). Use UTC unless the user gives a timezone.",
    "weather": "Use only for current weather at a coordinate the user supplied.",
}


class GenerationError(ValueError):
    pass


def select_tools(brief: str, requirements: Requirements, docs: list[Document]) -> tuple[list[ToolSelection], list[str]]:
    """Attach a tool only when the user's own words (brief + answers) show the need.
    The LLM's `required_tools` suggestion is recorded but cannot add a tool on its own."""
    user_text = " ".join([brief] + [c.answer or "" for c in requirements.clarifications]).lower()
    csvs = [d.name for d in docs if d.doc_type == "csv"]
    selected, log = [], []
    for name, tool in registry().items():
        hits = [s for s in tool.signals if s in user_text]
        suggested = name in requirements.required_tools
        if tool.needs_csv and not csvs:
            log.append(f"{name}: rejected, no CSV documents to look up" + (" (LLM suggested it)" if suggested else ""))
        elif hits:
            reason = f"brief mentions {hits}"
            selected.append(ToolSelection(name=name, reason=reason, usage_instructions=USAGE[name].format(csvs=", ".join(csvs))))
            log.append(f"{name}: selected, {reason}")
        else:
            log.append(f"{name}: rejected, nothing in the brief needs it" + (" (LLM suggested it; overruled)" if suggested else ""))
    return selected, log


def render_system_prompt(name: str, req: Requirements, allowed: list[str], rules: list[RefusalRule],
                         grounding: list[str], tools: list[ToolSelection]) -> str:
    tool_text = "\n".join(f"- {t.name}: {t.usage_instructions}" for t in tools) or "- None. Never request a tool."
    return f"""You are {name}. {req.objective}
Audience: {req.target_audience}
Scope: {req.scope}

ALLOWED TOPICS (answer only from CONTEXT and tool results):
{chr(10).join(f"- {t}" for t in allowed)}

RESTRICTED TOPICS (always refuse; the documents do not support these):
{chr(10).join(f"- {r.topic}: {r.reason}" for r in rules) or "- None listed; still refuse anything CONTEXT does not answer."}

GROUNDING RULES:
{chr(10).join(f"- {g}" for g in grounding)}

TOOLS:
{tool_text}

OUTPUT CONTRACT:
Reply with one JSON object.
- To call a tool: {{"action": "tool", "tool": "<name>", "arguments": {{...}}}}
- To answer: {{"action": "final", "answer": "<answer>", "citations": ["<source file name>", ...], "refused": false}}
- To refuse: {{"action": "final", "answer": "{REFUSAL_MESSAGE} <one-sentence reason>", "citations": [], "refused": true}}
Answer format: {req.expected_answer_format}
Cite the exact source file names shown in CONTEXT for every fact. Keep answers under 200 words."""


def generate_agent(brief: str, req: Requirements, report: GroundabilityReport, docs: list[Document], out_dir: Path) -> tuple[AgentDefinition, list[str]]:
    allowed = [t.topic for t in report.supported] + [f"{t.topic} (partial: documented facts only)" for t in report.partially_supported]
    if not allowed:
        raise GenerationError("no requested topic is supported by the documents; refusing to build an agent with nothing to ground on")
    rules = [RefusalRule(topic=t.topic, reason="no supplied document covers it") for t in report.unsupported]
    rules += [RefusalRule(topic=t, reason="out of scope per requirements") for t in req.must_refuse_topics]
    rules = list({r.topic: r for r in rules}.values())
    grounding = [
        "Use only facts stated in CONTEXT or tool results. Never use outside knowledge or typical practice.",
        "If CONTEXT does not state the answer, refuse; do not guess, estimate or generalise.",
        "If the question is ambiguous or needs a personal detail the user did not give, say what is needed and give the documented general rule (refused=false).",
        "If the question contains a false assumption, correct it using CONTEXT.",
        "If sources disagree, report each value with its source and advise confirming with the document owner.",
        *req.grounding_requirements,
        *[r for r in report.recommended_restrictions if not r.startswith("Refuse")],
    ]
    tools, tool_log = select_tools(brief, req, docs)
    for t in tools:
        if req.tool_usage_constraints:
            t.usage_instructions += " Constraints: " + "; ".join(req.tool_usage_constraints)
    has_csv = any(d.doc_type == "csv" for d in docs)
    name = req.agent_name.strip().replace(" ", "_") or "generated_agent"
    agent = AgentDefinition(
        name=name,
        role=f"Document-grounded assistant for {req.target_audience}",
        objective=req.objective,
        system_prompt=render_system_prompt(name, req, allowed, rules, grounding, tools),
        allowed_topics=allowed,
        restricted_topics=[r.topic for r in rules],
        grounding_instructions=grounding,
        # forward slashes so an agent built on Windows loads anywhere (Windows accepts '/')
        knowledge_base=KnowledgeBase(documents=[Path(os.path.relpath(d.path, out_dir.resolve())).as_posix() for d in docs]),
        # Row-level CSV chunks keep each part/supplier record whole; tabular corpora need a wider top_k.
        chunking=ChunkingConfig(chunk_size=120, chunk_overlap=30, csv_rows_per_chunk=1),
        retrieval=RetrievalConfig(top_k=6 if has_csv else 4, min_score=0.5),
        tools=tools,
        refusal_rules=rules,
        output_contract=OutputContract(
            fields={"answer": "the answer text", "citations": "source file names used", "refused": "true when refusing"},
            refusal_message=REFUSAL_MESSAGE,
        ),
    )
    return agent, tool_log
