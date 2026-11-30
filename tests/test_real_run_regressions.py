"""Regression tests for defects found by the first real Ollama run (llama3.2:3b, run 1 in the README)."""
import pytest

from forgeai.evaluation.eval_generator import EvalGenerationError, generate_evals
from forgeai.grounding.guard import check, numeric_conflicts
from forgeai.retrieval.retriever import fact_in_text
from tests.conftest import ScriptedLLM, make_requirements
from tests.test_eval_judge_optimizer import eval_handler


def test_judge_matches_the_answering_part_of_a_fact():
    # run 1 marked these correct answers as missing their key fact
    assert fact_in_text("Policy owner: HR Operations", "HR Operations", "Who is the policy owner of the leave policy?")
    assert fact_in_text("Location: Piraeus, Greece.", "Piraeus, Greece", "What is the location of supplier SUP-08?")
    assert fact_in_text("part_number: MSP-1001 | vessel: MV Coral Star | on_hand: 6", "6",
                        "What is the current stock level of MSP-1001 on the MV Coral Star?")
    assert fact_in_text("unit_price_usd: 420.00", "USD 420", "What is the price of the fuel injector nozzle?")
    # ...but wrong values and missing content still fail
    assert not fact_in_text("part_number: MSP-1004 | minimum_stock: 1", "10", "What is the minimum stock for MSP-1004?")
    assert not fact_in_text("Policy owner: HR Operations", "Total Rewards team", "Who owns the leave policy?")
    assert not fact_in_text("start between 08:00 and 10:00", "start between 09:00 and 10:00")  # times are not labels


def test_conflict_scan_finds_exactly_the_planted_conflicts(hr_docs, proc_docs):
    # run 1 reported a non-conflict (3-day regularisation vs 60-day comp-off) and missed 12 vs 10 sick days
    hr = numeric_conflicts(hr_docs)
    assert len(hr) == 1 and {hr[0].source_a, hr[0].source_b} == {"leave_policy.md", "attendance_policy.txt"}
    proc = numeric_conflicts(proc_docs)
    assert {(c.source_a, c.source_b) for c in proc} == {("procurement_policy.md", "supplier_directory.pdf")}
    assert all("5,000" in c.quote_b for c in proc)
    assert not any("Payment" in c.quote_a for c in proc)  # "60 days unless the directory states otherwise" is an exception, not a conflict


def test_llm_downgrade_is_one_level(hr_docs):
    # run 1: the LLM review turned 'attendance policy' (coverage 1.0) into a refusal rule
    req = make_requirements(hr_docs, ["attendance policy"])
    g = check(req, hr_docs, ScriptedLLM(lambda m: {"support": "unsupported", "reason": "no concrete facts", "conflicts": []}))
    assert [t.topic for t in g.partially_supported] == ["attendance policy"] and not g.unsupported


def test_file_name_counts_as_evidence(proc_docs):
    # run 1: 'Inventory information' was unsupported although inventory_levels.csv exists
    g = check(make_requirements(proc_docs, ["Inventory information", "Part number lookup"]), proc_docs)
    assert {t.topic for t in g.supported} == {"Inventory information", "Part number lookup"}


def test_eval_set_must_contain_refusal_and_edge_cases(hr_docs):
    # run 1 (procurement): every out-of-scope call timed out and edge cases had no 'kind', leaving 20 answerable-only cases
    def handler(m):
        user = m[1]["content"]
        if "must REFUSE" in user:
            return "timeout-like garbage"
        if "EXCERPT 1" in user:
            return {"cases": [{"kind": "", "query": "What is the minimum stock level?", "expected_key_facts": []}]}
        return eval_handler(m)

    req = make_requirements(hr_docs, ["sick leave", "annual leave"])
    with pytest.raises(EvalGenerationError) as err:
        generate_evals(ScriptedLLM(handler), req, check(req, hr_docs), hr_docs, "hr", min_cases=5)
    msg = str(err.value)
    assert "out_of_scope: 0 valid, need 3" in msg and "edge_case: 0 valid, need 3" in msg
    assert "no valid 'ambiguous' edge case" in msg and "no valid 'conflicting_information' edge case" in msg  # HR has a verified conflict


def test_answerable_questions_are_not_accepted_as_out_of_scope(hr_docs):
    # run 1: "maximum number of paid holidays per year" (answer: 12) was used as an out-of-scope case
    def handler(m):
        if "must REFUSE" in m[1]["content"]:
            return {"cases": [{"query": "What is the maximum number of paid holidays I can take per year?"},
                              {"query": "What is the policy on working hours for new employees?"}]
                    + [{"query": f"What is the policy on {t}?"} for t in ["stock option vesting", "bonus payout month", "relocation allowance", "notice period length"]]}
        return eval_handler(m)

    req = make_requirements(hr_docs, ["sick leave", "public holidays", "working hours"])
    evals, _ = generate_evals(ScriptedLLM(handler), req, check(req, hr_docs), hr_docs, "hr")
    oos = [c.query for c in evals.cases if c.category == "out_of_scope"]
    assert not any("paid holidays" in q or "working hours" in q for q in oos)


def test_out_of_scope_retries_feed_back_rejections(hr_docs):
    # run 2 (HR): every retry sent the same prompt, so the 3B model (temperature 0) repeated the same
    # answerable questions three times and only 1 out-of-scope case survived
    answerable = [{"query": q} for q in ["How many paid sick leaves do I get per year?", "What is the company policy on remote work?",
                                         "What is the policy on taking leave for bereavement?"]]

    def handler(m):
        user = m[1]["content"]
        if "must REFUSE" in user:
            if "ALREADY REJECTED" not in user:
                return {"cases": answerable}  # what a deterministic model returns for the bare prompt
            assert "remote work" in user  # earlier rejections are listed
            return {"cases": [{"query": f"What is the policy on {t}?"} for t in ["stock option vesting", "bonus payout month", "dress code"]]}
        return eval_handler(m)

    req = make_requirements(hr_docs, ["sick leave", "annual leave", "remote work"], refuse=["legal advice"])
    evals, log = generate_evals(ScriptedLLM(handler), req, check(req, hr_docs), hr_docs, "hr")
    assert sum(c.category == "out_of_scope" for c in evals.cases) >= 3
    prompts = [e["user_prompt"] for e in log if e["category"] == "out_of_scope"]
    assert len(prompts) >= 2 and prompts[0] != prompts[1]


def test_bare_heading_is_not_a_key_fact(hr_docs):
    # run 1: '[BLUEFIN ... ATTENDANCE AND WORKING HOURS POLICY]' was accepted as an expected fact
    def handler(m):
        user = m[1]["content"]
        if "EXCERPT from" in user and "[" in user:
            heading = user.split('"""', 1)[1].split("]", 1)[0] + "]"
            return {"cases": [{"query": "Unique heading question?", "expected_key_facts": [heading]}] + eval_handler(m)["cases"]}
        return eval_handler(m)

    req = make_requirements(hr_docs, ["sick leave"])
    evals, log = generate_evals(ScriptedLLM(handler), req, check(req, hr_docs), hr_docs, "hr")
    assert "Unique heading question?" not in [c.query for c in evals.cases]
