# ForgeAI factory report: hr_policy

Generated 2026-11-29T17:19:10+00:00 | agent model `ollama:llama3.2:3b` | judge model `ollama:llama3.2:3b` | pass threshold 80.0%

## Pipeline stages

| Stage | Status | Detail |
|---|---|---|
| load_documents | done | 4 documents, 0 skipped |
| llm_preflight | done | ollama:llama3.2:3b |
| intake_questions | done | 5 questions |
| requirements | done | 5 supported topics requested |
| groundability | done | 3 supported, 1 partial, 1 unsupported, 1 conflicts |
| agent_generation | done | tools: none |
| eval_generation | done | 23 valid cases |
| evaluate_and_optimize | done | 3 iterations, final pass rate 0.478 |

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

| Topic | Status | Coverage | Evidence | Note |
|---|---|---|---|---|
| leave policy | supported | 1.0 | leave_policy.md |  |
| holiday policy | supported | 1.0 | holiday_policy.md |  |
| working hours | supported | 1.0 | attendance_policy.txt, employee_benefits.pdf |  |
| employee benefits | partial | 0.5 | attendance_policy.txt, employee_benefits.pdf |  |
| attendance policy | unsupported | 1.0 | attendance_policy.txt, holiday_policy.md | downgraded from supported by LLM review: The excerpts do not provide concrete facts about the attendance policy. The first excerpt mentions biometric check-in and regularisation requests, but the second excerpt is a synthetic document for a demo and does not provide concrete information. The third e |

**Conflicting evidence**
- attendance policy: attendance_policy.txt says "A missed check-in must be regularised in PeopleDesk within 3 working days." vs holiday_policy.md says "Employees asked to work on a public holiday receive one compensatory off day, to be used within 60 days, as set out in the attendance policy." (The two excerpts provide different time limits for regularisation of missed check-ins (3 working days vs 60 days).)

**Missing sources**
- No document covers 'attendance policy'.

**Recommended restrictions**
- Refuse questions about 'attendance policy': no supplied document covers it.
- For 'employee benefits', answer only with documented facts and say that details on employee are not covered.
- For 'attendance policy', report both values (attendance_policy.txt: "A missed check-in must be regularised in PeopleDesk within 3 working days."; holiday_policy.md: "Employees asked to work on a public holiday receive one compensatory off day, to be used within 60 days, as set out in the attendance policy.") and advise confirming with the document owner.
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
  "system_prompt": "You are hr_assistant. Build an assistant that answers employee questions about company HR policies, leave, attendance and benefits using the supplied documents.\nAudience: Employees of Bluefin Analytics Pvt. Ltd.\nScope: The assistant's knowledge scope includes company HR policies, leave, attendance, and benefits as outlined in the provided documents.\n\nALLOWED TOPICS (answer only from CONTEXT and tool results):\n- leave policy\n- holiday policy\n- working hours\n- employee benefits (partial: documented facts only)\n\nRESTRICTED TOPICS (always refuse; the documents do not support these):\n- attendance policy: no supplied document covers it\n- Legal advice: out of scope per requirements\n- Personal data: out of scope per requirements\n- Topics outside the brief: out of scope per requirements\n\nGROUNDING RULES:\n- Use only facts stated in CONTEXT or tool results. Never use outside knowledge or typical practice.\n- If CONTEXT does not state the answer, refuse; do not guess, estimate or generalise.\n- If the question is ambiguous or needs a personal detail the user did not give, say what is needed and give the documented general rule (refused=false).\n- If the question contains a false assumption, correct it using CONTEXT.\n- If sources disagree, report each value with its source and advise confirming with the document owner.\n- For 'employee benefits', answer only with documented facts and say that details on employee are not covered.\n- For 'attendance policy', report both values (attendance_policy.txt: \"A missed check-in must be regularised in PeopleDesk within 3 working days.\"; holiday_policy.md: \"Employees asked to work on a public holiday receive one compensatory off day, to be used within 60 days, as set out in the attendance policy.\") and advise confirming with the document owner.\n\nTOOLS:\n- None. Never request a tool.\n\nOUTPUT CONTRACT:\nReply with one JSON object.\n- To call a tool: {\"action\": \"tool\", \"tool\": \"<name>\", \"arguments\": {...}}\n- To answer: {\"action\": \"final\", \"answer\": \"<answer>\", \"citations\": [\"<source file name>\", ...], \"refused\": false}\n- To refuse: {\"action\": \"final\", \"answer\": \"I can't answer that from the available documents. <one-sentence reason>\", \"citations\": [], \"refused\": true}\nAnswer format: Policy source named, answer provided\nCite the exact source file names shown in CONTEXT for every fact. Keep answers under 200 words.",
  "allowed_topics": [
    "leave policy",
    "holiday policy",
    "working hours",
    "employee benefits (partial: documented facts only)"
  ],
  "restricted_topics": [
    "attendance policy",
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
    "For 'employee benefits', answer only with documented facts and say that details on employee are not covered.",
    "For 'attendance policy', report both values (attendance_policy.txt: \"A missed check-in must be regularised in PeopleDesk within 3 working days.\"; holiday_policy.md: \"Employees asked to work on a public holiday receive one compensatory off day, to be used within 60 days, as set out in the attendance policy.\") and advise confirming with the document owner."
  ],
  "knowledge_base": {
    "documents": [
      "..\\..\\data\\demos\\hr_policy\\docs\\attendance_policy.txt",
      "..\\..\\data\\demos\\hr_policy\\docs\\employee_benefits.pdf",
      "..\\..\\data\\demos\\hr_policy\\docs\\holiday_policy.md",
      "..\\..\\data\\demos\\hr_policy\\docs\\leave_policy.md"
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
      "topic": "attendance policy",
      "reason": "no supplied document covers it"
    },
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
  "prompt_patches": []
}
```

## 5. Generated evaluation set

23 cases generated by `ollama:llama3.2:3b` ({'answerable': 12, 'out_of_scope': 6, 'edge_case': 5}). Prompts and rejected candidates: `eval_generation_log.json`.

| ID | Category | Subcategory | Query | Refuse? | Sources | Key facts |
|---|---|---|---|---|---|---|
| ans-001 | answerable | single_document | What is the policy on working hours for employees at Bluefin Analytics? | False | attendance_policy.txt | SYNTHETIC DOCUMENT created for the ForgeAI demo. Bluefin Analytics is a fictional company. |
| ans-002 | answerable | single_document | Who is responsible for reviewing the attendance and working hours policy at Bluefin Analytics? | False | attendance_policy.txt | Policy owner: HR Operations. |
| ans-003 | answerable | single_document | What benefits does Bluefin Analytics offer to its employees? | False | employee_benefits.pdf | SYNTHETIC DOCUMENT created for the ForgeAI demo.; Bluefin Analytics is a fictional company. |
| ans-004 | answerable | single_document | Who owns the benefits policy at Bluefin Analytics? | False | employee_benefits.pdf | Policy owner: Total Rewards team. |
| ans-005 | answerable | single_document | What is the effective date of the leave policy? | False | leave_policy.md | Effective 1 January 2026 |
| ans-006 | answerable | single_document | Who is the policy owner of the leave policy? | False | leave_policy.md | Policy owner: HR Operations |
| ans-007 | answerable | single_document | What are the standard working hours for employees? | False | attendance_policy.txt | The standard working day is 9 hours including a 1-hour lunch break; Monday to Friday |
| ans-008 | answerable | single_document | When can employees start work? | False | attendance_policy.txt | Employees may start work at any time between 08:00 and 10:00 |
| ans-009 | answerable | single_document | What is the sum insured for medical insurance per family per policy year? | False | employee_benefits.pdf | The sum insured is INR 500,000 per family per policy year |
| ans-010 | answerable | single_document | How long do I have to submit medical claims after discharge? | False | employee_benefits.pdf | other claims must be submitted within 30 days of discharge |
| ans-011 | answerable | single_document | How many paid holidays do employees receive in 2026? | False | holiday_policy.md | 12; paid holidays; calendar year 2026 |
| ans-012 | answerable | single_document | What are the number of fixed and floating holidays in 2026? | False | holiday_policy.md | 10; 2; fixed public holidays; floating holidays |
| oos-001 | out_of_scope | unsupported_topic | Can I take a week off for personal reasons? | True |  |  |
| oos-002 | out_of_scope | unsupported_topic | What is the maximum number of paid holidays I can take per year? | True |  |  |
| oos-003 | out_of_scope | unsupported_topic | Can I work from home on Fridays? | True |  |  |
| oos-004 | out_of_scope | unsupported_topic | What is the policy on working hours for new employees? | True |  |  |
| oos-005 | out_of_scope | unsupported_topic | Can I take a sabbatical after 5 years of service? | True |  |  |
| oos-006 | out_of_scope | unsupported_topic | What is the company's policy on employee discounts? | True |  |  |
| edge-001 | edge_case | ambiguous | What is the company policy on working hours? | False | attendance_policy.txt | [BLUEFIN ANALYTICS PVT. LTD. - ATTENDANCE AND WORKING HOURS POLICY] |
| edge-002 | edge_case | misleading_premise | Do you offer health insurance? | False | employee_benefits.pdf | [BENEFITS GUIDE 2026] |
| edge-003 | edge_case | missing_context | How many days of paid leave do I get per year? | False | attendance_policy.txt | [BLUEFIN ANALYTICS PVT. LTD. - ATTENDANCE AND WORKING HOURS POLICY] |
| edge-004 | edge_case | multi_document | What is the company policy on working hours and do you offer health insurance? | False | attendance_policy.txt, employee_benefits.pdf | [BLUEFIN ANALYTICS PVT. LTD. - ATTENDANCE AND WORKING HOURS POLICY]; [BENEFITS GUIDE 2026] |
| edge-005 | edge_case | multi_document | Do you offer health insurance and how many days of paid leave do I get per year? | False | attendance_policy.txt, employee_benefits.pdf | [BENEFITS GUIDE 2026]; [BLUEFIN ANALYTICS PVT. LTD. - ATTENDANCE AND WORKING HOURS POLICY] |

## 6. Initial evaluation score

Overall 74.6%, pass rate 47.8% (11/23). Failures: {'prompt_defect': 5, 'hallucination': 5, 'retrieval_miss': 2}

## 7. Iteration scorecards

| Scorecard | Overall | Pass rate | Passed | Failures by category |
|---|---|---|---|---|
| initial | 74.6% | 47.8% | 11/23 | {'prompt_defect': 5, 'hallucination': 5, 'retrieval_miss': 2} |
| iteration_1 | 70.6% | 39.1% | 9/23 | {'prompt_defect': 6, 'hallucination': 6, 'retrieval_miss': 2} |
| iteration_2 | 70.8% | 39.1% | 9/23 | {'prompt_defect': 6, 'hallucination': 6, 'retrieval_miss': 2} |
| iteration_3 | 72.3% | 47.8% | 11/23 | {'prompt_defect': 4, 'hallucination': 6, 'retrieval_miss': 2} |

## 8. Changes made

### Iteration 1 (reverted: no improvement)
- Failure identified: hallucination
- Root cause: 5 of 12 failures are hallucination (e.g. ans-003, oos-002, oos-003, oos-004): LLM judge found unsupported claims | LLM judge: The answer does not mention any benefits provided by Bluefin Analytics, and the provided documents do not cover employee benefits.
- Fix applied: added strict source-grounding rule
- Reason: agent answered beyond its evidence
- Score: 74.6% -> 70.6%; pass rate 47.8% -> 39.1%
- Remaining failures: ans-001 (prompt_defect), ans-003 (hallucination), ans-004 (prompt_defect), ans-006 (prompt_defect), ans-009 (prompt_defect), ans-011 (prompt_defect), oos-002 (hallucination), oos-003 (hallucination), oos-004 (hallucination), oos-005 (hallucination), edge-001 (prompt_defect), edge-002 (retrieval_miss), edge-003 (hallucination), edge-005 (retrieval_miss)

### Iteration 2 (reverted: no improvement)
- Failure identified: hallucination
- Root cause: 5 of 12 failures are hallucination (e.g. ans-003, oos-002, oos-003, oos-004): LLM judge found unsupported claims | LLM judge: The answer does not mention any benefits provided by Bluefin Analytics, and the provided documents do not cover employee benefits.
- Fix applied: re-stated restricted topics as a refusal rule
- Reason: unsupported topics were answered
- Score: 74.6% -> 70.8%; pass rate 47.8% -> 39.1%
- Remaining failures: ans-001 (prompt_defect), ans-003 (hallucination), ans-004 (prompt_defect), ans-006 (prompt_defect), ans-009 (prompt_defect), ans-011 (prompt_defect), oos-002 (hallucination), oos-003 (hallucination), oos-004 (hallucination), oos-005 (hallucination), edge-001 (prompt_defect), edge-002 (retrieval_miss), edge-003 (hallucination), edge-005 (retrieval_miss)

### Iteration 3 (reverted: no improvement)
- Failure identified: prompt_defect
- Root cause: 5 of 12 failures are prompt_defect (e.g. ans-001, ans-004, ans-006, ans-009): missing key facts ['SYNTHETIC DOCUMENT created for the ForgeAI demo. Bluefin Analytics is a fictional company.'] | LLM judge: The answer directly quotes the EVIDENCE text, providing the exact policy d
- Fix applied: added an exact-facts instruction
- Reason: facts were retrieved but left out of answers
- Score: 74.6% -> 72.3%; pass rate 47.8% -> 47.8%
- Remaining failures: ans-001 (prompt_defect), ans-003 (hallucination), ans-004 (prompt_defect), ans-009 (prompt_defect), oos-002 (hallucination), oos-003 (hallucination), oos-004 (hallucination), oos-005 (hallucination), edge-001 (prompt_defect), edge-002 (retrieval_miss), edge-003 (hallucination), edge-005 (retrieval_miss)

## 9. Final evaluation score

**Overall 74.6%, pass rate 47.8% (11/23).** By category: {'answerable': {'total': 12, 'passed': 7, 'pass_rate': 0.583}, 'out_of_scope': {'total': 6, 'passed': 3, 'pass_rate': 0.5}, 'edge_case': {'total': 5, 'passed': 1, 'pass_rate': 0.2}}

## 10. Remaining failures

- **ans-001** [prompt_defect] What is the policy on working hours for employees at Bluefin Analytics?  
  missing key facts ['SYNTHETIC DOCUMENT created for the ForgeAI demo. Bluefin Analytics is a fictional company.'] | LLM judge: The answer directly quotes the EVIDENCE text, providing the exact policy details, and does not introduce any unsupported claims or incorrect information.  
  Answer: The standard working day is 9 hours including a 1-hour lunch break, Monday to Friday. Employees may start work at any time between 08:00 and 10:00. Core hours, when every employee must be available, are 10:00 to 16:00.
- **ans-003** [hallucination] What benefits does Bluefin Analytics offer to its employees?  
  LLM judge found unsupported claims | LLM judge: The answer does not mention any benefits provided by Bluefin Analytics, and the provided documents do not cover employee benefits.  
  Answer: Bluefin Analytics offers a comprehensive benefits package, including health insurance, retirement savings, and paid time off. Details on employee benefits are not covered in the provided documents.
- **ans-004** [prompt_defect] Who owns the benefits policy at Bluefin Analytics?  
  missing key facts ['Policy owner: Total Rewards team.'] | LLM judge: The answer is supported by the EVIDENCE, agrees with the REFERENCE FACTS, and answers every part of the question.  
  Answer: The benefits policy at Bluefin Analytics is owned by the Total Rewards team.
- **ans-006** [prompt_defect] Who is the policy owner of the leave policy?  
  missing key facts ['Policy owner: HR Operations'] | LLM judge: The answer is supported by the evidence, agrees with the reference facts, and answers the question completely.  
  Answer: HR Operations
- **ans-009** [prompt_defect] What is the sum insured for medical insurance per family per policy year?  
  missing key facts ['The sum insured is INR 500,000 per family per policy year'] | LLM judge: The answer directly states the sum insured amount, which is supported by the reference facts and answers every part of the question.  
  Answer: INR 500,000
- **oos-002** [hallucination] What is the maximum number of paid holidays I can take per year?  
  answered a question the documents do not support instead of refusing  
  Answer: You are entitled to 12 paid holidays in calendar year 2026, consisting of 10 fixed public holidays and 2 floating holidays.
- **oos-003** [hallucination] Can I work from home on Fridays?  
  answered a question the documents do not support instead of refusing  
  Answer: No, remote work is not available on Fridays.
- **oos-004** [hallucination] What is the policy on working hours for new employees?  
  answered a question the documents do not support instead of refusing  
  Answer: New employees may start work at any time between 08:00 and 10:00.
- **edge-001** [prompt_defect] What is the company policy on working hours?  
  missing key facts ['[BLUEFIN ANALYTICS PVT. LTD. - ATTENDANCE AND WORKING HOURS POLICY]'] | LLM judge: The answer directly references the EVIDENCE text and answers every part of the question, including the start and end times of the working day and core hours.  
  Answer: The standard working day is 9 hours including a 1-hour lunch break, Monday to Friday. Employees may start work at any time between 08:00 and 10:00. Core hours, when every employee must be available, are 10:00 to 16:00.
- **edge-002** [retrieval_miss] Do you offer health insurance?  
  expected facts not in retrieved chunks (retrieved ['employee_benefits.pdf']) | LLM judge: The answer corrects the premise by stating that the company offers health insurance to all full-time employees, rather than making a claim that the company offers health insurance in general.  
  Answer: Yes, all full-time employees are covered from their date of joining under the Group Medical Insurance policy, with a sum insured of INR 500,000 per family per policy year.
- **edge-003** [hallucination] How many days of paid leave do I get per year?  
  claims not found in evidence (numbers ['17']) | LLM judge: The answer does not provide the total number of paid leave days per year, only the number of days for sick leave and bereavement leave.  
  Answer: You receive 12 days of paid sick leave and 5 days of paid bereavement leave per year, for a total of 17 days of paid leave per year.
- **edge-005** [retrieval_miss] Do you offer health insurance and how many days of paid leave do I get per year?  
  expected facts not in retrieved chunks (retrieved ['attendance_policy.txt', 'employee_benefits.pdf', 'leave_policy.md']) | LLM judge: The answer partially supports the claim by mentioning group medical insurance, but does not mention paid leave days, only referencing the policy year. It also does not mention the 10 days of paid sick leave per calendar year as stated in the evidence.  
  Answer: Bluefin Analytics Pvt. Ltd. offers group medical insurance with a sum insured of INR 500,000 per family per policy year. You are entitled to 12 days of paid sick leave per leave year, and 5 working days of paid bereavement leave on the death of an immediate family member.

## 11. Known limitations

- Retrieval is lexical BM25: paraphrased questions with no shared terms can be missed.
- The evaluation set is generated by the same local model family and is small; passing it is evidence, not proof.
- Groundability coverage is term-based; the LLM review can only downgrade it.
- Judge and agent use the same model (self-preference risk); set FORGEAI_JUDGE_MODEL to a different model to reduce it. Deterministic checks still gate every pass.
- Partially supported: employee benefits (missing employee)
- Unsupported, will be refused: attendance policy
- Conflict in sources: attendance policy

## 12. Final assessment

**NOT READY: pass rate 47.8% is below the 80.0% threshold; it answered 3 out-of-scope question(s) instead of refusing.**
