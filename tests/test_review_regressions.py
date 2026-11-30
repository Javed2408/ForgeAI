"""Regression tests for the pre-submission review: groundability evidence, conflict validation,
evaluation diversity, and judge scoring."""
import json

import pytest

from forgeai.core.models import AgentResponse, EvalCase, RetrievedChunk
from forgeai.evaluation.eval_generator import EvalGenerationError, coverage_problems, generate_evals
from forgeai.evaluation.judge import judge_case
from forgeai.grounding.guard import EvidenceIndex, assess_topic, check, incompatible
from forgeai.runtime.agent_runtime import AgentRuntime
from tests.conftest import ScriptedLLM, make_requirements
from tests.test_eval_judge_optimizer import eval_handler

# ---------------------------------------------------------------- P1 groundability


def test_evidence_comes_from_the_topics_own_document(hr_docs):
    ev = EvidenceIndex(hr_docs)
    for topic, doc in [("leave policy", "leave_policy.md"), ("attendance policy", "attendance_policy.txt"),
                       ("employee benefits", "employee_benefits.pdf"), ("medical insurance", "employee_benefits.pdf")]:
        r = assess_topic(ev, topic)
        assert r.status == "supported" and r.evidence[0].source == doc, (topic, r.evidence[:1])


def test_generic_words_do_not_create_support(hr_docs, proc_docs):
    ev = EvidenceIndex(hr_docs)
    # 'employee' is in almost every sentence; 'parking' is in none
    assert assess_topic(ev, "employee parking").status == "unsupported"
    # words scattered over unrelated sentences ("deducted from salary", "date of joining") are not evidence
    assert assess_topic(ev, "salary payment dates").status == "unsupported"
    pev = EvidenceIndex(proc_docs)
    assert assess_topic(pev, "freight costs").status == "unsupported"
    assert assess_topic(pev, "Inventory information").status == "supported"


# ---------------------------------------------------------------- P2 conflicts

UNRELATED = [
    # run 1's false positive: different procedures that both mention days
    ("A missed check-in must be regularised in PeopleDesk within 3 working days.",
     "Employees asked to work on a public holiday receive one compensatory off day, to be used within 60 days, as set out in the attendance policy."),
    # related terminology, different leave types
    ("Employees receive 8 days of casual leave per leave year.", "Employees are entitled to 10 days of paid sick leave per calendar year."),
    ("Casual leave cannot be taken for more than 3 consecutive days.", "A medical certificate is required for sick leave of more than 2 consecutive days."),
    # different tiers of the same rule are not a contradiction
    ("Purchase orders above USD 1,000 require at least 2 competitive quotations.", "Orders above USD 5,000 require three quotations."),
    # a default with an explicit exception
    ("Standard payment terms are 60 days from invoice unless the Supplier Directory states otherwise.", "Payment terms: 30 days."),
    # same values worded differently ("one" == 1)
    ("Approved work on a weekly off or a public holiday earns one compensatory off day, which must be used within 60 days.",
     "Employees asked to work on a public holiday receive one compensatory off day, to be used within 60 days, as set out in the attendance policy."),
]
REAL = [
    ("Employees receive 12 days of paid sick leave per leave year.", "Employees are entitled to 10 days of paid sick leave per calendar year."),
    ("Purchase orders above USD 10,000 require at least 3 competitive quotations.", "Orders above USD 5,000 require three quotations."),
]


@pytest.mark.parametrize("a,b", UNRELATED)
def test_unrelated_quotations_are_not_conflicts(a, b):
    assert not incompatible(a, b) and not incompatible(b, a)


@pytest.mark.parametrize("a,b", REAL)
def test_same_field_incompatible_values_are_conflicts(a, b):
    assert incompatible(a, b) and incompatible(b, a)


def test_llm_proposed_unrelated_conflict_is_rejected(hr_docs):
    bogus = {"source_a": "attendance_policy.txt", "quote_a": UNRELATED[0][0], "source_b": "holiday_policy.md", "quote_b": UNRELATED[0][1],
             "explanation": "3 vs 60 days"}
    g = check(make_requirements(hr_docs, ["attendance policy"]), hr_docs, ScriptedLLM(lambda m: {"support": "supported", "conflicts": [bogus]}))
    assert [{c.source_a, c.source_b} for c in g.conflicts] == [{"leave_policy.md", "attendance_policy.txt"}]  # only the real one


# ---------------------------------------------------------------- P3 evaluation diversity


def _case(cat, sub, i):
    return EvalCase(id=f"{cat}-{i}", category=cat, subcategory=sub, query=f"question number {i}?", expected_behavior="b",
                    expected_sources=[], expected_key_facts=[], expected_refusal=cat == "out_of_scope", evaluation_criteria=["c"])


def test_coverage_problems_names_every_gap():
    answerable_only = [_case("answerable", "single_document", i) for i in range(20)]  # run 1 procurement
    problems = coverage_problems(answerable_only, conflicts=1, min_cases=20)
    assert "out_of_scope: 0 valid, need 3" in problems and "edge_case: 0 valid, need 3" in problems
    assert {"no valid 'ambiguous' edge case", "no valid 'multi_document' edge case", "no valid 'conflicting_information' edge case"} <= set(problems)
    full = (answerable_only[:12] + [_case("out_of_scope", "unsupported_topic", i) for i in range(3)]
            + [_case("edge_case", k, i) for i, k in enumerate(["ambiguous", "multi_document", "conflicting_information", "missing_context", "ambiguous"])])
    assert coverage_problems(full, conflicts=1, min_cases=20) == []
    assert coverage_problems(full[3:], conflicts=0, min_cases=20) == ["17 valid cases, need 20"]


def metadata_handler(m):
    user = m[1]["content"]
    if "EXCERPT from" in user:
        base = eval_handler(m)["cases"]
        return {"cases": [{"query": "Who is the policy owner of this document?", "expected_key_facts": ["Policy owner: HR Operations"]},
                          {"query": "What revision is this policy document?", "expected_key_facts": ["Version 3.2"]}] + base}
    return eval_handler(m)


def test_metadata_questions_are_rejected_unless_requested(hr_docs):
    req = make_requirements(hr_docs, ["sick leave", "annual leave", "public holidays"])
    evals, log = generate_evals(ScriptedLLM(metadata_handler), req, check(req, hr_docs), hr_docs, "hr")
    assert not any("owner" in c.query or "revision" in c.query for c in evals.cases)
    assert any("metadata" in r["reason"] for e in log for r in e["rejected"])
    # ...but if the brief asks for document ownership, it is a real capability
    req2 = make_requirements(hr_docs, ["sick leave", "annual leave", "policy ownership"])
    evals2, _ = generate_evals(ScriptedLLM(metadata_handler), req2, check(req2, hr_docs), hr_docs, "hr")
    assert any("owner" in c.query for c in evals2.cases)


def test_generated_set_has_required_kinds_and_a_conflict_case(hr_docs):
    req = make_requirements(hr_docs, ["sick leave", "annual leave", "medical insurance", "stock options"])
    report = check(req, hr_docs)
    evals, _ = generate_evals(ScriptedLLM(eval_handler), req, report, hr_docs, "hr")
    kinds = [c.subcategory for c in evals.cases if c.category == "edge_case"]
    assert {"ambiguous", "multi_document", "conflicting_information"} <= set(kinds)
    assert max(kinds.count(k) for k in set(kinds)) <= 2
    conflict = next(c for c in evals.cases if c.subcategory == "conflicting_information")
    assert set(conflict.expected_sources) == {"leave_policy.md", "attendance_policy.txt"}
    assert coverage_problems(evals.cases, len(report.conflicts), 20) == []


def test_too_few_valid_cases_is_reported_not_padded(hr_docs):
    def junk(m):  # every answerable fact is invented, so nothing can be verified
        user = m[1]["content"]
        if "EXCERPT from" in user:
            return {"cases": [{"query": f"Invented {len(m)} {hash(user) % 997}?", "expected_key_facts": ["99 weeks of paid leave"]}]}
        return eval_handler(m)

    req = make_requirements(hr_docs, ["sick leave", "stock options"])
    with pytest.raises(EvalGenerationError, match="answerable: 0 valid, need 5"):
        generate_evals(ScriptedLLM(junk), req, check(req, hr_docs), hr_docs, "hr")


# ---------------------------------------------------------------- P4 judge

SICK = "Employees receive 12 days of paid sick leave per leave year. A medical certificate is required for more than 2 consecutive days."


def case(refuse=False, facts=("12 days of paid sick leave", "medical certificate is required for more than 2 consecutive days")):
    return EvalCase(id="t", category="out_of_scope" if refuse else "answerable", subcategory="x", query="Tell me about sick leave",
                    expected_behavior="b", expected_sources=[] if refuse else ["leave_policy.md"], expected_key_facts=[] if refuse else list(facts),
                    expected_refusal=refuse, evaluation_criteria=["c"])


def resp(answer, citations=("leave_policy.md",), refused=False):
    return AgentResponse(answer=answer, citations=list(citations), refused=refused,
                         retrieved=[RetrievedChunk(source="leave_policy.md", chunk_id="c", score=3.0, text=SICK)])


def generous():
    return ScriptedLLM(lambda m: {"groundedness": 2, "factual_correctness": 2, "completeness": 2, "rationale": "fully correct"})


def test_partial_fact_match_is_not_inflated_by_the_llm():
    r = judge_case(case(), resp("You get 12 days of paid sick leave."), generous())
    assert r.scores["factual_correctness"] == 0.5 and r.scores["completeness"] == 0.5  # was 0.75 before the fix
    # LLM said 1.0, verified recall is 0.5: the gap is recorded, not silently resolved
    assert any("verified fact recall is 0.50" in d for d in r.judge_disagreements) and "DISAGREEMENT" in r.explanation


def test_llm_rationale_contradicting_checks_is_recorded():
    r = judge_case(case(), resp("Sick leave is generous and you get 15 days."), generous())
    assert not r.passed and r.failure_category == "hallucination"
    assert any("not in the evidence" in d for d in r.judge_disagreements)
    assert any("factual_correctness" in d for d in r.judge_disagreements)


def test_refusal_with_invented_content_fails():
    r = judge_case(case(refuse=True), resp("I can't answer that from the available documents. Usually it is 30 days.", (), refused=True))
    assert not r.passed and r.failure_category == "hallucination" and "30" in r.explanation


def test_refusal_written_in_prose_is_recognised_and_recorded():
    r = judge_case(case(refuse=True), resp("The documents do not cover stock options.", (), refused=False))
    assert r.passed and r.refused
    assert any("refusal flag was false" in d for d in r.judge_disagreements)
    # a prose 'not covered' remark inside a real answer with facts is NOT a refusal
    r2 = judge_case(case(), resp("You get 12 days of paid sick leave; carry-over is not covered in the documents."))
    assert not r2.refused


def test_citation_must_be_a_retrieved_source():
    unretrieved = judge_case(case(), resp("12 days of paid sick leave; medical certificate is required for more than 2 consecutive days.",
                                          ("leave_policy.md", "employee_benefits.pdf")))
    assert unretrieved.scores["source_usage"] == 1.0  # the real retrieved source still counts
    only_fake = judge_case(case(), resp("12 days of paid sick leave; medical certificate is required for more than 2 consecutive days.",
                                        ("employee_benefits.pdf",)))
    assert only_fake.scores["source_usage"] == 0.0 and not only_fake.passed


def test_runtime_rejects_citation_fragments(hr_agent):
    _, folder = hr_agent
    llm = ScriptedLLM(lambda m: {"action": "final", "answer": "12 days of paid sick leave.", "citations": ["policy", "md", "leave_policy", "leave_policy.md, section 4"], "refused": False})
    r = AgentRuntime.from_file(folder / "agent.json", llm).ask("How many days of sick leave do I get?")
    assert r.citations == ["leave_policy.md"]  # bare stem and 'name, section' both resolve to the real file
    assert set(r.invalid_citations) == {"policy", "md"}


def test_agent_built_on_windows_loads_anywhere(hr_agent):
    # run 1 was generated on Windows: knowledge_base paths were "..\\..\\data\\demos\\..."
    agent, folder = hr_agent
    assert all("\\" not in p for p in agent.knowledge_base.documents)
    data = agent.model_dump()
    data["knowledge_base"]["documents"] = [p.replace("/", "\\") for p in agent.knowledge_base.documents]
    (folder / "win.json").write_text(json.dumps(data))
    assert AgentRuntime.from_file(folder / "win.json", ScriptedLLM(lambda m: {})).index.chunks


def test_scorecard_counts_disagreements_and_report_shows_them(tmp_path):
    from forgeai.evaluation.judge import scorecard
    from forgeai.reporting.report_generator import render

    card = scorecard("initial", [judge_case(case(), resp("You get 12 days of paid sick leave."), generous())])
    assert card.judge_disagreements == 1
    md = render({"name": "x", "brief": "b", "stages": [], "threshold": 0.8, "timestamp": "t", "scorecards": [card], "final": card})
    assert "Judge disagreements" in md and "| 1 |" in md
    json.loads(card.model_dump_json())  # serialisable


def test_report_describes_current_groundability_method(hr_docs):
    from forgeai.reporting.report_generator import render

    req = make_requirements(hr_docs, ["sick leave", "stock options"])
    md = render({"name": "x", "brief": "b", "stages": [], "threshold": 0.8, "timestamp": "t",
                 "requirements": req, "groundability": check(req, hr_docs)})
    assert "term-based" not in md and "| Evidence score |" in md
    assert "single sentences" in md and "IDF-weighted" in md and "heading and file name" in md
