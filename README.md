# ForgeAI: the agent that builds agents

ForgeAI takes a one-paragraph brief and a folder of documents. It produces a declarative,
document-grounded agent, the evaluation suite that tests it, scores from an automated judge,
up to three targeted improvement iterations, and an honest report. Everything runs locally
through a Python CLI with Ollama.

> **Verification status (read this first).**
> - **Unit/integration tests:** 68 pass. They use real documents and a scripted stand-in for the LLM only.
> - **Real model run 1** (`llama3.2:3b` on a CPU laptop, commit `b99b05f`): both demos ran end to end
>   and were reported **NOT READY**. That run exposed factory defects, which are fixed below, so the
>   committed artifacts are from the pre-fix code until the demos are re-run.

## Run history

### Run 1: llama3.2:3b, pre-fix code (artifacts in commit `b99b05f`)

| Demo | Eval cases | Tools attached | Initial pass rate | After ≤3 iterations | Verdict |
|---|---|---|---|---|---|
| hr_policy | 23 (12 answerable, 6 out-of-scope, 5 edge) | none | 47.8% (11/23) | 47.8% (all 3 fixes reverted) | NOT READY |
| procurement | 20 (**answerable only**) | csv_lookup, calculator, date_time | 45.0% (9/20) | 45.0% (all 3 fixes reverted) | NOT READY |

Every optimizer fix (stricter grounding, restated restrictions, exact-facts and contract
reminders) **lowered** the pass rate on the 3B model, so the optimizer reverted each one, as
designed. Reading the per-case evidence showed most failures were factory defects, not agent
defects:

| Defect seen in run 1 | Root cause | Fix |
|---|---|---|
| Correct answers ("HR Operations", "6", "Piraeus, Greece") marked as missing their key fact | fact matching required labels ("Policy owner:") and identifiers already in the question | judge matches only the answering part of a fact: labels dropped, query words ignored, numbers canonical (420.00 = 420) |
| HR "attendance policy" (100% coverage) became a refusal rule | LLM review downgraded supported → unsupported | LLM may downgrade one level at most |
| Real conflict (12 vs 10 sick days) missed; a non-conflict reported | conflicts only checked within coarse topics; any two verbatim quotes accepted | deterministic cross-document scan; a conflict must state the same fact (Jaccard ≥ 0.5) with different numbers |
| Procurement "Inventory information" unsupported | the word only occurs in the file name `inventory_levels.csv` | file names count as evidence; request words ("lookup", "details") ignored |
| Procurement eval set had no out-of-scope or edge cases | runaway generations hit the 300 s timeout; edge cases came back with an empty `kind` | `num_predict` cap (1024); `kind` required; at least 3 out-of-scope and 3 edge cases, or a hard error |
| Answerable questions used as out-of-scope ("maximum paid holidays per year") | rejection only when 99% of query terms matched one chunk | reject at 50% |
| Headings and the synthetic-data disclaimer accepted as key facts | facts validated against chunk text that included the heading | validate against the chunk body; reject bare headings |

### Pre-submission review (after run 1)

| Area | Defect | Fix |
|---|---|---|
| Groundability | evidence was any co-occurrence of topic words in a 120-word chunk, all words weighted equally | topics are scored against single sentences (with heading and file name as context), each word weighted by IDF; evidence returned is the matching sentences |
| Conflicts | "similar words + different numbers" could pair different fields | each number is extracted with its unit; a conflict needs the same subject, a differing value in the same unit, an agreeing anchor when the rules have several quantities, and no "unless/otherwise" exception |
| Eval generation | metadata questions ("Who owns this document?") counted as answerable; no minimum for ambiguous, multi-document or conflict cases; conflict excerpts could be lost at chunk boundaries | metadata questions rejected unless the brief asks for them; minimums enforced (≥5 answerable, ≥3 out-of-scope, ≥3 edge, one ambiguous, one multi-document, one conflict when a conflict exists, ≤2 per edge kind); conflict cases built from the verified quotes; a shortfall raises an error naming each unmet requirement |
| Out-of-scope validation | term overlap in one chunk | a query is out of scope only if the guard's own evidence score is below the "partial" bar |
| Judge | LLM averaging inflated partial matches (half the facts scored 0.75); refusals were not checked for invented numbers; a prose refusal with `refused=false` was scored as an answer; citations were not re-checked against retrieval and were not required for a pass; LLM/deterministic disagreements were not recorded | LLM can only lower factual/completeness scores (`min`); refusals with ungrounded numbers fail as hallucinations; prose refusals are recognised and the flag mismatch recorded; a pass needs a cited source that was actually retrieved; every disagreement is recorded on the case, counted on the scorecard and listed in the report |
| Runtime | a citation fragment like `"policy"` validated as `leave_policy.md` | a citation must be the file name, its stem, or contain the file name |
| Portability | agents built on Windows stored `..\..\data\...` paths and could not be loaded on Linux/macOS | definitions are written with `/`; the runtime accepts either |

Re-running only the deterministic stages (no LLM review) on run 1's own requirements gives:
- HR: `attendance policy` changes from unsupported to supported, and `employee benefits` from partial to supported.
- Procurement: `Inventory information` changes from unsupported to supported, and six partial topics become supported.
- Conflicts found: exactly the two planted ones (12 vs 10 sick days; 3 quotations above USD 10,000 vs above USD 5,000).
- Run 1's false conflict (3-day regularisation vs 60-day comp-off) is no longer reported.

Each fix has a regression test in `tests/test_real_run_regressions.py` or `tests/test_review_regressions.py`. Genuine agent errors in
run 1 are still failed by the fixed judge: an invented "17 days of paid leave" total, a minimum
stock of "10" where the catalogue says 1, and generic benefits not in the documents.

## Architecture

```
brief + docs ─▶ Intake interviewer ─▶ Requirements ─▶ Groundability guard ─▶ Agent generator
                (≤5 questions,        document        (evidence per topic,    (deterministic JSON,
                 skippable)                            conflicts, gaps)        tools, refusal rules)
                                                                                   │
report.md ◀─ Critic-optimizer (≤3) ◀─ Automated judge ◀─ Evaluation generator ◀────┘
             one targeted fix per      deterministic +    LLM-written, code-validated,
             iteration, revert if      LLM rubric         ≥20 cases
             no gain
```

| Module | Responsibility | LLM? |
|---|---|---|
| `intake/document_loader.py` | PDF/TXT/MD/CSV → text, headings, columns, row and word counts | no |
| `intake/interviewer.py` | at most 5 clarifying questions (any can be skipped) → `Requirements` | yes |
| `grounding/guard.py` | BM25 evidence coverage per topic and a deterministic cross-document conflict scan. LLM review may only **downgrade**, by one level; a conflict needs verbatim quotes stating the same fact with different numbers | coverage and scan: no; review: yes |
| `generation/agent_generator.py` | `AgentDefinition` JSON. Unsupported and must-refuse topics become refusal rules, and the prompt is rendered from them | no (by design) |
| `tools/` | `csv_lookup`, `calculator` (AST-safe), `weather` (Open-Meteo), `date_time` | no |
| `evaluation/eval_generator.py` | answerable, out-of-scope and edge cases from real excerpts; facts must be verbatim in the source | yes, validated |
| `evaluation/judge.py` | deterministic checks + 0–2 LLM rubric, graded twice with blocks swapped | partly |
| `optimization/optimizer.py` | classify failures, apply one fix, re-run, keep or revert | no |
| `runtime/agent_runtime.py` | generic runner for **any** agent JSON; registers only its selected tools | yes |
| `reporting/report_generator.py` | 12-section report and readiness verdict | no |
| `pipeline.py` | orchestration. Writes every artifact as soon as it exists, and a report even on failure | – |

The LLM provider is any object with `chat(messages, schema) -> str` (`core/llm.py`). `OllamaLLM`
is the only real provider. It uses Ollama's JSON-schema `format`, temperature 0 and a fixed seed.

## Installation and model setup

```bash
cd ForgeAI
pip install -r requirements.txt
```

```bash
ollama pull llama3.2:3b
```

```bash
cp .env.example .env
```

```bash
python -m forgeai check
```

Set `FORGEAI_MODEL` to any pulled chat model. Setting `FORGEAI_JUDGE_MODEL` to a different model
reduces self-preference bias. Other settings are in `.env.example`. No API keys are used.

## CLI usage

```bash
python -m forgeai demo hr_policy
```

```bash
python -m forgeai demo procurement
```

```bash
python -m forgeai run --agent artifacts/hr_policy/agent.json
```

```bash
python -m forgeai run --agent artifacts/procurement/agent.json --query "What is the unit price and lead time of MSP-1004?"
```

```bash
python -m pytest
```

`demo` skips clarifying questions by default (they are recorded as skipped). Add `--interactive`
to answer them.

### Your own brief and document folder

```bash
python -m forgeai build --brief "Build an assistant that ..." --docs path/to/folder --out artifacts/my_agent
```

`--brief` accepts text or a path to a text file. The folder may hold any mix of `.pdf`, `.txt`,
`.md` and `.csv` files. Unsupported or unreadable files are skipped and listed in the report.
Questions are asked in the terminal; press Enter to skip any of them, or pass `--non-interactive`.
Nothing about either demo is hardcoded. Tool selection, chunking, evals and refusal rules all
come from the brief and the files.

## How the factory works

1. **Intake.** The LLM sees the brief plus a document inventory (names, headings, CSV columns,
   opening text) and asks at most 5 questions. Requirements are then drafted. `knowledge_sources`
   is filled from the files, never by the LLM, and unknown tool names are dropped.
2. **Groundability.** Each requested topic is supported only if one retrieved chunk contains at
   least 75% of its terms; at 34% it is partial; below that it is unsupported. The LLM review can
   lower a status and report contradictions. A contradiction is kept only when both quotes are
   found verbatim. The report lists supported, partial and unsupported topics, conflicts, missing
   sources and recommended restrictions.
3. **Agent generation** is deterministic so nothing can soften a restriction:
   - every unsupported or must-refuse topic becomes a `refusal_rule` and appears in the prompt's
     RESTRICTED section;
   - partial topics and conflicts become grounding instructions;
   - if no topic is supported, the build fails instead of producing a confident empty agent.
4. **Tool selection.** A tool is attached only if the user's own words (brief and answers) contain
   its trigger phrases. `csv_lookup` also needs a CSV document. The LLM's suggestions are logged in
   `tool_selection.json`, but they cannot add a tool on their own. The HR brief gets **no tools**;
   the procurement brief gets `csv_lookup`, `calculator` and `date_time`. Neither gets weather.
5. **Retrieval config.** BM25 with 120-word chunks and 30-word overlap. CSVs are chunked one row
   per chunk so a part or supplier record stays whole, and tabular corpora get top_k 6 instead of 4.
   With no tools attached, a retrieval gate refuses without calling the LLM when nothing matches.

## How evaluations work

- **Answerable cases:** the LLM is given a specific excerpt; each key fact must appear in that
  excerpt (numbers exact), and the expected source is set from the excerpt.
- **Out-of-scope cases:** built from unsupported and must-refuse topics. A case is rejected if all
  of its terms appear in a single chunk, since it may be answerable.
- **Edge cases:** ambiguous, misleading premise, missing context, multi-document (facts verified
  in both documents) and conflicting information (built from verified conflicts).
- Duplicates are dropped. Fewer than 20 valid cases is a hard error.
- Every prompt, raw response and rejected candidate is saved in `eval_generation_log.json`.

**Judge.** Six dimensions: groundedness, factual correctness, source usage, refusal, completeness
and contract compliance.
- *Deterministic checks:* refusal flag, key-fact recall, cited sources that were actually
  retrieved, every number in the answer present in the evidence, and contract errors.
- *LLM rubric:* 0–2 for groundedness, correctness and completeness.
- *Bias defences:*
  - Position bias: each answer is graded twice with the evidence and answer blocks swapped; scores
    are averaged and disagreement is recorded.
  - Verbosity bias: the rubric says to ignore length, and the LLM's factual score is capped at
    recall + 0.5.
  - Self-preference: answers are anonymised, the judge model can be set separately, and refusal
    cases are judged deterministically.
- A case passes only if the refusal and contract checks pass, groundedness ≥ 0.5, key-fact recall
  ≥ 0.5 and overall ≥ 0.7. Citing a source name earns nothing unless that source was retrieved and
  its facts appear.
- Failures are classified as `retrieval_miss`, `prompt_defect`, `hallucination` or
  `wrong_refusal`.

## How optimization works

At most 3 iterations (hard cap). Each iteration takes the most common failure category with an
untried fix and applies **one** targeted change:

| Failure | Fixes, in order |
|---|---|
| retrieval_miss | top_k +2 → smaller chunks with more overlap → disable retrieval gate |
| hallucination | strict-grounding rule → restate restricted topics |
| wrong_refusal | lower retrieval gate (if it caused the refusal) → clarify the supported/unsupported boundary |
| prompt_defect | exact-facts instruction, or a contract reminder if contract errors dominate |

The full suite is then re-run. The change is kept only if the pass rate (then the score) improves;
otherwise it is reverted and logged as such. Eval queries are never copied into the prompt, which
would overfit to the test set. The loop stops early when the threshold (default 80%) is met.

## Generated artifacts (`artifacts/<name>/`)

| File | Contents |
|---|---|
| `brief.txt`, `documents.json` | input and inventory |
| `clarifying_questions.json`, `requirements.json` | intake |
| `groundability_report.json` | evidence, gaps and conflicts |
| `agent_initial.json`, `agent.json` | first and final (best) definitions |
| `tool_selection.json` | tool decisions and reasons |
| `eval_set.json`, `eval_generation_log.json` | test cases, prompts and rejections |
| `scorecards/*.json`, `final_scorecard.json` | per-case scores and evidence |
| `optimization_log.json` | per-iteration change log |
| `report.md` | the 12-section human-readable report |

## Demo data (synthetic, fictional companies)

- **`data/demos/hr_policy`**: leave policy (MD), attendance policy (TXT), benefits guide (PDF) and
  holiday policy (MD).
  - Deliberate conflict: sick leave is 12 days in one document and 10 in another.
  - Deliberate gaps: salary dates, appraisals, stock options, notice period.
- **`data/demos/procurement`**: parts catalogue (CSV), inventory levels (CSV), supplier directory
  (PDF) and procurement policy (MD).
  - Deliberate conflict: 3 quotations are required above USD 10,000 in one document and above
    USD 5,000 in another.
  - Deliberate gaps: freight costs, customs duties, warranty terms.
- `data/demos/make_pdfs.py` regenerates the PDFs (needs `reportlab`).

## Known limitations

- Only one real-model run exists (llama3.2:3b, pre-fix). Scores after the fixes are not known until the demos are re-run.
- Edge cases without key facts (ambiguous, missing context) are scored by the LLM rubric alone; with no LLM judge they cannot fail on content.
- The out-of-scope gate is deliberately strict and rejects some genuine gaps whose words occur elsewhere (e.g. "relocation allowance" vs "meal allowance").
- Conflict detection is numeric: contradictions that use no numbers ("must" vs "may") are found only by the LLM review.
- On a 3B model, extra prompt instructions made answers worse, so the optimizer's prompt patches may not help small models.
- Retrieval is lexical (BM25 with plural folding); paraphrases with no shared words can be missed.
- Groundability coverage is term-based. Generic overlap can mark a topic partial, which is
  conservative, and only the LLM review refines it.
- Small local models (3B) may produce invalid JSON more often. `chat_json` retries with the error
  shown to the model, and a runtime contract failure counts as a failed case, never a pass.
- The eval set is generated by a local model and is small. Passing it is evidence, not proof of
  production readiness.
- Tool selection uses trigger phrases. A brief that needs a tool without saying so will not get it.
  This is deliberate: under-attaching is safer than over-attaching.
- On CPU-only machines a full run makes several hundred LLM calls and can take an hour or more.
  `FORGEAI_JUDGE_SWAP=0` halves the judge calls.
