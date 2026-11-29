"""python -m forgeai {check,build,demo,run}"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from forgeai.core.config import get_settings
from forgeai.core.llm import LLMError, get_llm

ROOT = Path(__file__).resolve().parents[1]


def _ask(question: str) -> str | None:
    try:
        return input(f"\n? {question}\n  (Enter to skip) > ")
    except EOFError:
        return None


def _build(brief: str, docs: Path, out: Path, interactive: bool) -> int:
    from forgeai.pipeline import run_factory

    try:
        d = run_factory(brief, docs, out, get_settings(), ask=_ask if interactive else None)
    except Exception as e:
        print(f"\n[forgeai] FAILED: {e}\nPartial artifacts and report: {out}", file=sys.stderr)
        return 1
    f = d["final"]
    print(f"\n[forgeai] done. Final pass rate {f.pass_rate:.1%} ({f.passed}/{f.total}), overall {f.overall_score:.1%}. Report: {out / 'report.md'}")
    return 0


def _chat(agent_path: str, query: str | None) -> int:
    from forgeai.runtime.agent_runtime import AgentRuntime

    try:
        rt = AgentRuntime.from_file(agent_path, get_llm(get_settings()))
    except (LLMError, FileNotFoundError, ValueError) as e:
        print(f"[forgeai] cannot start agent: {e}", file=sys.stderr)
        return 1
    print(f"Loaded agent '{rt.agent.name}' | tools: {sorted(rt.tools) or 'none'} | {len(rt.index.chunks)} chunks")

    def one(q: str) -> None:
        try:
            r = rt.ask(q)
        except LLMError as e:
            print(f"[error] {e}")
            return
        print(("[REFUSED] " if r.refused else "") + r.answer)
        if r.citations:
            print("Sources: " + ", ".join(r.citations))
        for c in r.tool_calls:
            print(f"Tool {c['tool']}({c['arguments']}) -> {c['result']}")
        if r.contract_errors:
            print(f"[contract warnings] {r.contract_errors}")

    if query:
        one(query)
        return 0
    print("Ask a question (empty line or Ctrl-D to quit).")
    while True:
        try:
            q = input("\n> ").strip()
        except EOFError:
            break
        if not q:
            break
        one(q)
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="forgeai", description="ForgeAI: the agent that builds agents")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check", help="verify the Ollama server and configured model")
    b = sub.add_parser("build", help="run the factory on a brief and a document folder")
    b.add_argument("--brief", required=True, help="brief text, or a path to a file containing it")
    b.add_argument("--docs", required=True, type=Path, help="folder of PDF/TXT/MD/CSV documents")
    b.add_argument("--out", required=True, type=Path, help="artifact output folder")
    b.add_argument("--non-interactive", action="store_true", help="skip all clarifying questions")
    dm = sub.add_parser("demo", help="run the factory on a bundled demo")
    dm.add_argument("name", choices=sorted(x.name for x in (ROOT / "data" / "demos").iterdir() if x.is_dir()))
    dm.add_argument("--interactive", action="store_true", help="answer clarifying questions instead of skipping them")
    r = sub.add_parser("run", help="chat with a generated agent")
    r.add_argument("--agent", required=True)
    r.add_argument("--query", help="ask one question and exit")
    a = p.parse_args(argv)

    if a.cmd == "check":
        s = get_settings()
        try:
            llm = get_llm(s)
            get_llm(s, "judge")
        except LLMError as e:
            print(e, file=sys.stderr)
            return 1
        print(f"OK: {llm.name} at {s.ollama_url} (judge: {s.judge_model})")
        return 0
    if a.cmd == "build":
        brief = Path(a.brief).read_text() if Path(a.brief).is_file() else a.brief
        return _build(brief, a.docs, a.out, not a.non_interactive)
    if a.cmd == "demo":
        demo = ROOT / "data" / "demos" / a.name
        return _build((demo / "brief.txt").read_text(), demo / "docs", ROOT / "artifacts" / a.name, a.interactive)
    return _chat(a.agent, a.query)
