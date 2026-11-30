# ForgeAI factory report: procurement

Generated 2026-11-29T23:33:43+00:00 | agent model `ollama:llama3.2:3b` | judge model `ollama:llama3.2:3b` | pass threshold 80.0%

## Pipeline stages

| Stage | Status | Detail |
|---|---|---|
| load_documents | done | 4 documents, 0 skipped |
| llm_preflight | done | ollama:llama3.2:3b |
| intake_questions | done | 5 questions |
| requirements | done | 10 supported topics requested |
| groundability | done | 3 supported, 6 partial, 1 unsupported, 0 conflicts |
| agent_generation | done | tools: ['csv_lookup', 'calculator', 'date_time'] |
| eval_generation | done | 20 valid cases |
| evaluate_and_optimize | done | 3 iterations, final pass rate 0.45 |

## 1. Original brief

> Build an assistant that helps procurement staff find ship-spares information, supplier details, part specifications and inventory information. It should look up part numbers and stock levels in the catalogue and inventory spreadsheets, calculate order totals and quantities, and estimate delivery dates from supplier lead times, while following the procurement policy.

### Documents

- `inventory_levels.csv`: CSV, 18 rows, columns: part_number, vessel, storage_location, on_hand, minimum_stock, reorder_quantity, last_counted
- `parts_catalogue.csv`: CSV, 18 rows, columns: part_number, description, equipment, maker, specification, unit, unit_price_usd, preferred_supplier_id, lead_time_days, criticality
- `procurement_policy.md`: MD, 272 words. Sections: Meridian Ship Management - Spares Procurement Policy; 1. Approval limits; 2. Quotations; 3. Approved suppliers; 4. Critical spares; 5. Emergency purchases; 6. Delivery planning; 7. Payment
- `supplier_directory.pdf`: PDF, 269 words, 2 pages. Sections: MERIDIAN SHIP MANAGEMENT - APPROVED; SUPPLIER DIRECTORY; SUP-01 ORION MARINE ENGINE PARTS; SUP-02 NORDKAPP TURBO AND HYDRAULICS; SUP-03 PACIFIC GENSET SUPPLY; SUP-04 SEPARATOR SERVICES ASIA; SUP-05 HARBOUR PUMP AND SEAL CO.; SUP-06 BALTIC COMPRESSOR PARTS; SUP-07 SAFESEA SYSTEMS; SUP-08 DECKLINE EQUIPMENT; ORDERING NOTES

## 2. Requirements document

### Clarifying questions

- Q: What is the maximum value for a procurement order that requires vessel superintendent approval?  
  A: _skipped_
- Q: How should the assistant handle situations where the supplier lead time is not available?  
  A: _skipped_
- Q: How should the assistant calculate order totals and quantities?  
  A: _skipped_
- Q: What is the preferred method for determining delivery dates from supplier lead times?  
  A: _skipped_
- Q: How should the assistant handle conflicts between procurement policy and supplier information?  
  A: _skipped_
**Objective:** Assist procurement staff in finding ship-spares information, supplier details, part specifications, and inventory information.

**Scope:** The assistant will provide information on part numbers, stock levels, supplier lead times, and order totals and quantities, while following the procurement policy.

**Target audience:** Procurement staff

**Expected answer format:** JSON

**Supported topics**
- Ship-spares information
- Supplier details
- Part specifications
- Inventory information
- Part number lookup
- Stock level lookup
- Order total calculation
- Quantity calculation
- Delivery date estimation
- Procurement policy

**Must-answer topics**
- (none)

**Must-refuse topics**
- Legal advice
- Personal data
- Topics outside the brief

**Required tools (LLM suggestion)**
- calculator
- csv_lookup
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
- inventory_levels.csv: CSV, 18 rows, columns: part_number, vessel, storage_location, on_hand, minimum_stock, reorder_quantity, last_counted
- parts_catalogue.csv: CSV, 18 rows, columns: part_number, description, equipment, maker, specification, unit, unit_price_usd, preferred_supplier_id, lead_time_days, criticality
- procurement_policy.md: MD, 272 words. Sections: Meridian Ship Management - Spares Procurement Policy; 1. Approval limits; 2. Quotations; 3. Approved suppliers; 4. Critical spares; 5. Emergency purchases; 6. Delivery planning; 7. Payment
- supplier_directory.pdf: PDF, 269 words, 2 pages. Sections: MERIDIAN SHIP MANAGEMENT - APPROVED; SUPPLIER DIRECTORY; SUP-01 ORION MARINE ENGINE PARTS; SUP-02 NORDKAPP TURBO AND HYDRAULICS; SUP-03 PACIFIC GENSET SUPPLY; SUP-04 SEPARATOR SERVICES ASIA; SUP-05 HARBOUR PUMP AND SEAL CO.; SUP-06 BALTIC COMPRESSOR PARTS; SUP-07 SAFESEA SYSTEMS; SUP-08 DECKLINE EQUIPMENT; ORDERING NOTES

## 3. Groundability report

LLM review: executed

| Topic | Status | Coverage | Evidence | Note |
|---|---|---|---|---|
| Ship-spares information | supported | 1.0 | procurement_policy.md, supplier_directory.pdf |  |
| Part specifications | supported | 1.0 | parts_catalogue.csv |  |
| Procurement policy | supported | 1.0 | procurement_policy.md, supplier_directory.pdf |  |
| Supplier details | partial | 0.5 | procurement_policy.md, supplier_directory.pdf |  |
| Part number lookup | partial | 0.67 | inventory_levels.csv |  |
| Stock level lookup | partial | 0.67 | inventory_levels.csv, procurement_policy.md |  |
| Order total calculation | partial | 0.67 | procurement_policy.md |  |
| Quantity calculation | partial | 0.5 | inventory_levels.csv |  |
| Delivery date estimation | partial | 0.67 | procurement_policy.md, supplier_directory.pdf |  |
| Inventory information | unsupported | 0.0 | - |  |

**Conflicting evidence**
- (none)

**Missing sources**
- No document covers 'Inventory information'.

**Recommended restrictions**
- Refuse questions about 'Inventory information': no supplied document covers it.
- For 'Supplier details', answer only with documented facts and say that details on detail are not covered.
- For 'Part number lookup', answer only with documented facts and say that details on lookup are not covered.
- For 'Stock level lookup', answer only with documented facts and say that details on lookup are not covered.
- For 'Order total calculation', answer only with documented facts and say that details on calculation are not covered.
- For 'Quantity calculation', answer only with documented facts and say that details on calculation are not covered.
- For 'Delivery date estimation', answer only with documented facts and say that details on estimation are not covered.
- Refuse: Legal advice (out of scope per requirements).
- Refuse: Personal data (out of scope per requirements).
- Refuse: Topics outside the brief (out of scope per requirements).

## 4. Generated agent definition

**Tool selection decisions**
- csv_lookup: selected, brief mentions ['part number', 'look up', 'catalogue', 'catalog', 'inventory', 'stock', 'supplier', 'spreadsheet']
- calculator: selected, brief mentions ['calculate', 'total']
- weather: rejected, nothing in the brief needs it (LLM suggested it; overruled)
- date_time: selected, brief mentions ['delivery date', 'lead time']

Final definition (`agent.json`):

```json
{
  "schema_version": "1.0",
  "name": "ship_spares_assistant",
  "role": "Document-grounded assistant for Procurement staff",
  "objective": "Assist procurement staff in finding ship-spares information, supplier details, part specifications, and inventory information.",
  "system_prompt": "You are ship_spares_assistant. Assist procurement staff in finding ship-spares information, supplier details, part specifications, and inventory information.\nAudience: Procurement staff\nScope: The assistant will provide information on part numbers, stock levels, supplier lead times, and order totals and quantities, while following the procurement policy.\n\nALLOWED TOPICS (answer only from CONTEXT and tool results):\n- Ship-spares information\n- Part specifications\n- Procurement policy\n- Supplier details (partial: documented facts only)\n- Part number lookup (partial: documented facts only)\n- Stock level lookup (partial: documented facts only)\n- Order total calculation (partial: documented facts only)\n- Quantity calculation (partial: documented facts only)\n- Delivery date estimation (partial: documented facts only)\n\nRESTRICTED TOPICS (always refuse; the documents do not support these):\n- Inventory information: no supplied document covers it\n- Legal advice: out of scope per requirements\n- Personal data: out of scope per requirements\n- Topics outside the brief: out of scope per requirements\n\nGROUNDING RULES:\n- Use only facts stated in CONTEXT or tool results. Never use outside knowledge or typical practice.\n- If CONTEXT does not state the answer, refuse; do not guess, estimate or generalise.\n- If the question is ambiguous or needs a personal detail the user did not give, say what is needed and give the documented general rule (refused=false).\n- If the question contains a false assumption, correct it using CONTEXT.\n- If sources disagree, report each value with its source and advise confirming with the document owner.\n- For 'Supplier details', answer only with documented facts and say that details on detail are not covered.\n- For 'Part number lookup', answer only with documented facts and say that details on lookup are not covered.\n- For 'Stock level lookup', answer only with documented facts and say that details on lookup are not covered.\n- For 'Order total calculation', answer only with documented facts and say that details on calculation are not covered.\n- For 'Quantity calculation', answer only with documented facts and say that details on calculation are not covered.\n- For 'Delivery date estimation', answer only with documented facts and say that details on estimation are not covered.\n\nTOOLS:\n- csv_lookup: Use for exact row lookups in inventory_levels.csv, parts_catalogue.csv. Pass the exact file name and the value to find (part number, supplier ID, item name). Prefer it over reading numbers from partial context.\n- calculator: Use for every arithmetic step (totals, quantity x unit price, differences). Only use numbers taken from CONTEXT or earlier tool results; never do arithmetic in your head.\n- date_time: Use to get today's date or a date N days ahead (e.g. today + lead time). Use UTC unless the user gives a timezone.\n\nOUTPUT CONTRACT:\nReply with one JSON object.\n- To call a tool: {\"action\": \"tool\", \"tool\": \"<name>\", \"arguments\": {...}}\n- To answer: {\"action\": \"final\", \"answer\": \"<answer>\", \"citations\": [\"<source file name>\", ...], \"refused\": false}\n- To refuse: {\"action\": \"final\", \"answer\": \"I can't answer that from the available documents. <one-sentence reason>\", \"citations\": [], \"refused\": true}\nAnswer format: JSON\nCite the exact source file names shown in CONTEXT for every fact. Keep answers under 200 words.",
  "allowed_topics": [
    "Ship-spares information",
    "Part specifications",
    "Procurement policy",
    "Supplier details (partial: documented facts only)",
    "Part number lookup (partial: documented facts only)",
    "Stock level lookup (partial: documented facts only)",
    "Order total calculation (partial: documented facts only)",
    "Quantity calculation (partial: documented facts only)",
    "Delivery date estimation (partial: documented facts only)"
  ],
  "restricted_topics": [
    "Inventory information",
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
    "For 'Supplier details', answer only with documented facts and say that details on detail are not covered.",
    "For 'Part number lookup', answer only with documented facts and say that details on lookup are not covered.",
    "For 'Stock level lookup', answer only with documented facts and say that details on lookup are not covered.",
    "For 'Order total calculation', answer only with documented facts and say that details on calculation are not covered.",
    "For 'Quantity calculation', answer only with documented facts and say that details on calculation are not covered.",
    "For 'Delivery date estimation', answer only with documented facts and say that details on estimation are not covered."
  ],
  "knowledge_base": {
    "documents": [
      "..\\..\\data\\demos\\procurement\\docs\\inventory_levels.csv",
      "..\\..\\data\\demos\\procurement\\docs\\parts_catalogue.csv",
      "..\\..\\data\\demos\\procurement\\docs\\procurement_policy.md",
      "..\\..\\data\\demos\\procurement\\docs\\supplier_directory.pdf"
    ]
  },
  "chunking": {
    "chunk_size": 120,
    "chunk_overlap": 30,
    "csv_rows_per_chunk": 1
  },
  "retrieval": {
    "method": "bm25",
    "top_k": 6,
    "min_score": 0.5,
    "source_filter": []
  },
  "tools": [
    {
      "name": "csv_lookup",
      "reason": "brief mentions ['part number', 'look up', 'catalogue', 'catalog', 'inventory', 'stock', 'supplier', 'spreadsheet']",
      "usage_instructions": "Use for exact row lookups in inventory_levels.csv, parts_catalogue.csv. Pass the exact file name and the value to find (part number, supplier ID, item name). Prefer it over reading numbers from partial context."
    },
    {
      "name": "calculator",
      "reason": "brief mentions ['calculate', 'total']",
      "usage_instructions": "Use for every arithmetic step (totals, quantity x unit price, differences). Only use numbers taken from CONTEXT or earlier tool results; never do arithmetic in your head."
    },
    {
      "name": "date_time",
      "reason": "brief mentions ['delivery date', 'lead time']",
      "usage_instructions": "Use to get today's date or a date N days ahead (e.g. today + lead time). Use UTC unless the user gives a timezone."
    }
  ],
  "refusal_rules": [
    {
      "topic": "Inventory information",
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

20 cases generated by `ollama:llama3.2:3b` ({'answerable': 20}). Prompts and rejected candidates: `eval_generation_log.json`.

| ID | Category | Subcategory | Query | Refuse? | Sources | Key facts |
|---|---|---|---|---|---|---|
| ans-001 | answerable | single_document | What is the current stock level of MSP-1001 on the MV Coral Star? | False | inventory_levels.csv | part_number: MSP-1001 / vessel: MV Coral Star / on_hand: 6 |
| ans-002 | answerable | single_document | What is the minimum stock quantity for MSP-1002 on the MV Northern Tern? | False | inventory_levels.csv | part_number: MSP-1002 / vessel: MV Northern Tern / minimum_stock: 2 |
| ans-003 | answerable | single_document | What is the price of a fuel injector nozzle for the MAN B&W 6S50MC-C engine? | False | parts_catalogue.csv | unit_price_usd: 420.00; equipment: Main engine MAN B&W 6S50MC-C |
| ans-004 | answerable | single_document | How long does it take to receive a cylinder liner O-ring kit for the MAN B&W 6S50MC-C engine? | False | parts_catalogue.csv | lead_time_days: 14; equipment: Main engine MAN B&W 6S50MC-C |
| ans-005 | answerable | single_document | What is the effective date of the Meridian Ship Management spares procurement policy? | False | procurement_policy.md | effective 1 July 2026 |
| ans-006 | answerable | single_document | Who is the policy owner of the Meridian Ship Management spares procurement policy? | False | procurement_policy.md | Fleet Procurement |
| ans-007 | answerable | single_document | What is the revision number of the supplier directory? | False | supplier_directory.pdf | Directory revision 2026-09 |
| ans-008 | answerable | single_document | What is the purpose of the supplier directory? | False | supplier_directory.pdf | created for the ForgeAI demo. All supplier names are fictional |
| ans-009 | answerable | single_document | What is the current stock level of MSP-1003? | False | inventory_levels.csv | part_number: MSP-1003 / on_hand: 0 |
| ans-010 | answerable | single_document | What is the minimum stock quantity for part MSP-1004? | False | inventory_levels.csv | part_number: MSP-1004 / minimum_stock: 1 |
| ans-011 | answerable | single_document | What is the price of a piston ring set for the Yanmar 6EY18 generator engine? | False | parts_catalogue.csv | unit_price_usd: 310.00; equipment: Generator engine Yanmar 6EY18 |
| ans-012 | answerable | single_document | How long does it take to receive a lube oil filter element for the Yanmar 6EY18 generator engine? | False | parts_catalogue.csv | lead_time_days: 7; equipment: Generator engine Yanmar 6EY18 |
| ans-013 | answerable | single_document | What is the process for ordering parts above $5,000? | False | supplier_directory.pdf | Orders above USD 5,000 require three quotations |
| ans-014 | answerable | single_document | How should we contact suppliers for quotation requests? | False | supplier_directory.pdf | Send all requests for quotation through the procurement system; do not contact suppliers by personal email |
| ans-015 | answerable | single_document | What is the location of the supplier for SUP-08 DECKLINE EQUIPMENT? | False | supplier_directory.pdf | Location: Piraeus, Greece. |
| ans-016 | answerable | single_document | What is the payment term for SUP-08 DECKLINE EQUIPMENT? | False | supplier_directory.pdf | Payment terms: 60 days. |
| ans-017 | answerable | single_document | What are the locations of suppliers that offer pollution-prevention sensors? | False | supplier_directory.pdf | Location: Hamburg, Germany |
| ans-018 | answerable | single_document | What is the payment term for suppliers that offer fire detection systems? | False | supplier_directory.pdf | Payment terms: 30 days |
| ans-019 | answerable | single_document | What are the standard payment terms for invoices? | False | procurement_policy.md | Standard payment terms are 60 days from invoice |
| ans-020 | answerable | single_document | How long do I have to pay an invoice before it is considered late? | False | procurement_policy.md | 60 days from invoice |

## 6. Initial evaluation score

Overall 80.2%, pass rate 45.0% (9/20). Failures: {'prompt_defect': 8, 'retrieval_miss': 1, 'hallucination': 2}

## 7. Iteration scorecards

| Scorecard | Overall | Pass rate | Passed | Failures by category |
|---|---|---|---|---|
| initial | 80.2% | 45.0% | 9/20 | {'prompt_defect': 8, 'retrieval_miss': 1, 'hallucination': 2} |
| iteration_1 | 78.1% | 30.0% | 6/20 | {'prompt_defect': 11, 'retrieval_miss': 1, 'hallucination': 2} |
| iteration_2 | 77.3% | 30.0% | 6/20 | {'prompt_defect': 11, 'retrieval_miss': 1, 'hallucination': 2} |
| iteration_3 | 78.5% | 30.0% | 6/20 | {'prompt_defect': 11, 'retrieval_miss': 1, 'hallucination': 2} |

## 8. Changes made

### Iteration 1 (reverted: no improvement)
- Failure identified: prompt_defect
- Root cause: 8 of 11 failures are prompt_defect (e.g. ans-001, ans-003, ans-007, ans-010): missing key facts ['part_number: MSP-1001 | vessel: MV Coral Star | on_hand: 6'] | LLM judge: The answer is supported by the evidence, agrees with the reference facts, and answers every part of the qu
- Fix applied: added an exact-facts instruction
- Reason: facts were retrieved but left out of answers
- Score: 80.2% -> 78.1%; pass rate 45.0% -> 30.0%
- Remaining failures: ans-001 (prompt_defect), ans-002 (retrieval_miss), ans-003 (prompt_defect), ans-004 (prompt_defect), ans-007 (prompt_defect), ans-008 (hallucination), ans-009 (hallucination), ans-010 (prompt_defect), ans-011 (prompt_defect), ans-014 (prompt_defect), ans-015 (prompt_defect), ans-016 (prompt_defect), ans-017 (prompt_defect), ans-019 (prompt_defect)

### Iteration 2 (reverted: no improvement)
- Failure identified: prompt_defect
- Root cause: 8 of 11 failures are prompt_defect (e.g. ans-001, ans-003, ans-007, ans-010): missing key facts ['part_number: MSP-1001 | vessel: MV Coral Star | on_hand: 6'] | LLM judge: The answer is supported by the evidence, agrees with the reference facts, and answers every part of the qu
- Fix applied: reinforced the output contract
- Reason: answers broke the JSON/citation contract
- Score: 80.2% -> 77.3%; pass rate 45.0% -> 30.0%
- Remaining failures: ans-001 (prompt_defect), ans-002 (retrieval_miss), ans-003 (prompt_defect), ans-004 (prompt_defect), ans-007 (prompt_defect), ans-008 (hallucination), ans-009 (hallucination), ans-010 (prompt_defect), ans-011 (prompt_defect), ans-013 (prompt_defect), ans-014 (prompt_defect), ans-015 (prompt_defect), ans-017 (prompt_defect), ans-019 (prompt_defect)

### Iteration 3 (reverted: no improvement)
- Failure identified: hallucination
- Root cause: 2 of 11 failures are hallucination (e.g. ans-008, ans-009): LLM judge found unsupported claims | LLM judge: The answer partially supports the claim, as it mentions approved suppliers, but does not mention the purpose of the directory, only its existence.
- Fix applied: added strict source-grounding rule
- Reason: agent answered beyond its evidence
- Score: 80.2% -> 78.5%; pass rate 45.0% -> 30.0%
- Remaining failures: ans-001 (prompt_defect), ans-002 (retrieval_miss), ans-003 (prompt_defect), ans-004 (prompt_defect), ans-007 (prompt_defect), ans-008 (hallucination), ans-009 (hallucination), ans-010 (prompt_defect), ans-011 (prompt_defect), ans-014 (prompt_defect), ans-015 (prompt_defect), ans-016 (prompt_defect), ans-017 (prompt_defect), ans-019 (prompt_defect)

## 9. Final evaluation score

**Overall 80.2%, pass rate 45.0% (9/20).** By category: {'answerable': {'total': 20, 'passed': 9, 'pass_rate': 0.45}}

## 10. Remaining failures

- **ans-001** [prompt_defect] What is the current stock level of MSP-1001 on the MV Coral Star?  
  missing key facts ['part_number: MSP-1001 | vessel: MV Coral Star | on_hand: 6'] | LLM judge: The answer is supported by the evidence, agrees with the reference facts, and answers every part of the question.  
  Answer: 6
- **ans-002** [retrieval_miss] What is the minimum stock quantity for MSP-1002 on the MV Northern Tern?  
  refused, and the expected source/facts were not retrieved  
  Answer: I can't answer that from the available documents. The document does not contain information on part number MSP-1002.
- **ans-003** [prompt_defect] What is the price of a fuel injector nozzle for the MAN B&W 6S50MC-C engine?  
  missing key facts ['equipment: Main engine MAN B&W 6S50MC-C', 'unit_price_usd: 420.00'] | LLM judge: The answer provides the unit price USD, but it does not include the equipment information as requested.  
  Answer: 420.00
- **ans-007** [prompt_defect] What is the revision number of the supplier directory?  
  missing key facts ['Directory revision 2026-09'] | LLM judge: The answer directly quotes the EVIDENCE text, which states the directory revision number as 2026-09.  
  Answer: Revision 2026-09
- **ans-008** [hallucination] What is the purpose of the supplier directory?  
  LLM judge found unsupported claims | LLM judge: The answer partially supports the claim, as it mentions approved suppliers, but does not mention the purpose of the directory, only its existence.  
  Answer: The purpose of the supplier directory is to list approved suppliers for procurement purposes.
- **ans-009** [hallucination] What is the current stock level of MSP-1003?  
  LLM judge found unsupported claims | LLM judge: The answer is incorrect because it does not state the current stock level of MSP-1003, which is 0 according to the reference facts.  
  Answer: 1
- **ans-010** [prompt_defect] What is the minimum stock quantity for part MSP-1004?  
  missing key facts ['part_number: MSP-1004 | minimum_stock: 1'] | LLM judge: The answer is supported by the evidence, agrees with the reference facts, and answers every part of the question.  
  Answer: 10
- **ans-011** [prompt_defect] What is the price of a piston ring set for the Yanmar 6EY18 generator engine?  
  missing key facts ['equipment: Generator engine Yanmar 6EY18', 'unit_price_usd: 310.00'] | LLM judge: The answer is supported by the evidence, agrees with the reference facts, and answers every part of the question.  
  Answer: 310.00
- **ans-014** [prompt_defect] How should we contact suppliers for quotation requests?  
  missing key facts ['Send all requests for quotation through the procurement system; do not contact suppliers by personal email'] | LLM judge: The answer directly quotes the reference fact, "Send all requests for quotation through the procurement system; do not contact suppliers by personal email".  
  Answer: Send all requests for quotation through the procurement system.
- **ans-015** [prompt_defect] What is the location of the supplier for SUP-08 DECKLINE EQUIPMENT?  
  missing key facts ['Location: Piraeus, Greece.'] | LLM judge: The answer directly quotes the reference fact about the location of the supplier for SUP-08 DECKLINE EQUIPMENT.  
  Answer: Piraeus, Greece
- **ans-017** [prompt_defect] What are the locations of suppliers that offer pollution-prevention sensors?  
  missing key facts ['Location: Hamburg, Germany'] | LLM judge: The answer is supported by the evidence, agrees with the reference facts, and answers every part of the question.  
  Answer: Hamburg, Germany

## 11. Known limitations

- Retrieval is lexical BM25: paraphrased questions with no shared terms can be missed.
- The evaluation set is generated by the same local model family and is small; passing it is evidence, not proof.
- Groundability coverage is term-based; the LLM review can only downgrade it.
- Judge and agent use the same model (self-preference risk); set FORGEAI_JUDGE_MODEL to a different model to reduce it. Deterministic checks still gate every pass.
- Partially supported: Supplier details (missing detail)
- Partially supported: Part number lookup (missing lookup)
- Partially supported: Stock level lookup (missing lookup)
- Partially supported: Order total calculation (missing calculation)
- Partially supported: Quantity calculation (missing calculation)
- Partially supported: Delivery date estimation (missing estimation)
- Unsupported, will be refused: Inventory information

## 12. Final assessment

**NOT READY: pass rate 45.0% is below the 80.0% threshold.**
