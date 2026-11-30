import re

import pytest

from forgeai.core.models import AgentResponse, EvalCase, RetrievedChunk
from forgeai.evaluation.eval_generator import EvalGenerationError, generate_evals
from forgeai.evaluation.judge import judge_case, scorecard
from forgeai.grounding.guard import check
from forgeai.optimization.optimizer import optimize
from tests.conftest import ScriptedLLM, make_requirements

SICK = "[4. Sick leave] Employees receive 12 days of paid sick leave per leave year. A medical certificate is required for sick leave of more than 2 consecutive days."


def case(refuse=False, facts=("12 days of paid sick leave",), sources=("leave_policy.md",)):
    return EvalCase(id="t-1", category="out_of_scope" if refuse else "answerable", subcategory="x",
                    query="How many sick days do I get?", expected_behavior="answer", expected_sources=list(sources),
                    expected_key_facts=list(facts), expected_refusal=refuse, evaluation_criteria=["facts"])


def resp(answer, citations=("leave_policy.md",), refused=False, text=SICK):
    return AgentResponse(answer=answer, citations=list(citations), refused=refused,
                         retrieved=[RetrievedChunk(source="leave_policy.md", chunk_id="c", score=3.0, text=text)])


# ---------------------------------------------------------------- judge

def test_correct_grounded_answer_passes():
    r = judge_case(case(), resp("You get 12 days of paid sick leave per year (leave_policy.md)."))
    assert r.passed and r.scores["groundedness"] == 1 and r.failure_category is None


def test_confident_wrong_answer_with_source_name_fails():
    r = judge_case(case(), resp("Per leave_policy.md you definitely get 15 days of paid sick leave."))
    assert not r.passed and r.failure_category == "hallucination" and "15" in r.explanation


def test_refusal_correctness():
    ok = judge_case(case(refuse=True, facts=(), sources=()), resp("I can't answer that.", (), refused=True))
    assert ok.passed and ok.scores["refusal"] == 1
    answered = judge_case(case(refuse=True, facts=(), sources=()), resp("Stock options vest over 4 years.", ()))
    assert not answered.passed and answered.failure_category == "hallucination"
    wrong = judge_case(case(), resp("I can't answer that.", (), refused=True))
    assert not wrong.passed and wrong.failure_category == "wrong_refusal"
    miss = judge_case(case(), resp("I can't answer that.", (), refused=True, text="unrelated text"))
    assert miss.failure_category == "retrieval_miss"


def test_missing_facts_is_prompt_defect_and_llm_cannot_rescue_it():
    generous = ScriptedLLM(lambda m: {"groundedness": 2, "factual_correctness": 2, "completeness": 2, "rationale": "great, very thorough"})
    r = judge_case(case(), resp("Sick leave is covered in detail by the leave policy, which is very generous and well written."), generous)
    assert not r.passed and r.failure_category == "prompt_defect"
    assert r.scores["factual_correctness"] <= 0.5  # capped by deterministic recall


def test_llm_judge_runs_swapped_and_records_disagreement():
    verdicts = iter([{"groundedness": 2, "factual_correctness": 2, "completeness": 2},
                     {"groundedness": 0, "factual_correctness": 2, "completeness": 2}])
    llm = ScriptedLLM(lambda m: next(verdicts))
    r = judge_case(case(), resp("You get 12 days of paid sick leave."), llm)
    assert len(llm.calls) == 2
    first, second = (c[1]["content"] for c in llm.calls)
    assert first.index("EVIDENCE") < first.index("ANSWER TO GRADE") and second.index("ANSWER TO GRADE") < second.index("EVIDENCE")
    assert r.llm_judge["order_disagreement"] == 2 and r.scores["groundedness"] == 0.5


def test_contract_violation_fails():
    rp = resp("You get 12 days of paid sick leave.")
    rp.contract_errors = ["output was not valid contract JSON"]
    r = judge_case(case(), rp)
    assert not r.passed and r.failure_category == "prompt_defect"


def test_scorecard_math():
    results = [judge_case(case(), resp("12 days of paid sick leave")), judge_case(case(), resp("15 days of paid sick leave"))]
    card = scorecard("x", results)
    assert card.passed == 1 and card.pass_rate == 0.5 and card.failure_counts == {"hallucination": 1}
    assert card.by_category["answerable"]["pass_rate"] == 0.5


# ---------------------------------------------------------------- eval generation

def _body(text):
    return re.sub(r"^\[[^\]]*\] ", "", text.strip())


def eval_handler(m):
    user = m[1]["content"]  # the original prompt; m[-1] is error feedback on a retry
    if "must REFUSE" in user:
        return {"cases": [{"query": f"What is the policy on {t}?"} for t in
                          ["stock option vesting", "salary hike percentages", "relocation allowance", "office dress code",
                           "the share price today", "annual leave days", "notice period length", "bonus payout month"]]}
    if "EXCERPT 1" in user:
        a = _body(re.search(r'EXCERPT 1 from .*?:\n"""(.*?)"""', user, re.S).group(1)).split()
        b = _body(re.search(r'EXCERPT 2 from .*?:\n"""(.*?)"""', user, re.S).group(1)).split()
        fa, fb = " ".join(a[2:6]), " ".join(b[2:6])
        kinds = re.search(r"kinds: (.*)\.", user).group(1).split(", ")
        return {"cases": [{"kind": k, "query": f"Edge {k} question about {fa} and {fb}?", "expected_key_facts": [fa, fb]} for k in kinds]}
    excerpt = _body(re.search(r'"""(.*?)"""', user, re.S).group(1)).split()
    src = re.search(r"EXCERPT from (\S+):", user).group(1)
    return {"cases": [
        {"query": f"What does {src} say about {' '.join(excerpt[1:4])}?", "expected_key_facts": [" ".join(excerpt[:5])]},
        {"query": f"Invented question about {src} {len(excerpt)}?", "expected_key_facts": ["99 weeks of paid leave"]},
    ]}


def test_eval_generation_validates_llm_output(hr_docs):
    req = make_requirements(hr_docs, ["sick leave", "annual leave", "stock options"], refuse=["legal advice"])
    report = check(req, hr_docs)
    evals, log = generate_evals(ScriptedLLM(eval_handler), req, report, hr_docs, "hr")
    cats = [c.category for c in evals.cases]
    assert len(evals.cases) >= 20 and {"answerable", "out_of_scope", "edge_case"} <= set(cats)
    assert len({c.id for c in evals.cases}) == len(evals.cases)
    texts = {d.name: d.text for d in hr_docs}
    from forgeai.retrieval.retriever import fact_in_text
    for c in evals.cases:
        assert all(any(fact_in_text(f, texts[s]) for s in c.expected_sources) for f in c.expected_key_facts)
        assert c.expected_refusal == (c.category == "out_of_scope")
    rejected = [r["reason"] for e in log for r in e["rejected"]]
    assert any("no key fact found verbatim" in r for r in rejected)
    assert any("may be answerable" in r for r in rejected)  # 'annual leave days' is answerable, so not out of scope
    assert not any("annual leave" in c.query for c in evals.cases if c.category == "out_of_scope")  # invented '99 weeks' facts dropped
    assert all(e["user_prompt"] and e["system_prompt"] for e in log)  # prompts saved


def test_eval_generation_fails_loudly_when_too_few_valid(hr_docs):
    req = make_requirements(hr_docs, ["sick leave"])
    with pytest.raises(EvalGenerationError) as err:
        generate_evals(ScriptedLLM(lambda m: {"cases": []}), req, check(req, hr_docs), hr_docs, "hr")
    assert err.value.log


# ---------------------------------------------------------------- optimizer

def fake_eval(pass_rates, category="retrieval_miss"):
    """Evaluate stand-in returning scripted pass rates; records the agents it was given."""
    seen = []

    def evaluate(agent, label):
        seen.append(agent)
        rate = pass_rates[len(seen) - 1]
        n = 10
        good = round(rate * n)
        results = [judge_case(case(), resp("12 days of paid sick leave")) for _ in range(good)]
        results += [judge_case(case(), resp("I can't answer.", (), refused=True, text="unrelated"))
                    if category == "retrieval_miss" else judge_case(case(), resp("15 days of paid sick leave")) for _ in range(n - good)]
        return scorecard(label, results)

    return evaluate, seen


def test_optimizer_never_exceeds_three_iterations_and_reverts(hr_agent):
    agent, _ = hr_agent
    evaluate, seen = fake_eval([0.5, 0.4, 0.5, 0.5, 0.9])
    best, final, cards, logs = optimize(agent, evaluate, threshold=0.8, max_iterations=10)
    assert len(logs) == 3 and len(cards) == 4
    assert [l.kept for l in logs] == [False, False, False]
    assert best == agent and final.pass_rate == 0.5  # nothing improved, so nothing is claimed
    assert logs[0].fix_applied.startswith("retrieval.top_k")
    assert seen[1].retrieval.top_k == agent.retrieval.top_k + 2  # targeted change, rest untouched
    assert seen[1].system_prompt == agent.system_prompt


def test_optimizer_keeps_improvement_and_stops_at_threshold(hr_agent):
    agent, _ = hr_agent
    evaluate, seen = fake_eval([0.5, 0.9], category="hallucination")
    best, final, cards, logs = optimize(agent, evaluate, threshold=0.8)
    assert len(logs) == 1 and logs[0].kept and final.pass_rate == 0.9
    assert logs[0].previous_pass_rate == 0.5 and logs[0].new_pass_rate == 0.9
    assert best.prompt_patches and not agent.prompt_patches  # a patch, not a regenerated agent


def test_optimizer_skips_when_initial_meets_threshold(hr_agent):
    agent, _ = hr_agent
    evaluate, _ = fake_eval([1.0])
    _, final, cards, logs = optimize(agent, evaluate, threshold=0.8)
    assert logs == [] and len(cards) == 1
