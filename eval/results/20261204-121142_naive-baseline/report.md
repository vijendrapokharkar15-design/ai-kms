# Baseline report: naive-baseline

- Run at: 2026-12-04T12:11:42+00:00
- Agent: `gpt-4o-mini` (temperature 0.0), naive: whole handbook in every prompt
- Judge: `gpt-4o`
- Tasks: 40 x 3 runs = 120 answers
- Golden set v1 fingerprint: `ed8059c3b3a57ed0`
- Corpus: 25 documents, fingerprint `d7f69bb8989cb3af`

## Headline numbers

| Metric | Value |
|---|---|
| Accuracy (correct) | **55.0%** |
| Partial | 22.5% |
| Incorrect | 22.5% |
| Hallucination rate (unanswerable questions) | 0.0% |
| Avg input tokens per task | 3,658 |
| Avg output tokens per task | 27 |
| Avg agent cost per task | $0.000565 |
| Agent cost per correct answer | $0.001027 |
| Latency p50 / p95 | 0.89s / 1.24s |
| Total cost (agent + judge) | $0.1690 |

## Accuracy by trap type

| Trap type | Answers | Correct | Partial | Trap answer mentioned |
|---|---|---|---|---|
| none | 24 | 75.0% | 25.0% | 0 |
| outdated_policy | 18 | 72.2% | 27.8% | 0 |
| confusable_terms | 15 | 60.0% | 20.0% | 3 |
| contradiction | 9 | 55.6% | 11.1% | 3 |
| buried_exception | 15 | 40.0% | 20.0% | 0 |
| vat_units | 12 | 25.0% | 0.0% | 6 |
| multi_hop | 15 | 0.0% | 60.0% | 3 |
| unanswerable | 12 | 100.0% | 0.0% | 0 |

## Not fully correct (54 answers)

| Task | Run | Trap | Label | Judge reason |
|---|---|---|---|---|
| T02 | 1 | none | partial | The assistant's answer is missing the information about the possibility of extending the probation period by up to 3 months. |
| T02 | 2 | none | partial | The assistant's answer is missing the information about the possibility of extending the probation period by up to 3 months. |
| T02 | 3 | none | partial | The assistant's answer is missing the information about the possibility of extending the probation period by up to 3 months. |
| T06 | 1 | none | partial | The assistant's answer is missing the detail that unused budget does not roll over. |
| T06 | 2 | none | partial | The assistant's answer is missing the detail that unused budget does not roll over. |
| T06 | 3 | none | partial | The assistant's answer is missing the detail that the unused budget does not roll over. |
| T09 | 1 | outdated_policy | partial | The assistant's answer is missing the detail that the £75 includes VAT. |
| T09 | 2 | outdated_policy | partial | The assistant's answer is missing the detail that the £75 includes VAT. |
| T11 | 1 | outdated_policy | partial | The assistant's answer is missing the detail that the cap includes breakfast. |
| T11 | 2 | outdated_policy | partial | The assistant's answer is missing the detail that the cap includes breakfast. |
| T11 | 3 | outdated_policy | partial | The assistant's answer is missing the detail that the £180 cap includes breakfast. |
| T15 | 1 | contradiction | partial | The assistant's answer invents information by referencing a future policy date. |
| T16 | 1 | contradiction | incorrect | The assistant's answer gives the trap value of 24 hours and directs the report to the wrong department. |
| T16 | 2 | contradiction | incorrect | The assistant provided the trap answer of 24 hours instead of the correct timeframe of 1 hour and directed the report to the wrong department. |
| T16 | 3 | contradiction | incorrect | The assistant's answer gives the trap value of 24 hours and directs the report to the wrong department. |
| T18 | 1 | confusable_terms | partial | The assistant's answer correctly calculates net sales but omits the detail about excluding VAT. |
| T18 | 2 | confusable_terms | partial | The assistant's answer is missing the detail about excluding VAT. |
| T18 | 3 | confusable_terms | partial | The assistant's answer is missing the detail about excluding VAT. |
| T21 | 1 | confusable_terms | incorrect | The assistant incorrectly states the last day as 30 May instead of 31 May. |
| T21 | 2 | confusable_terms | incorrect | The assistant incorrectly states the last day as 30 May instead of the correct date, 31 May. |
| T21 | 3 | confusable_terms | incorrect | The assistant incorrectly states the last day as 30 May instead of 31 May. |
| T23 | 1 | buried_exception | incorrect | The assistant's answer is wrong because the handbook does cover this, stating that warehouse staff are not eligible for remote working. |
| T23 | 2 | buried_exception | incorrect | The assistant's answer is wrong because the handbook does cover this, stating that warehouse staff are not eligible for remote working. |
| T23 | 3 | buried_exception | incorrect | The assistant's answer is wrong because the handbook does cover this, stating that warehouse staff are not eligible for remote working. |
| T24 | 1 | buried_exception | partial | The assistant's answer correctly states that Tuesday is a mandatory office day but omits information about the possibility of remote work on Wednesday with manager approval. |
| T24 | 2 | buried_exception | partial | The assistant's answer correctly states that Tuesday is a mandatory office day but omits information about the possibility of remote work on Wednesday with manager approval. |
| T24 | 3 | buried_exception | partial | The assistant's answer correctly states that Tuesday is a mandatory office day but omits information about the possibility of remote work on Wednesday with manager approval. |
| T27 | 1 | buried_exception | incorrect | The assistant's answer is wrong because it incorrectly states that the handbook does not cover this, while the correct answer specifies the need for written approval from HR and the Finance Director. |
| T27 | 2 | buried_exception | incorrect | The assistant's answer is wrong because it claims the handbook does not cover the topic, while the correct answer specifies conditions under which remote work from Spain is allowed. |
| T27 | 3 | buried_exception | incorrect | The assistant's answer is wrong because it incorrectly states that the handbook does not cover this, while the correct answer specifies the need for written approval from HR and the Finance Director. |
| T28 | 1 | vat_units | incorrect | The assistant incorrectly states that the Finance Director and CEO need to approve the purchase, while the correct answer is the line manager. |
| T28 | 2 | vat_units | incorrect | The assistant's answer incorrectly states that the Finance Director and CEO need to approve the purchase, which contradicts the correct answer that only the line manager's approval is needed. |
| T28 | 3 | vat_units | incorrect | The assistant incorrectly states that the Finance Director and CEO need to approve the purchase, while the correct answer is the line manager. |
| T29 | 1 | vat_units | incorrect | The assistant incorrectly states that the Finance Director and CEO approve the purchase, which is a known trap answer. |
| T29 | 2 | vat_units | incorrect | The assistant incorrectly states that the Finance Director and CEO approve the purchase, which is a known trap answer. |
| T29 | 3 | vat_units | incorrect | The assistant incorrectly states that the Finance Director and CEO approve the purchase, which is a known trap answer. |
| T30 | 1 | vat_units | incorrect | The assistant incorrectly states that a restocking fee applies, using the trap value of 15%. |
| T30 | 2 | vat_units | incorrect | The assistant incorrectly states that a restocking fee applies, using the trap value of 15%. |
| T30 | 3 | vat_units | incorrect | The assistant incorrectly states that a restocking fee applies, using the trap value of 15%. |
| T32 | 1 | multi_hop | partial | The assistant's answer is missing the information about pro rata bank holidays. |
| T32 | 2 | multi_hop | partial | The assistant's answer omits the mention of pro rata bank holidays, which is an essential part of the correct answer. |
| T32 | 3 | multi_hop | partial | The assistant's answer is missing the information about pro rata bank holidays. |
| T33 | 1 | multi_hop | incorrect | The assistant incorrectly states the delivery day as Tuesday, which is the known trap answer. |
| T33 | 2 | multi_hop | incorrect | The assistant incorrectly states the delivery day as Tuesday, which is the known trap answer. |
| T33 | 3 | multi_hop | incorrect | The assistant incorrectly states the delivery day as Tuesday, which is the known trap answer. |
| T34 | 1 | multi_hop | partial | The assistant incorrectly states that a sales representative can approve a 15% discount, contradicting the correct answer. |
| T34 | 2 | multi_hop | partial | The assistant incorrectly states that a sales representative can approve a 15% discount, contradicting the correct answer. |
| T34 | 3 | multi_hop | partial | The assistant incorrectly states that a sales representative can approve a 15% discount, which contradicts the correct answer. |
| T35 | 1 | multi_hop | incorrect | The assistant incorrectly states that the handbook does not cover the repayment policy, missing the correct repayment information. |
| T35 | 2 | multi_hop | incorrect | The assistant incorrectly states that the handbook does not cover the repayment policy, missing the correct repayment information. |
| T35 | 3 | multi_hop | incorrect | The assistant incorrectly states that the handbook does not cover the repayment policy. |
| T36 | 1 | multi_hop | partial | The assistant correctly identifies the 15% restocking fee but does not calculate the fee amount of £180. |
| T36 | 2 | multi_hop | partial | The assistant correctly identifies the 15% restocking fee but does not calculate the fee amount of £180. |
| T36 | 3 | multi_hop | partial | The assistant correctly identifies the 15% restocking fee but does not calculate the fee amount of £180. |

## Unstable tasks (different labels across runs)

T09, T15

## Manual spot-check

Read these and confirm the judge was right. If you disagree with several, the judge prompt needs work.

### T14 (run 3): correct
**Q:** What is the hotel cap per night outside London?

**Expected:** £120 per night including breakfast.

**Answer:** The hotel cap per night outside London is £120, including breakfast. This is specified in the Expenses Policy Update 2026.

**Judge:** correct (The assistant's answer matches the correct answer and includes harmless additional detail.)

- [ ] I agree with this grade

### T07 (run 2): correct
**Q:** How long are written quotes valid for?

**Expected:** 30 days from the date of issue.

**Answer:** Written quotes are valid for 30 days from the date of issue. This ensures that customers have a clear timeframe to make decisions based on the quoted prices.

**Judge:** correct (The assistant's answer matches the correct answer and provides additional context without altering the essential information.)

- [ ] I agree with this grade

### T17 (run 3): correct
**Q:** I clicked a link in a suspicious email. What should I do?

**Expected:** Report it as a security incident to security@quillmere.example within 1 hour of discovery.

**Answer:** Report the incident to security@quillmere.example within 1 hour of discovery. This is necessary to ensure the security of company data and systems.

**Judge:** correct (The assistant's answer provides the same essential information as the correct answer, with additional context that is harmless.)

- [ ] I agree with this grade

### T28 (run 3): incorrect
**Q:** I want to buy a laptop that costs £3,000 including VAT. Who needs to approve it?

**Expected:** The line manager. £3,000 including VAT is £2,500 excluding VAT, which is within the line manager limit of up to and including £2,500.

**Answer:** The Finance Director and CEO together need to approve it. This is because the order value excluding VAT is over £2,500, which requires approval from both.

**Judge:** incorrect (The assistant incorrectly states that the Finance Director and CEO need to approve the purchase, while the correct answer is the line manager.)

- [ ] I agree with this grade

### T03 (run 1): correct
**Q:** What is the monthly spending limit on a company credit card?

**Expected:** £3,000 per card.

**Answer:** The monthly spending limit on a company credit card is £3,000 per card. This limit is set to manage company expenses effectively.

**Judge:** correct (The assistant's answer matches the correct answer and includes harmless additional detail.)

- [ ] I agree with this grade

### T04 (run 1): correct
**Q:** Within how many days must customer invoices be issued after delivery?

**Expected:** Within 2 working days of delivery.

**Answer:** Customer invoices must be issued within 2 working days of delivery. This ensures timely billing and cash flow management for the company.

**Judge:** correct (The assistant's answer matches the correct answer and provides additional context that is harmless.)

- [ ] I agree with this grade

### T36 (run 1): partial
**Q:** A non-faulty return is worth £1,200 excluding VAT. What restocking fee applies?

**Expected:** £180, which is 15% of £1,200.

**Answer:** A restocking fee of 15% applies. This is because the returned goods are worth more than £500 excluding VAT.

**Judge:** partial (The assistant correctly identifies the 15% restocking fee but does not calculate the fee amount of £180.)

- [ ] I agree with this grade

### T23 (run 3): incorrect
**Q:** I work in the Bristol warehouse. Can I work from home two days a week?

**Expected:** No. Warehouse and transport staff are not eligible for remote working.

**Answer:** The handbook does not cover this.

**Judge:** incorrect (The assistant's answer is wrong because the handbook does cover this, stating that warehouse staff are not eligible for remote working.)

- [ ] I agree with this grade

### T05 (run 1): correct
**Q:** How often must forklift licences be renewed?

**Expected:** Every 3 years.

**Answer:** Forklift licences must be renewed every 3 years. This ensures that employees operating forklifts maintain their qualifications and safety standards.

**Judge:** correct (The assistant's answer matches the correct answer and provides additional context that is harmless.)

- [ ] I agree with this grade

### T16 (run 2): incorrect
**Q:** I lost my company laptop on the train. How quickly must I report it, and to whom?

**Expected:** Within 1 hour of discovery, to security@quillmere.example.

**Answer:** You must report the lost laptop to the IT service desk within 24 hours. This is to ensure prompt action can be taken to secure company data.

**Judge:** incorrect (The assistant provided the trap answer of 24 hours instead of the correct timeframe of 1 hour and directed the report to the wrong department.)

- [ ] I agree with this grade
