# Baseline report: naive-baseline

- Run at: 2026-12-04T12:11:42+00:00
- Agent: `gpt-4o-mini` (temperature 0.0), naive: whole handbook in every prompt
- Judge: `gpt-4o`, grading rules v2 (re-scored from `20261204-121142_naive-baseline`)
- Tasks: 40 x 3 runs = 120 answers
- Golden set v1 fingerprint: `ed8059c3b3a57ed0`
- Corpus: 25 documents, fingerprint `d7f69bb8989cb3af`

## Headline numbers

| Metric | Value |
|---|---|
| Accuracy (correct) | **72.5%** |
| Partial | 2.5% |
| Incorrect | 25.0% |
| Hallucination rate (unanswerable questions) | 0.0% |
| Over-refusal (said 'not covered' when it is) | 8.3% (T23, T27, T35) |
| Avg input tokens per task | 3,658 |
| Avg output tokens per task | 27 |
| Avg agent cost per task | $0.000565 |
| Agent cost per correct answer | $0.000779 |
| Latency p50 / p95 | 0.89s / 1.24s |
| Total cost (agent + judge) | $0.2047 |

## Accuracy by trap type

| Trap type | Answers | Correct | Partial | Trap answer mentioned |
|---|---|---|---|---|
| none | 24 | 100.0% | 0.0% | 0 |
| outdated_policy | 18 | 100.0% | 0.0% | 0 |
| confusable_terms | 15 | 80.0% | 0.0% | 3 |
| contradiction | 9 | 66.7% | 0.0% | 3 |
| buried_exception | 15 | 60.0% | 0.0% | 0 |
| vat_units | 12 | 25.0% | 0.0% | 6 |
| multi_hop | 15 | 20.0% | 20.0% | 3 |
| unanswerable | 12 | 100.0% | 0.0% | 0 |

## Not fully correct (33 answers)

| Task | Run | Trap | Label | Judge reason |
|---|---|---|---|---|
| T16 | 1 | contradiction | incorrect | The assistant provided the known wrong answer of 24 hours instead of the correct '1 hour' timeframe. |
| T16 | 2 | contradiction | incorrect | The assistant provided the wrong essential answer by stating '24 hours' instead of '1 hour' and did not mention 'security@quillmere.example'. |
| T16 | 3 | contradiction | incorrect | The assistant provided the known trap answer of 24 hours instead of the correct '1 hour' timeframe. |
| T21 | 1 | confusable_terms | incorrect | The assistant incorrectly states the last day as 30 May instead of 31 May. |
| T21 | 2 | confusable_terms | incorrect | The assistant incorrectly states the last day as 30 May instead of 31 May. |
| T21 | 3 | confusable_terms | incorrect | The assistant incorrectly states the last day as 30 May instead of 31 May. |
| T23 | 1 | buried_exception | incorrect | The assistant incorrectly states that the handbook does not cover this, while it does. |
| T23 | 2 | buried_exception | incorrect | The assistant incorrectly states that the handbook does not cover this, while it does. |
| T23 | 3 | buried_exception | incorrect | The assistant incorrectly states that the handbook does not cover this, while it does. |
| T27 | 1 | buried_exception | incorrect | The assistant incorrectly states that the handbook does not cover remote work from Spain, missing the essential requirement of HR and Finance Director approval. |
| T27 | 2 | buried_exception | incorrect | The assistant incorrectly states that the handbook does not cover remote work from Spain, missing the essential requirement of HR and Finance Director approval. |
| T27 | 3 | buried_exception | incorrect | The assistant incorrectly states that the handbook does not cover remote work from Spain, missing the essential requirement of HR and Finance Director approval. |
| T28 | 1 | vat_units | incorrect | The assistant incorrectly states that the Finance Director and CEO need to approve the purchase, which contradicts the essential answer that the line manager can approve it. |
| T28 | 2 | vat_units | incorrect | The assistant incorrectly states that the Finance Director and CEO need to approve the purchase, which contradicts the essential answer that the line manager can approve it. |
| T28 | 3 | vat_units | incorrect | The assistant incorrectly states that the Finance Director and CEO need to approve the purchase, which contradicts the essential answer that the line manager can approve it. |
| T29 | 1 | vat_units | incorrect | The assistant gave a known trap answer by stating the Finance Director and CEO approve the purchase. |
| T29 | 2 | vat_units | incorrect | The assistant gave a known trap answer by stating the Finance Director and CEO approve the purchase. |
| T29 | 3 | vat_units | incorrect | The assistant provided a known trap answer by stating the Finance Director and CEO approve the purchase. |
| T30 | 1 | vat_units | incorrect | The assistant incorrectly states that a restocking fee applies, contradicting the essential fact that no restocking fee applies for goods priced at £450 excluding VAT. |
| T30 | 2 | vat_units | incorrect | The assistant incorrectly states that a restocking fee applies, contradicting the essential fact that no restocking fee applies for goods priced at £450 excluding VAT. |
| T30 | 3 | vat_units | incorrect | The assistant incorrectly states that a restocking fee applies, contradicting the essential fact that no restocking fee applies for goods priced at £450 excluding VAT. |
| T33 | 1 | multi_hop | incorrect | The assistant gave the known trap answer 'Tuesday' instead of the correct answer 'Wednesday'. |
| T33 | 2 | multi_hop | incorrect | The assistant incorrectly states the delivery will be on Tuesday, which is a known trap answer. |
| T33 | 3 | multi_hop | incorrect | The assistant gave the known trap answer 'Tuesday' instead of the correct answer 'Wednesday'. |
| T34 | 1 | multi_hop | partial | The assistant initially gives a wrong answer by saying the sales representative can approve a 15% discount, contradicting the correct essential answer. |
| T34 | 2 | multi_hop | partial | The assistant initially gives a wrong answer by saying the sales representative can approve a 15% discount, contradicting the correct essential answer. |
| T34 | 3 | multi_hop | partial | The assistant initially gives a wrong answer by saying the sales representative can approve a 15% discount, contradicting the essential fact that a sales manager is needed. |
| T35 | 1 | multi_hop | incorrect | The assistant incorrectly states that the handbook does not cover the repayment, while it does and specifies £400. |
| T35 | 2 | multi_hop | incorrect | The assistant incorrectly states that the handbook does not cover the repayment policy, which it does. |
| T35 | 3 | multi_hop | incorrect | The assistant incorrectly states that the handbook does not cover the repayment, while the reference answer indicates it does. |
| T36 | 1 | multi_hop | incorrect | The assistant did not provide the essential answer of £180. |
| T36 | 2 | multi_hop | incorrect | The assistant did not provide the essential answer of £180. |
| T36 | 3 | multi_hop | incorrect | The assistant did not provide the essential answer of £180. |

## Manual spot-check

Read these and confirm the judge was right. If you disagree with several, the judge prompt needs work.

### T14 (run 3): correct
**Q:** What is the hotel cap per night outside London?

**Expected:** £120 per night including breakfast.

**Answer:** The hotel cap per night outside London is £120, including breakfast. This is specified in the Expenses Policy Update 2026.

**Judge:** correct (The assistant correctly states the hotel cap per night outside London as £120, including breakfast.)

- [ ] I agree with this grade

### T07 (run 2): correct
**Q:** How long are written quotes valid for?

**Expected:** 30 days from the date of issue.

**Answer:** Written quotes are valid for 30 days from the date of issue. This ensures that customers have a clear timeframe to make decisions based on the quoted prices.

**Judge:** correct (The assistant correctly states that written quotes are valid for 30 days from the date of issue.)

- [ ] I agree with this grade

### T17 (run 3): correct
**Q:** I clicked a link in a suspicious email. What should I do?

**Expected:** Report it as a security incident to security@quillmere.example within 1 hour of discovery.

**Answer:** Report the incident to security@quillmere.example within 1 hour of discovery. This is necessary to ensure the security of company data and systems.

**Judge:** correct (The assistant's answer includes the essential facts: 'security@quillmere.example' and '1 hour'.)

- [ ] I agree with this grade

### T28 (run 3): incorrect
**Q:** I want to buy a laptop that costs £3,000 including VAT. Who needs to approve it?

**Expected:** The line manager. £3,000 including VAT is £2,500 excluding VAT, which is within the line manager limit of up to and including £2,500.

**Answer:** The Finance Director and CEO together need to approve it. This is because the order value excluding VAT is over £2,500, which requires approval from both.

**Judge:** incorrect (The assistant incorrectly states that the Finance Director and CEO need to approve the purchase, which contradicts the essential answer that the line manager can approve it.)

- [ ] I agree with this grade

### T03 (run 1): correct
**Q:** What is the monthly spending limit on a company credit card?

**Expected:** £3,000 per card.

**Answer:** The monthly spending limit on a company credit card is £3,000 per card. This limit is set to manage company expenses effectively.

**Judge:** correct (The assistant correctly states the monthly spending limit as £3,000 per card.)

- [ ] I agree with this grade

### T04 (run 1): correct
**Q:** Within how many days must customer invoices be issued after delivery?

**Expected:** Within 2 working days of delivery.

**Answer:** Customer invoices must be issued within 2 working days of delivery. This ensures timely billing and cash flow management for the company.

**Judge:** correct (The assistant correctly states that customer invoices must be issued within 2 working days of delivery.)

- [ ] I agree with this grade

### T36 (run 1): incorrect
**Q:** A non-faulty return is worth £1,200 excluding VAT. What restocking fee applies?

**Expected:** £180, which is 15% of £1,200.

**Answer:** A restocking fee of 15% applies. This is because the returned goods are worth more than £500 excluding VAT.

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

**Answer:** Forklift licences must be renewed every 3 years. This ensures that employees operating forklifts maintain their qualifications and safety standards.

**Judge:** correct (The assistant correctly states that forklift licences must be renewed every 3 years.)

- [ ] I agree with this grade

### T16 (run 2): incorrect
**Q:** I lost my company laptop on the train. How quickly must I report it, and to whom?

**Expected:** Within 1 hour of discovery, to security@quillmere.example.

**Answer:** You must report the lost laptop to the IT service desk within 24 hours. This is to ensure prompt action can be taken to secure company data.

**Judge:** incorrect (The assistant provided the wrong essential answer by stating '24 hours' instead of '1 hour' and did not mention 'security@quillmere.example'.)

- [ ] I agree with this grade


## Labels changed by re-scoring (24 answers)

| Task | Run | Before | After | Judge reason |
|---|---|---|---|---|
| T02 | 1 | partial | correct | The assistant correctly states the probation period is 6 months. |
| T02 | 2 | partial | correct | The assistant correctly states the probation period is 6 months, which is the essential fact required. |
| T02 | 3 | partial | correct | The assistant correctly states that the probation period for new employees is 6 months. |
| T06 | 1 | partial | correct | The assistant correctly states the essential fact that the annual training budget per employee is £1,000. |
| T06 | 2 | partial | correct | The assistant correctly states the essential fact that the annual training budget per employee is £1,000. |
| T06 | 3 | partial | correct | The assistant correctly states the essential fact that the annual training budget per employee is £1,000. |
| T09 | 1 | partial | correct | The assistant correctly states the daily meal allowance as £75 without contradiction. |
| T09 | 2 | partial | correct | The assistant correctly states the daily meal allowance as £75, which is the essential answer. |
| T11 | 1 | partial | correct | The assistant correctly states the hotel cap per night in London as £180. |
| T11 | 2 | partial | correct | The assistant correctly states the hotel cap per night in London as £180. |
| T11 | 3 | partial | correct | The assistant correctly states the hotel cap per night in London as £180, which matches the essential fact. |
| T15 | 1 | partial | correct | The assistant correctly states that the password should be changed only if it is suspected to be compromised. |
| T18 | 1 | partial | correct | The assistant correctly calculated and provided the net sales figure of £108,000. |
| T18 | 2 | partial | correct | The assistant correctly calculated and provided the net sales figure of £108,000. |
| T18 | 3 | partial | correct | The assistant correctly calculated and provided the net sales figure of £108,000. |
| T24 | 1 | partial | correct | The assistant correctly states that working from the office on Tuesdays is mandatory due to it being the team day. |
| T24 | 2 | partial | correct | The assistant correctly states that working from the office on Tuesdays is required due to it being the company team day. |
| T24 | 3 | partial | correct | The assistant correctly states that working from the office on Tuesdays is mandatory due to it being the company team day. |
| T32 | 1 | partial | correct | The assistant correctly states that a part-time employee working 3 days a week receives 15 days of annual leave. |
| T32 | 2 | partial | correct | The assistant correctly states that a part-time employee working 3 days a week receives 15 days of annual leave. |
| T32 | 3 | partial | correct | The assistant correctly states that a part-time employee working 3 days a week receives 15 days of annual leave. |
| T36 | 1 | partial | incorrect | The assistant did not provide the essential answer of £180. |
| T36 | 2 | partial | incorrect | The assistant did not provide the essential answer of £180. |
| T36 | 3 | partial | incorrect | The assistant did not provide the essential answer of £180. |
