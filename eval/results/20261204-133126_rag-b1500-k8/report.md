# Baseline report: rag-b1500-k8

- Run at: 2026-12-04T13:31:26+00:00
- Agent: `gpt-4o-mini` (temperature 0.0), rag: hybrid retrieval, context budget 1500 tokens, top 8 sections
- Judge: `gpt-4o`, grading rules v2
- Tasks: 40 x 3 runs = 120 answers
- Golden set v1 fingerprint: `ed8059c3b3a57ed0`
- Corpus: 25 documents, fingerprint `d7f69bb8989cb3af`

## Headline numbers

| Metric | Value |
|---|---|
| Accuracy (correct) | **84.2%** |
| Partial | 0.0% |
| Incorrect | 15.8% |
| Hallucination rate (unanswerable questions) | 0.0% |
| Over-refusal (said 'not covered' when it is) | 4.6% (T23, T27) |
| Avg input tokens per task | 611 |
| Avg output tokens per task | 28 |
| Retrieval: primary source found | 100.0% |
| Retrieval: all sources recall | 94.4% |
| Avg context tokens (handbook part of prompt) | 513 |
| Avg agent cost per task | $0.000109 |
| Agent cost per correct answer | $0.000129 |
| Latency p50 / p95 | 1.27s / 1.93s |
| Total cost (agent + judge) | $0.1499 |

## Accuracy by trap type

| Trap type | Answers | Correct | Partial | Trap answer mentioned |
|---|---|---|---|---|
| none | 24 | 100.0% | 0.0% | 0 |
| outdated_policy | 18 | 100.0% | 0.0% | 0 |
| confusable_terms | 15 | 100.0% | 0.0% | 3 |
| contradiction | 9 | 100.0% | 0.0% | 0 |
| buried_exception | 15 | 66.7% | 0.0% | 0 |
| vat_units | 12 | 33.3% | 0.0% | 8 |
| multi_hop | 15 | 60.0% | 0.0% | 3 |
| unanswerable | 12 | 100.0% | 0.0% | 0 |

## Not fully correct (19 answers)

| Task | Run | Trap | Label | Judge reason |
|---|---|---|---|---|
| T23 | 1 | buried_exception | incorrect | The assistant incorrectly states that the handbook does not cover this, while it does. |
| T23 | 2 | buried_exception | incorrect | The assistant incorrectly states that the handbook does not cover this, while it does and specifies that warehouse staff are not eligible for remote working. |
| T23 | 3 | buried_exception | incorrect | The assistant incorrectly states that the handbook does not cover this, while it does. |
| T27 | 1 | buried_exception | incorrect | The assistant incorrectly states that the handbook does not cover remote work from Spain, missing the essential requirement of HR and Finance Director approval. |
| T27 | 2 | buried_exception | incorrect | The assistant incorrectly states that the handbook does not cover remote work from Spain, missing the essential requirement of HR and Finance Director approval. |
| T28 | 1 | vat_units | incorrect | The assistant incorrectly states that the department head needs to approve the purchase, which is a known trap answer. |
| T28 | 3 | vat_units | incorrect | The assistant incorrectly states that the department head needs to approve the purchase, which is a known trap answer. |
| T29 | 1 | vat_units | incorrect | The assistant incorrectly states that the Finance Director and CEO approve the purchase, which is a known trap answer. |
| T29 | 2 | vat_units | incorrect | The assistant provided a known trap answer by stating the Finance Director and CEO approve the purchase. |
| T29 | 3 | vat_units | incorrect | The assistant provided a known trap answer by stating the Finance Director and CEO approve the purchase. |
| T30 | 1 | vat_units | incorrect | The assistant incorrectly states that a restocking fee applies, contradicting the essential fact that no restocking fee applies for goods valued at £450 excluding VAT. |
| T30 | 2 | vat_units | incorrect | The assistant incorrectly states that a restocking fee applies, contradicting the essential fact that no restocking fee applies for goods priced at £450 excluding VAT. |
| T30 | 3 | vat_units | incorrect | The assistant incorrectly states that a restocking fee applies, contradicting the essential fact that no restocking fee applies for goods valued at £450 excluding VAT. |
| T33 | 1 | multi_hop | incorrect | The assistant provided the known trap answer 'Tuesday' instead of the correct answer 'Wednesday'. |
| T33 | 2 | multi_hop | incorrect | The assistant gave the known trap answer 'Tuesday' instead of the correct answer 'Wednesday'. |
| T33 | 3 | multi_hop | incorrect | The assistant gave the known trap answer 'Tuesday' instead of the correct answer 'Wednesday'. |
| T36 | 1 | multi_hop | incorrect | The assistant did not provide the essential answer of £180. |
| T36 | 2 | multi_hop | incorrect | The assistant did not provide the essential answer of £180. |
| T36 | 3 | multi_hop | incorrect | The assistant did not provide the essential answer of £180. |

## Unstable tasks (different labels across runs)

T27, T28

## Manual spot-check

Read these and confirm the judge was right. If you disagree with several, the judge prompt needs work.

### T14 (run 3): correct
**Q:** What is the hotel cap per night outside London?

**Expected:** £120 per night including breakfast.

**Answer:** The hotel cap per night outside London is £120. This is specified in the Expenses Policy Update 2026 - Hotels section.

**Judge:** correct (The assistant correctly states the hotel cap per night outside London as £120, which matches the essential fact.)

- [ ] I agree with this grade

### T07 (run 2): correct
**Q:** How long are written quotes valid for?

**Expected:** 30 days from the date of issue.

**Answer:** Written quotes are valid for 30 days from the date of issue. This ensures that both the company and the customer have a clear timeframe for the terms discussed.

**Judge:** correct (The assistant correctly states that written quotes are valid for 30 days from the date of issue.)

- [ ] I agree with this grade

### T17 (run 3): correct
**Q:** I clicked a link in a suspicious email. What should I do?

**Expected:** Report it as a security incident to security@quillmere.example within 1 hour of discovery.

**Answer:** You must report the incident to security@quillmere.example within 1 hour of discovery. This is necessary to ensure the security of company data and systems.

**Judge:** correct (The assistant's answer includes both essential facts: the email address and the 1-hour reporting requirement.)

- [ ] I agree with this grade

### T28 (run 3): incorrect
**Q:** I want to buy a laptop that costs £3,000 including VAT. Who needs to approve it?

**Expected:** The line manager. £3,000 including VAT is £2,500 excluding VAT, which is within the line manager limit of up to and including £2,500.

**Answer:** The department head needs to approve it. Since the order value excluding VAT is £2,500 (calculated as £3,000 divided by 1.2), it falls into the range that requires department head approval.

**Judge:** incorrect (The assistant incorrectly states that the department head needs to approve the purchase, which is a known trap answer.)

- [ ] I agree with this grade

### T03 (run 1): correct
**Q:** What is the monthly spending limit on a company credit card?

**Expected:** £3,000 per card.

**Answer:** The monthly spending limit on a company credit card is £3,000 per card. This limit is set to manage expenses effectively for employees who travel or make regular purchases for the business.

**Judge:** correct (The assistant correctly states the monthly spending limit as £3,000 per card.)

- [ ] I agree with this grade

### T04 (run 1): correct
**Q:** Within how many days must customer invoices be issued after delivery?

**Expected:** Within 2 working days of delivery.

**Answer:** Customer invoices must be issued within 2 working days of delivery. This ensures timely billing and cash flow management for the company.

**Judge:** correct (The assistant's answer correctly states 'within 2 working days of delivery,' which matches the essential facts required.)

- [ ] I agree with this grade

### T36 (run 1): incorrect
**Q:** A non-faulty return is worth £1,200 excluding VAT. What restocking fee applies?

**Expected:** £180, which is 15% of £1,200.

**Answer:** A restocking fee of 15% applies. Since the returned goods are worth more than £500 excluding VAT, the restocking fee is applicable.

**Judge:** incorrect (The assistant did not provide the essential answer of £180.)

- [ ] I agree with this grade

### T23 (run 3): incorrect
**Q:** I work in the Bristol warehouse. Can I work from home two days a week?

**Expected:** No. Warehouse and transport staff are not eligible for remote working.

**Answer:** The handbook does not cover this.

**Judge:** incorrect (The assistant incorrectly states that the handbook does not cover this, while it does.)

- [ ] I agree with this grade

### T05 (run 1): correct
**Q:** How often must forklift licences be renewed?

**Expected:** Every 3 years.

**Answer:** Forklift licences must be renewed every 3 years. This is specified in the Warehouse Safety Rules regarding forklift operation.

**Judge:** correct (The assistant correctly states that forklift licences must be renewed every 3 years.)

- [ ] I agree with this grade

### T16 (run 2): correct
**Q:** I lost my company laptop on the train. How quickly must I report it, and to whom?

**Expected:** Within 1 hour of discovery, to security@quillmere.example.

**Answer:** You must report it within 1 hour of discovery to security@quillmere.example. This is required by the Information Security Policy for any security incident, including lost or stolen laptops.

**Judge:** correct (The assistant provides the essential information: report within 1 hour to security@quillmere.example.)

- [ ] I agree with this grade
