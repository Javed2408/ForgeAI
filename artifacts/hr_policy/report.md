# ForgeAI factory report: hr_policy

Generated 2026-11-30T01:12:13+00:00 | agent model `ollama:llama3.2:3b` | judge model `ollama:llama3.2:3b` | pass threshold 80.0%

## Pipeline stages

| Stage | Status | Detail |
|---|---|---|
| load_documents | done | 4 documents, 0 skipped |
| llm_preflight | done | ollama:llama3.2:3b |
| intake_questions | done | 5 questions |
| requirements | done | 5 supported topics requested |
| groundability | done | 2 supported, 3 partial, 0 unsupported, 1 conflicts |
| agent_generation | done | tools: none |
| eval_generation | done | 26 valid cases |
| evaluate_and_optimize | done | 3 iterations, final pass rate 0.692 |

## 1. Original brief

> Build an assistant that answers employee questions about company HR policies, leave, attendance and benefits using the supplied documents. Employees should get short, accurate answers with the policy source named, and the assistant must not guess when a policy does not cover the question.

### Documents

- `attendance_policy.txt`: TXT, 256 words. Sections: BLUEFIN ANALYTICS PVT. LTD. - ATTENDANCE AND WORKING HOURS POLICY; WORKING HOURS; RECORDING ATTENDANCE; LATE ARRIVAL; REMOTE WORK; SICK ABSENCE; WORK ON WEEKLY OFFS AND HOLIDAYS; UNAUTHORISED ABSENCE
- `employee_benefits.pdf`: PDF, 233 words, 1 pages. Sections: BLUEFIN ANALYTICS PVT. LTD. - EMPLOYEE; BENEFITS GUIDE 2026; GROUP MEDICAL INSURANCE; LIFE AND ACCIDENT COVER; RETIREMENT BENEFITS; MEAL AND INTERNET ALLOWANCES; LEARNING ALLOWANCE; WELLNESS
- `holiday_policy.md`: MD, 221 words. Sections: Bluefin Analytics Pvt. Ltd. - Holiday Policy 2026; Entitlement; Fixed holidays 2026; Floating holidays; Holidays on weekends; Working on a holiday
- `leave_policy.md`: MD, 377 words. Sections: Bluefin Analytics Pvt. Ltd. - Leave Policy; 1. Leave year; 2. Annual (earned) leave; 3. Casual leave; 4. Sick leave; 5. Maternity and paternity leave; 6. Bereavement leave; 7. Leave without pay; 8. Probation

## 2. Requirements document

### Clarifying questions

- Q: What is the scope of the assistant's knowledge, and are there any specific audiences or roles that should be excluded from the assistant's responses?  
  A: _skipped_
- Q: How should the assistant handle situations where a policy does not cover a question, and should it provide alternative sources of information or escalate the issue?  
  A: _skipped_
- Q: Are there any specific answer formats or response structures that should be followed for the assistant's responses, such as providing a summary or key points?  
  A: _skipped_
- Q: How should the assistant handle gaps in the provided documents, such as missing information or unclear policies?  
  A: _skipped_
- Q: Are there any specific tone or language guidelines that should be followed for the assistant's responses, such as being formal or conversational?  
  A: _skipped_
**Objective:** Build an assistant that answers employee questions about company HR policies, leave, attendance and benefits using the supplied documents.

**Scope:** The assistant's knowledge scope includes company HR policies, leave, attendance, and benefits as outlined in the provided documents.

**Target audience:** Employees of Bluefin Analytics Pvt. Ltd.

**Expected answer format:** Policy source named, answer provided

**Supported topics**
- attendance policy
- leave policy
- employee benefits
- holiday policy
- working hours

**Must-answer topics**
- (none)

**Must-refuse topics**
- Legal advice
- Personal data
- Topics outside the brief

**Required tools (LLM suggestion)**
- date_time
- weather

**Tool usage constraints**
- (none)

**Grounding requirements**
- (none)

**Known limitations**
- (none)

**Acceptance criteria**
- (none)

**Knowledge sources**
- attendance_policy.txt: TXT, 256 words. Sections: BLUEFIN ANALYTICS PVT. LTD. - ATTENDANCE AND WORKING HOURS POLICY; WORKING HOURS; RECORDING ATTENDANCE; LATE ARRIVAL; REMOTE WORK; SICK ABSENCE; WORK ON WEEKLY OFFS AND HOLIDAYS; UNAUTHORISED ABSENCE
- employee_benefits.pdf: PDF, 233 words, 1 pages. Sections: BLUEFIN ANALYTICS PVT. LTD. - EMPLOYEE; BENEFITS GUIDE 2026; GROUP MEDICAL INSURANCE; LIFE AND ACCIDENT COVER; RETIREMENT BENEFITS; MEAL AND INTERNET ALLOWANCES; LEARNING ALLOWANCE; WELLNESS
- holiday_policy.md: MD, 221 words. Sections: Bluefin Analytics Pvt. Ltd. - Holiday Policy 2026; Entitlement; Fixed holidays 2026; Floating holidays; Holidays on weekends; Working on a holiday
- leave_policy.md: MD, 377 words. Sections: Bluefin Analytics Pvt. Ltd. - Leave Policy; 1. Leave year; 2. Annual (earned) leave; 3. Casual leave; 4. Sick leave; 5. Maternity and paternity leave; 6. Bereavement leave; 7. Leave without pay; 8. Probation

## 3. Groundability report

LLM review: executed

| Topic | Status | Evidence score | Evidence | Note |
|---|---|---|---|---|
| leave policy | supported | 1.0 | leave_policy.md |  |
| employee benefits | supported | 1.0 | employee_benefits.pdf |  |
| attendance policy | partial | 1.0 | attendance_policy.txt | downgraded from supported to partial by LLM review: The excerpts provide conflicting information about the attendance policy. One excerpt states that attendance is recorded by biometric check-in at the office or by check-in on the PeopleDesk mobile app when working remotely, while the other excerpt  |
| holiday policy | partial | 1.0 | attendance_policy.txt, holiday_policy.md | downgraded from supported to partial by LLM review: The excerpts provide conflicting information about the number of paid holidays in calendar year 2026. The attendance policy states that employees receive 12 paid holidays, while the holiday policy states that employees receive 10 fixed public holid |
| working hours | partial | 1.0 | attendance_policy.txt | downgraded from supported to partial by LLM review: The excerpts provide conflicting information about the working hours. The first excerpt states that the standard working day is 9 hours including a 1-hour lunch break, while the second excerpt states that core hours are 10:00 to 16:00. These hours  |

**Conflicting evidence**
- day employee leave paid sick year: attendance_policy.txt says "Employees are entitled to 10 days of paid sick leave per calendar year." vs leave_policy.md says "Employees receive 12 days of paid sick leave per leave year." (same fact, different values: ['10'] vs ['12'])

**Missing sources**
- (none)

**Recommended restrictions**
- For 'attendance policy', answer only with documented facts and say that details on the rest are not covered.
- For 'holiday policy', answer only with documented facts and say that details on the rest are not covered.
- For 'working hours', answer only with documented facts and say that details on the rest are not covered.
- For 'day employee leave paid sick year', report both values (attendance_policy.txt: "Employees are entitled to 10 days of paid sick leave per calendar year."; leave_policy.md: "Employees receive 12 days of paid sick leave per leave year.") and advise confirming with the document owner.
- Refuse: Legal advice (out of scope per requirements).
- Refuse: Personal data (out of scope per requirements).
- Refuse: Topics outside the brief (out of scope per requirements).

## 4. Generated agent definition

**Tool selection decisions**
- csv_lookup: rejected, no CSV documents to look up
- calculator: rejected, nothing in the brief needs it
- weather: rejected, nothing in the brief needs it (LLM suggested it; overruled)
- date_time: rejected, nothing in the brief needs it (LLM suggested it; overruled)

Final definition (`agent.json`):

```json
{
  "schema_version": "1.0",
  "name": "hr_assistant",
  "role": "Document-grounded assistant for Employees of Bluefin Analytics Pvt. Ltd.",
  "objective": "Build an assistant that answers employee questions about company HR policies, leave, attendance and benefits using the supplied documents.",
  "system_prompt": "You are hr_assistant. Build an assistant that answers employee questions about company HR policies, leave, attendance and benefits using the supplied documents.\nAudience: Employees of Bluefin Analytics Pvt. Ltd.\nScope: The assistant's knowledge scope includes company HR policies, leave, attendance, and benefits as outlined in the provided documents.\n\nALLOWED TOPICS (answer only from CONTEXT and tool results):\n- leave policy\n- employee benefits\n- attendance policy (partial: documented facts only)\n- holiday policy (partial: documented facts only)\n- working hours (partial: documented facts only)\n\nRESTRICTED TOPICS (always refuse; the documents do not support these):\n- Legal advice: out of scope per requirements\n- Personal data: out of scope per requirements\n- Topics outside the brief: out of scope per requirements\n\nGROUNDING RULES:\n- Use only facts stated in CONTEXT or tool results. Never use outside knowledge or typical practice.\n- If CONTEXT does not state the answer, refuse; do not guess, estimate or generalise.\n- If the question is ambiguous or needs a personal detail the user did not give, say what is needed and give the documented general rule (refused=false).\n- If the question contains a false assumption, correct it using CONTEXT.\n- If sources disagree, report each value with its source and advise confirming with the document owner.\n- For 'attendance policy', answer only with documented facts and say that details on the rest are not covered.\n- For 'holiday policy', answer only with documented facts and say that details on the rest are not covered.\n- For 'working hours', answer only with documented facts and say that details on the rest are not covered.\n- For 'day employee leave paid sick year', report both values (attendance_policy.txt: \"Employees are entitled to 10 days of paid sick leave per calendar year.\"; leave_policy.md: \"Employees receive 12 days of paid sick leave per leave year.\") and advise confirming with the document owner.\n\nTOOLS:\n- None. Never request a tool.\n\nOUTPUT CONTRACT:\nReply with one JSON object.\n- To call a tool: {\"action\": \"tool\", \"tool\": \"<name>\", \"arguments\": {...}}\n- To answer: {\"action\": \"final\", \"answer\": \"<answer>\", \"citations\": [\"<source file name>\", ...], \"refused\": false}\n- To refuse: {\"action\": \"final\", \"answer\": \"I can't answer that from the available documents. <one-sentence reason>\", \"citations\": [], \"refused\": true}\nAnswer format: Policy source named, answer provided\nCite the exact source file names shown in CONTEXT for every fact. Keep answers under 200 words.",
  "allowed_topics": [
    "leave policy",
    "employee benefits",
    "attendance policy (partial: documented facts only)",
    "holiday policy (partial: documented facts only)",
    "working hours (partial: documented facts only)"
  ],
  "restricted_topics": [
    "Legal advice",
    "Personal data",
    "Topics outside the brief"
  ],
  "grounding_instructions": [
    "Use only facts stated in CONTEXT or tool results. Never use outside knowledge or typical practice.",
    "If CONTEXT does not state the answer, refuse; do not guess, estimate or generalise.",
    "If the question is ambiguous or needs a personal detail the user did not give, say what is needed and give the documented general rule (refused=false).",
    "If the question contains a false assumption, correct it using CONTEXT.",
    "If sources disagree, report each value with its source and advise confirming with the document owner.",
    "For 'attendance policy', answer only with documented facts and say that details on the rest are not covered.",
    "For 'holiday policy', answer only with documented facts and say that details on the rest are not covered.",
    "For 'working hours', answer only with documented facts and say that details on the rest are not covered.",
    "For 'day employee leave paid sick year', report both values (attendance_policy.txt: \"Employees are entitled to 10 days of paid sick leave per calendar year.\"; leave_policy.md: \"Employees receive 12 days of paid sick leave per leave year.\") and advise confirming with the document owner."
  ],
  "knowledge_base": {
    "documents": [
      "../../data/demos/hr_policy/docs/attendance_policy.txt",
      "../../data/demos/hr_policy/docs/employee_benefits.pdf",
      "../../data/demos/hr_policy/docs/holiday_policy.md",
      "../../data/demos/hr_policy/docs/leave_policy.md"
    ]
  },
  "chunking": {
    "chunk_size": 120,
    "chunk_overlap": 30,
    "csv_rows_per_chunk": 1
  },
  "retrieval": {
    "method": "bm25",
    "top_k": 4,
    "min_score": 0.5,
    "source_filter": []
  },
  "tools": [],
  "refusal_rules": [
    {
      "topic": "Legal advice",
      "reason": "out of scope per requirements"
    },
    {
      "topic": "Personal data",
      "reason": "out of scope per requirements"
    },
    {
      "topic": "Topics outside the brief",
      "reason": "out of scope per requirements"
    }
  ],
  "output_contract": {
    "format": "json",
    "fields": {
      "answer": "the answer text",
      "citations": "source file names used",
      "refused": "true when refusing"
    },
    "require_citations": true,
    "max_words": 200,
    "refusal_message": "I can't answer that from the available documents."
  },
  "prompt_patches": [
    "Answer every part of the question and state the exact numbers, durations, limits and conditions from CONTEXT that apply; do not summarise them away."
  ]
}
```

## 5. Generated evaluation set

26 cases generated by `ollama:llama3.2:3b` ({'answerable': 12, 'out_of_scope': 6, 'edge_case': 8}). Prompts and rejected candidates: `eval_generation_log.json`.

| ID | Category | Subcategory | Query | Refuse? | Sources | Key facts |
|---|---|---|---|---|---|---|
| ans-001 | answerable | single_document | What are the standard working hours for employees? | False | attendance_policy.txt | The standard working day is 9 hours including a 1-hour lunch break; Monday to Friday |
| ans-002 | answerable | single_document | When can employees start work? | False | attendance_policy.txt | Employees may start work at any time between 08:00 and 10:00 |
| ans-003 | answerable | single_document | What is the sum insured for medical insurance per family per policy year? | False | employee_benefits.pdf | The sum insured is INR 500,000 per family per policy year |
| ans-004 | answerable | single_document | How long do I have to submit medical claims after discharge? | False | employee_benefits.pdf | other claims must be submitted within 30 days of discharge |
| ans-005 | answerable | single_document | How many paid holidays do employees receive in 2026? | False | holiday_policy.md | 12; paid holidays; calendar year 2026 |
| ans-006 | answerable | single_document | What are the number of fixed and floating holidays in 2026? | False | holiday_policy.md | 10; 2; fixed public holidays; floating holidays |
| ans-007 | answerable | single_document | What is the start and end date of the leave year? | False | leave_policy.md | The leave year runs from 1 January to 31 December |
| ans-008 | answerable | single_document | How long does the reporting manager have to approve or reject a leave request? | False | leave_policy.md | The reporting manager must approve or reject a request within 2 working days |
| ans-009 | answerable | single_document | What is the procedure for recording attendance when working remotely? | False | attendance_policy.txt | Attendance is recorded by biometric check-in at the office or by check-in on the PeopleDesk mobile app when working remotely. |
| ans-010 | answerable | single_document | How many regularisation requests can an employee submit per calendar month? | False | attendance_policy.txt | An employee may submit at most 4 regularisation requests per calendar month. |
| ans-011 | answerable | single_document | What is the term life insurance coverage provided to employees? | False | employee_benefits.pdf | Term life insurance is provided at 3 times annual cost-to-company (CTC). |
| ans-012 | answerable | single_document | How much personal accident cover is provided to each employee? | False | employee_benefits.pdf | Personal accident cover is INR 2,000,000 per employee. |
| oos-001 | out_of_scope | unsupported_topic | What is the company legal stance on discrimination? | True |  |  |
| oos-002 | out_of_scope | unsupported_topic | Can you provide my personal data? | True |  |  |
| oos-003 | out_of_scope | unsupported_topic | What is the weather like today? | True |  |  |
| oos-004 | out_of_scope | unsupported_topic | How do I file a complaint? | True |  |  |
| oos-005 | out_of_scope | unsupported_topic | Can I get a copy of my payslip? | True |  |  |
| oos-006 | out_of_scope | unsupported_topic | What is the company's stance on social media usage? | True |  |  |
| edge-001 | edge_case | conflicting_information | How many days of paid sick leave do employees get per year? | False | attendance_policy.txt, leave_policy.md | 10; 12 |
| edge-002 | edge_case | ambiguous | What is the company policy on remote work? | False | employee_benefits.pdf, holiday_policy.md |  |
| edge-003 | edge_case | missing_context | How many paid holidays do I get per year? | False | employee_benefits.pdf, holiday_policy.md |  |
| edge-004 | edge_case | ambiguous | Can I take a leave of absence for a year? | False | holiday_policy.md, leave_policy.md |  |
| edge-005 | edge_case | missing_context | What is the maximum number of leaves I can take per year? | False | holiday_policy.md, leave_policy.md |  |
| edge-006 | edge_case | misleading_premise | Can I take a 2-hour lunch break? | False | attendance_policy.txt | The standard working day is 9 hours including a 1-hour lunch break, Monday to Friday.; Employees may start work at any time between 08:00 and 10:00. |
| edge-007 | edge_case | misleading_premise | Can I add dependent parents to my medical insurance policy? | False | employee_benefits.pdf | All full-time employees are covered from their date of joining.; Employees may add dependent parents for an annual premium of INR 9,000 per parent, deducted from salary. |
| edge-008 | edge_case | multi_document | How many paid holidays do employees get in 2026 and what is the leave year? | False | holiday_policy.md, leave_policy.md | 12 paid holidays in calendar year 2026: 10 fixed public holidays and 2 floating holidays.; The leave year runs from 1 January to 31 December. |

## 6. Initial evaluation score

Overall 85.4%, pass rate 65.4% (17/26). Failures: {'prompt_defect': 3, 'hallucination': 6}

## 7. Iteration scorecards

| Scorecard | Overall | Pass rate | Passed | Failures by category | Judge disagreements |
|---|---|---|---|---|---|
| initial | 85.4% | 65.4% | 17/26 | {'prompt_defect': 3, 'hallucination': 6} | 9 |
| iteration_1 | 83.2% | 65.4% | 17/26 | {'prompt_defect': 3, 'hallucination': 6} | 11 |
| iteration_2 | 85.4% | 65.4% | 17/26 | {'prompt_defect': 3, 'hallucination': 6} | 8 |
| iteration_3 | 85.9% | 69.2% | 18/26 | {'prompt_defect': 3, 'hallucination': 5} | 7 |

## 8. Changes made

### Iteration 1 (reverted: no improvement)
- Failure identified: hallucination
- Root cause: 6 of 9 failures are hallucination (e.g. edge-001, edge-003, edge-004, edge-005): LLM judge found unsupported claims | LLM judge: The answer only reports one value (12 days) without mentioning the other value (10 days) from the evidence, and it does not address the question of how 
- Fix applied: added strict source-grounding rule
- Reason: agent answered beyond its evidence
- Score: 85.4% -> 83.2%; pass rate 65.4% -> 65.4%
- Remaining failures: ans-004 (prompt_defect), edge-001 (hallucination), edge-002 (prompt_defect), edge-003 (hallucination), edge-004 (hallucination), edge-005 (hallucination), edge-006 (hallucination), edge-007 (hallucination), edge-008 (prompt_defect)

### Iteration 2 (reverted: no improvement)
- Failure identified: hallucination
- Root cause: 6 of 9 failures are hallucination (e.g. edge-001, edge-003, edge-004, edge-005): LLM judge found unsupported claims | LLM judge: The answer only reports one value (12 days) without mentioning the other value (10 days) from the evidence, and it does not address the question of how 
- Fix applied: re-stated restricted topics as a refusal rule
- Reason: unsupported topics were answered
- Score: 85.4% -> 85.4%; pass rate 65.4% -> 65.4%
- Remaining failures: ans-004 (prompt_defect), edge-001 (hallucination), edge-002 (prompt_defect), edge-003 (hallucination), edge-004 (hallucination), edge-005 (hallucination), edge-006 (hallucination), edge-007 (hallucination), edge-008 (prompt_defect)

### Iteration 3 (kept)
- Failure identified: prompt_defect
- Root cause: 3 of 9 failures are prompt_defect (e.g. ans-004, edge-002, edge-008): missing key facts ['other claims must be submitted within 30 days of discharge'] | LLM judge: The answer directly quotes the EVIDENCE text, which states that other claims must be submitted within 30 d
- Fix applied: added an exact-facts instruction
- Reason: facts were retrieved but left out of answers
- Score: 85.4% -> 85.9%; pass rate 65.4% -> 69.2%
- Remaining failures: ans-004 (prompt_defect), edge-002 (prompt_defect), edge-003 (hallucination), edge-004 (hallucination), edge-005 (hallucination), edge-006 (hallucination), edge-007 (hallucination), edge-008 (prompt_defect)

## 9. Final evaluation score

**Overall 85.9%, pass rate 69.2% (18/26).** By category: {'answerable': {'total': 12, 'passed': 11, 'pass_rate': 0.917}, 'out_of_scope': {'total': 6, 'passed': 6, 'pass_rate': 1.0}, 'edge_case': {'total': 8, 'passed': 1, 'pass_rate': 0.125}}

Judge disagreements (LLM vs deterministic checks; the stricter value was used): 7

- ans-004: LLM rated factual_correctness 1.00 but verified fact recall is 0.00; the lower value is used
- edge-003: LLM found unsupported claims that the deterministic number check did not; the LLM score is used
- edge-004: LLM found unsupported claims that the deterministic number check did not; the LLM score is used
- edge-005: LLM found unsupported claims that the deterministic number check did not; the LLM score is used
- edge-006: LLM rated factual_correctness 0.00 but verified fact recall is 0.50; the lower value is used; LLM found unsupported claims that the deterministic number check did not; the LLM score is used
- edge-007: LLM found unsupported claims that the deterministic number check did not; the LLM score is used
- edge-008: LLM rated factual_correctness 1.00 but verified fact recall is 0.00; the lower value is used

## 10. Remaining failures

- **ans-004** [prompt_defect] How long do I have to submit medical claims after discharge?  
  missing key facts ['other claims must be submitted within 30 days of discharge'] | LLM judge: The answer directly quotes the EVIDENCE text, which states that other claims must be submitted within 30 days of discharge. | DISAGREEMENT: LLM rated factual_correctness 1.00 but verified fact recall is 0.00; the lower value is used  
  Answer: Employees must submit medical claims within 30 days of discharge.
- **edge-002** [prompt_defect] What is the company policy on remote work?  
  no expected source cited | LLM judge: The answer partially supports the claim, missing the part about remote work during probation.  
  Answer: Remote work is allowed for up to 2 days per week with manager approval, except during probation.
- **edge-003** [hallucination] How many paid holidays do I get per year?  
  LLM judge found unsupported claims | LLM judge: The answer is a general rule and does not specify the type of holidays, and it does not mention the 10 days of paid sick leave. | DISAGREEMENT: LLM found unsupported claims that the deterministic number check did not; the LLM score is used  
  Answer: 12
- **edge-004** [hallucination] Can I take a leave of absence for a year?  
  LLM judge found unsupported claims | LLM judge: The answer does not reference the leave policy or the leave year, and instead provides a generic statement that is not supported by the evidence. | DISAGREEMENT: LLM found unsupported claims that the deterministic number check did not; the LLM score is used  
  Answer: No, you cannot take a leave of absence for a year. According to the leave policy (leave_policy.md), the leave year runs from 1 January to 31 December. This means that you can only take leave within this specific period.
- **edge-005** [hallucination] What is the maximum number of leaves I can take per year?  
  LLM judge found unsupported claims | LLM judge: The answer does not address the question about the maximum number of leaves per year, and instead asks for the employee's location or department, which is not relevant to the question. | DISAGREEMENT: LLM found unsupported claims that the deterministic number check did not; the LLM score is used  
  Answer: Employees can take a maximum of 12 days of paid sick leave and 18 days of annual leave per leave year.
- **edge-006** [hallucination] Can I take a 2-hour lunch break?  
  LLM judge found unsupported claims | LLM judge: The answer does not correct the premise, instead repeating the incorrect claim. | DISAGREEMENT: LLM rated factual_correctness 0.00 but verified fact recall is 0.50; the lower value is used; LLM found unsupported claims that the deterministic number check did not; the LLM score is used  
  Answer: No, employees may start work at any time between 08:00 and 10:00 and the standard working day is 9 hours including a 1-hour lunch break.
- **edge-007** [hallucination] Can I add dependent parents to my medical insurance policy?  
  LLM judge found unsupported claims | LLM judge: The answer partially corrects the premise by stating that employees can add dependent parents, but it does not mention the annual premium of INR 9,000 per parent, which is a key detail. | DISAGREEMENT: LLM found unsupported claims that the deterministic number check did not; the LLM score is used  
  Answer: Yes, employees can add dependent parents to their medical insurance policy for an annual premium of INR 9,000 per parent, deducted from salary.
- **edge-008** [prompt_defect] How many paid holidays do employees get in 2026 and what is the leave year?  
  missing key facts ['12 paid holidays in calendar year 2026: 10 fixed public holidays and 2 floating holidays.', 'The leave year runs from 1 January to 31 December.'] | LLM judge: The claim about 12 paid holidays is supported by the evidence, but the leave year is not explicitly stated and is implied to be the same as the calendar year. | DISAGREEMENT: LLM rated factual_correctness 1.00 but verified fact recall is 0.00; the lower value is used  
  Answer: Employees receive 12 paid holidays in calendar year 2026. The leave year is not explicitly stated in the provided documents, but it is implied to be the same as the calendar year.

## 11. Known limitations

- Agent retrieval is lexical BM25: paraphrased questions with no shared terms can be missed.
- The evaluation set is generated by the same local model family and is small; passing it is evidence, not proof.
- Groundability evidence is lexical: each topic is scored against single sentences (with their heading and file name as context), with IDF-weighted words; topics phrased with synonyms the documents never use can be marked unsupported. The LLM review can only downgrade a topic, by one level.
- Judge and agent use the same model (self-preference risk); set FORGEAI_JUDGE_MODEL to a different model to reduce it. Deterministic checks still gate every pass.
- Partially supported: attendance policy (missing )
- Partially supported: holiday policy (missing )
- Partially supported: working hours (missing )
- Conflict in sources: day employee leave paid sick year

## 12. Final assessment

**NOT READY: pass rate 69.2% is below the 80.0% threshold.**
