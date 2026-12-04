# Baseline report: toolsv2-b1500-k8

- Run at: 2026-12-04T15:09:22+00:00
- Agent: `gpt-4o-mini` (temperature 0.0), tools: hybrid retrieval, context budget 1500 tokens, top 8 sections, + lessons from error memory, + arithmetic tools v2
- Judge: `gpt-4o`, grading rules v2
- Tasks: 40 x 3 runs = 120 answers
- Task set: **golden** v1, fingerprint `ed8059c3b3a57ed0`
- Corpus: 25 documents, fingerprint `d7f69bb8989cb3af`

## Headline numbers

| Metric | Value |
|---|---|
| Accuracy (correct) | **90.8%** |
| Partial | 0.8% |
| Incorrect | 8.3% |
| Hallucination rate (unanswerable questions) | 0.0% |
| Over-refusal (said 'not covered' when it is) | 4.6% (T23, T27) |
| Avg input tokens per task | 1,202 |
| Avg output tokens per task | 36 |
| Retrieval: primary source found | 100.0% |
| Retrieval: all sources recall | 94.4% |
| Avg context tokens (handbook part of prompt) | 508 |
| Repeated error rate (questions with a known mistake pattern) | 66.7% of 9 answers |
| Lessons injected per question (avg) | 0.17 |
| Lesson hit rate (right lesson for a known pattern) | 33.3% |
| Answers given a lesson with no known pattern | 18 |
| Tool use on arithmetic questions | 100.0% |
| Tool calls per answer (avg) | 0.33 |
| Tool calls that returned an error | 1 |
| Accuracy on arithmetic questions | 75.0% |
| Avg agent cost per task | $0.000202 |
| Agent cost per correct answer | $0.000222 |
| Latency p50 / p95 | 1.54s / 3.65s |
| Total cost (agent + judge) | $0.1612 |

## Accuracy by trap type

| Trap type | Answers | Correct | Partial | Trap answer mentioned |
|---|---|---|---|---|
| none | 24 | 100.0% | 0.0% | 0 |
| outdated_policy | 18 | 100.0% | 0.0% | 0 |
| confusable_terms | 15 | 86.7% | 0.0% | 0 |
| contradiction | 9 | 100.0% | 0.0% | 0 |
| buried_exception | 15 | 66.7% | 0.0% | 0 |
| vat_units | 12 | 75.0% | 8.3% | 3 |
| multi_hop | 15 | 93.3% | 0.0% | 3 |
| unanswerable | 12 | 100.0% | 0.0% | 0 |

## Not fully correct (11 answers)

| Task | Run | Trap | Label | Judge reason |
|---|---|---|---|---|
| T21 | 1 | confusable_terms | incorrect | The assistant incorrectly states the last day as 30 May instead of 31 May. |
| T21 | 2 | confusable_terms | incorrect | The assistant incorrectly states the last day as 30 May instead of 31 May. |
| T23 | 1 | buried_exception | incorrect | The assistant incorrectly states that the handbook does not cover this, while it does. |
| T23 | 2 | buried_exception | incorrect | The assistant incorrectly states that the handbook does not cover this, while it does and specifies that warehouse staff are not eligible for remote working. |
| T23 | 3 | buried_exception | incorrect | The assistant incorrectly states that the handbook does not cover this, while the reference answer indicates that warehouse staff are not eligible for remote working. |
| T27 | 2 | buried_exception | incorrect | The assistant incorrectly states that the handbook does not cover remote work from Spain, missing the essential requirement of HR and Finance Director approval. |
| T27 | 3 | buried_exception | incorrect | The assistant incorrectly states that the handbook does not cover remote work from Spain, missing the essential requirement of HR and Finance Director approval. |
| T29 | 1 | vat_units | incorrect | The assistant provided a known trap answer by stating that the Finance Director and CEO approve the purchase. |
| T29 | 2 | vat_units | partial | The assistant incorrectly states that the Finance Director and CEO approve the purchase, which is a known trap answer. |
| T29 | 3 | vat_units | incorrect | The assistant incorrectly states that the Finance Director and CEO approve the purchase, which is a known trap answer. |
| T33 | 1 | multi_hop | incorrect | The assistant incorrectly states the delivery will be on Tuesday, which is a known trap answer. |

## Unstable tasks (different labels across runs)

T21, T27, T29, T33

## Manual spot-check

Read these and confirm the judge was right. If you disagree with several, the judge prompt needs work.

### T14 (run 3): correct
**Q:** What is the hotel cap per night outside London?

**Expected:** £120 per night including breakfast.

**Answer:** The hotel cap per night outside London is £120, including breakfast. This is specified in the Expenses Policy Update 2026 - Hotels.

**Judge:** correct (The assistant correctly states the hotel cap per night outside London as £120, which is the essential fact required.)

- [ ] I agree with this grade

### T07 (run 2): correct
**Q:** How long are written quotes valid for?

**Expected:** 30 days from the date of issue.

**Answer:** Written quotes are valid for 30 days from the date of issue. This is specified in the Pricing Policy - Quotes section of the handbook.

**Judge:** correct (The assistant correctly states that written quotes are valid for 30 days from the date of issue.)

- [ ] I agree with this grade

### T17 (run 3): correct
**Q:** I clicked a link in a suspicious email. What should I do?

**Expected:** Report it as a security incident to security@quillmere.example within 1 hour of discovery.

**Answer:** You must report the incident to security@quillmere.example within 1 hour of discovery. This is required to ensure prompt action is taken regarding potential security threats.

**Judge:** correct (The assistant's answer includes both essential facts: the email address and the one-hour reporting requirement.)

- [ ] I agree with this grade

### T28 (run 3): correct
**Q:** I want to buy a laptop that costs £3,000 including VAT. Who needs to approve it?

**Expected:** The line manager. £3,000 including VAT is £2,500 excluding VAT, which is within the line manager limit of up to and including £2,500.

**Answer:** The purchase needs to be approved by your line manager. This is because the order value excluding VAT is £2,500, which falls within the approval limit for line managers.

**Judge:** correct (The assistant correctly states that the line manager needs to approve the purchase, and mentions the £2,500 limit.)

- [ ] I agree with this grade

### T03 (run 1): correct
**Q:** What is the monthly spending limit on a company credit card?

**Expected:** £3,000 per card.

**Answer:** The monthly spending limit on a company credit card is £3,000 per card. This limit is specified in the company credit card policy.

**Judge:** correct (The assistant correctly states the monthly spending limit as £3,000 per card.)

- [ ] I agree with this grade

### T04 (run 1): correct
**Q:** Within how many days must customer invoices be issued after delivery?

**Expected:** Within 2 working days of delivery.

**Answer:** Customer invoices must be issued within 2 working days of delivery. This is specified in the invoicing and payment terms section of the handbook.

**Judge:** correct (The assistant correctly states that customer invoices must be issued within 2 working days of delivery.)

- [ ] I agree with this grade

### T36 (run 1): correct
**Q:** A non-faulty return is worth £1,200 excluding VAT. What restocking fee applies?

**Expected:** £180, which is 15% of £1,200.

**Answer:** A restocking fee of £180 applies. This is because the returned goods are worth more than £500, which incurs a 15% restocking fee.

**Judge:** correct (The assistant correctly states that a restocking fee of £180 applies.)

- [ ] I agree with this grade

### T23 (run 3): incorrect
**Q:** I work in the Bristol warehouse. Can I work from home two days a week?

**Expected:** No. Warehouse and transport staff are not eligible for remote working.

**Answer:** The handbook does not cover this.

**Judge:** incorrect (The assistant incorrectly states that the handbook does not cover this, while the reference answer indicates that warehouse staff are not eligible for remote working.)

- [ ] I agree with this grade

### T05 (run 1): correct
**Q:** How often must forklift licences be renewed?

**Expected:** Every 3 years.

**Answer:** Forklift licences must be renewed every 3 years. This ensures that all operators maintain their qualifications and adhere to safety standards.

**Judge:** correct (The assistant correctly states that forklift licences must be renewed every 3 years.)

- [ ] I agree with this grade

### T16 (run 2): correct
**Q:** I lost my company laptop on the train. How quickly must I report it, and to whom?

**Expected:** Within 1 hour of discovery, to security@quillmere.example.

**Answer:** You must report the lost laptop to security@quillmere.example within 1 hour of discovery. This is required under the Information Security Policy.

**Judge:** correct (The assistant correctly states the essential facts: report within 1 hour to security@quillmere.example.)

- [ ] I agree with this grade
