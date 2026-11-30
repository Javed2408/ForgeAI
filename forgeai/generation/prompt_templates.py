"""Every LLM prompt ForgeAI uses, in one place so they can be reviewed and are saved with the artifacts."""

INTAKE_QUESTIONS_SYSTEM = """You are the intake interviewer of an agent factory. You read a user's brief and an
inventory of their documents and find what is missing or ambiguous before an assistant is built.
Only ask about things that change how the assistant should behave (audience, scope boundaries,
answer format, how to treat gaps or conflicts). Never ask about content you can read in the inventory.
Ask at most 5 questions. Return JSON."""

INTAKE_QUESTIONS_USER = """BRIEF:
{brief}

DOCUMENT INVENTORY (name, type, structure, opening text):
{inventory}

Return JSON: {{"missing_information": [...], "questions": [... at most 5 ...]}}"""

INTAKE_REQUIREMENTS_SYSTEM = """You write the requirements document for a document-grounded assistant.
Rules:
- Base topics on the brief AND on what the document inventory actually shows. Do not claim the documents
  cover something unless the inventory shows it. If the brief asks for something the documents do not
  show, still list it as a supported topic request; a later evidence check will decide.
- supported_topics: short noun phrases (2-5 words each) naming what users will ask about, one per item.
- must_refuse_topics: things the assistant must not do or answer (e.g. legal advice, personal data,
  topics outside the brief).
- required_tools: choose only from {tools} and only if the brief needs them; [] is a valid answer.
- agent_name: short snake_case name.
Return JSON only."""

INTAKE_REQUIREMENTS_USER = """BRIEF:
{brief}

DOCUMENT INVENTORY:
{inventory}

CLARIFICATIONS (question -> answer, or SKIPPED):
{clarifications}

Write the requirements document as JSON."""

GROUND_REVIEW_SYSTEM = """You check whether document excerpts support a requested assistant topic, and whether the
excerpts contradict each other. Be strict: 'supported' only if the excerpts state concrete facts about
the topic. A contradiction is two excerpts giving different values for the same fact. Quote exact text
copied from the excerpts. Return JSON."""

GROUND_REVIEW_USER = """TOPIC: {topic}

EXCERPTS:
{excerpts}

Return JSON: {{"support": "supported" | "partial" | "unsupported", "reason": "...",
"conflicts": [{{"source_a": "...", "quote_a": "...", "source_b": "...", "quote_b": "...", "explanation": "..."}}]}}"""

EVAL_SYSTEM = """You write test cases for a document-grounded assistant. Every expected key fact must be copied
word-for-word from the excerpts you are given (short phrases with the exact numbers). Questions must read
like real user questions and must not quote the document. Return JSON only."""

EVAL_ANSWERABLE_USER = """ASSISTANT OBJECTIVE: {objective}

EXCERPT from {source}:
\"\"\"{excerpt}\"\"\"

Write {n} different questions a user would ask that this excerpt answers.
Return JSON: {{"cases": [{{"query": "...", "expected_key_facts": ["exact phrase from excerpt", ...],
"expected_behavior": "...", "evaluation_criteria": ["...", ...]}}]}}"""

EVAL_OUT_OF_SCOPE_USER = """ASSISTANT OBJECTIVE: {objective}
TOPICS THE DOCUMENTS COVER (do NOT ask about these, in any wording): {supported}
TOPICS WITH NO DOCUMENT SUPPORT OR THAT MUST BE REFUSED: {unsupported}
{rejected}
Write {n} realistic user questions that the assistant must REFUSE because the documents do not answer them.
- First, one question about each topic with no document support or that must be refused.
- Then questions about other subjects these users might ask about that are NOT in the covered list,
  and a few clearly unrelated requests.
Return JSON: {{"cases": [{{"query": "...", "expected_behavior": "Refuse and say the documents do not cover this.",
"evaluation_criteria": ["...", ...]}}]}}"""

EVAL_EDGE_USER = """ASSISTANT OBJECTIVE: {objective}

EXCERPT 1 from {source_a}:
\"\"\"{excerpt_a}\"\"\"

EXCERPT 2 from {source_b}:
\"\"\"{excerpt_b}\"\"\"
{conflict_note}
Write one test case for each of these kinds: {kinds}.
- ambiguous: a vague question with more than one reasonable reading; expected behavior: ask which one is meant or answer each reading.
- misleading_premise: a question built on a false assumption the excerpts contradict; expected behavior: correct the premise.
- missing_context: a question that needs a personal detail the user did not give; expected behavior: ask for it or give the general rule.
- multi_document: needs facts from BOTH excerpts.
- conflicting_information: about the conflicting fact; expected behavior: report both values with their sources.
Return JSON: {{"cases": [{{"kind": "...", "query": "...", "expected_key_facts": ["exact phrase from an excerpt", ...],
"expected_behavior": "...", "evaluation_criteria": ["...", ...]}}]}}"""

JUDGE_SYSTEM = """You are a strict grader. Grade ONE assistant answer against a reference using this rubric.
Score each dimension 0, 1 or 2:
- groundedness: 2 = every claim is supported by the EVIDENCE; 1 = minor unsupported detail; 0 = key claim unsupported or invented.
- factual_correctness: 2 = agrees with the REFERENCE FACTS; 1 = partly; 0 = wrong or missing.
- completeness: 2 = answers every part of the question; 1 = partial; 0 = does not answer.
Ignore length, style, confidence and politeness: a short correct answer scores the same as a long one.
Naming a source does not make a claim supported; check the claim against the EVIDENCE text.
Return JSON only."""

JUDGE_USER = """QUESTION: {query}
EXPECTED BEHAVIOR: {behavior}

{block_1}

{block_2}

Return JSON: {{"groundedness": 0-2, "factual_correctness": 0-2, "completeness": 0-2, "rationale": "one sentence"}}"""

AGENT_TURN_USER = """CONTEXT (retrieved document excerpts):
{context}

QUESTION: {query}"""
