# Baseline report: learning-b1500-k8_holdout

- Run at: 2026-12-04T14:13:56+00:00
- Agent: `gpt-4o-mini` (temperature 0.0), learning: hybrid retrieval, context budget 1500 tokens, top 8 sections, + lessons from error memory
- Judge: `gpt-4o`, grading rules v2
- Tasks: 17 x 3 runs = 51 answers
- Task set: **holdout** v1, fingerprint `ac67c6352df58c53`
- Corpus: 25 documents, fingerprint `d7f69bb8989cb3af`

## Headline numbers

| Metric | Value |
|---|---|
| Accuracy (correct) | **80.4%** |
| Partial | 0.0% |
| Incorrect | 19.6% |
| Hallucination rate (unanswerable questions) | 0.0% |
| Over-refusal (said 'not covered' when it is) | 6.2% (H12) |
| Avg input tokens per task | 744 |
| Avg output tokens per task | 37 |
| Retrieval: primary source found | 100.0% |
| Retrieval: all sources recall | 100.0% |
| Avg context tokens (handbook part of prompt) | 553 |
| Repeated error rate (questions with a known mistake pattern) | 21.2% of 33 answers |
| Lessons injected per question (avg) | 1.41 |
| Lesson hit rate (right lesson for a known pattern) | 81.8% |
| Answers given a lesson with no known pattern | 12 |
| Avg agent cost per task | $0.000134 |
| Agent cost per correct answer | $0.000167 |
| Latency p50 / p95 | 1.54s / 3.32s |
| Total cost (agent + judge) | $0.0667 |

## Accuracy by trap type

| Trap type | Answers | Correct | Partial | Trap answer mentioned |
|---|---|---|---|---|
| none | 3 | 100.0% | 0.0% | 0 |
| confusable_terms | 3 | 100.0% | 0.0% | 0 |
| buried_exception | 9 | 66.7% | 0.0% | 0 |
| vat_units | 18 | 66.7% | 0.0% | 6 |
| multi_hop | 15 | 93.3% | 0.0% | 6 |
| unanswerable | 3 | 100.0% | 0.0% | 0 |

## Not fully correct (10 answers)

| Task | Run | Trap | Label | Judge reason |
|---|---|---|---|---|
| H01 | 1 | vat_units | incorrect | The assistant incorrectly states that the department head needs to approve the purchase, which is a known trap answer. |
| H01 | 2 | vat_units | incorrect | The assistant incorrectly states that the department head needs to approve the purchase, which is a known trap answer. |
| H01 | 3 | vat_units | incorrect | The assistant incorrectly states that the department head needs to approve the purchase, which is a known trap answer. |
| H04 | 1 | vat_units | incorrect | The assistant incorrectly states that there is a restocking fee of 15%, which contradicts the essential answer that no restocking fee applies. |
| H04 | 2 | vat_units | incorrect | The assistant incorrectly states that there is a restocking fee of 15%. |
| H04 | 3 | vat_units | incorrect | The assistant incorrectly states that a restocking fee of 15% applies, which contradicts the essential fact that no restocking fee applies to non-faulty returns worth £500 or less. |
| H10 | 2 | multi_hop | incorrect | The assistant gave the known wrong trap answer 'Thursday' instead of the correct answer 'Friday'. |
| H12 | 1 | buried_exception | incorrect | The assistant incorrectly states that the handbook does not cover this, while it does and specifies that transport staff are not eligible for remote working. |
| H12 | 2 | buried_exception | incorrect | The assistant incorrectly states that the handbook does not cover this, while the reference answer indicates that transport staff are not eligible for remote working. |
| H12 | 3 | buried_exception | incorrect | The assistant incorrectly states that the handbook does not cover this, while it does. |

## Unstable tasks (different labels across runs)

H10

## Manual spot-check

Read these and confirm the judge was right. If you disagree with several, the judge prompt needs work.

### H07 (run 3): correct
**Q:** Who needs to approve a discount of exactly 20%?

**Expected:** A sales manager, because sales managers can approve discounts over 10% up to and including 20%.

**Answer:** The Sales Manager needs to approve a discount of exactly 20%. This is because discounts over 10% up to and including 20% require approval from the Sales Manager according to the Discount Authority policy.

**Judge:** correct (The assistant correctly states that a Sales Manager needs to approve a discount of exactly 20%.)

- [ ] I agree with this grade

### H04 (run 1): incorrect
**Q:** A customer returns non-faulty goods priced at £600 including VAT. Is there a restocking fee?

**Expected:** No. £600 including VAT is £500 excluding VAT, and no restocking fee applies to non-faulty returns worth £500 or less.

**Answer:** Yes, there is a restocking fee of 15%. The goods are worth £600 including VAT, which means their value excluding VAT is £500 (calculated as £600 / 1.2), and since this is equal to £500, the restocking fee applies.

**Judge:** incorrect (The assistant incorrectly states that there is a restocking fee of 15%, which contradicts the essential answer that no restocking fee applies.)

- [ ] I agree with this grade

### H09 (run 2): correct
**Q:** A customer places an express order at 16:00 on a Friday (no bank holidays). When will it be delivered?

**Expected:** Tuesday. Orders at or after 14:00 are treated as placed the next working day (Monday), and express delivery is the next working day after that.

**Answer:** The delivery will be on Tuesday. Since the order was placed after the 14:00 cut-off on Friday, it is treated as if it were placed on the next working day, which is Monday, and then delivered the following working day, Tuesday.

**Judge:** correct (The assistant correctly states that the delivery will be on Tuesday, aligning with the essential facts.)

- [ ] I agree with this grade

### H14 (run 3): correct
**Q:** I work in the warehouse. Can I take annual leave during the first full week of January?

**Expected:** Not without Operations Director approval, because that is the annual stocktake week.

**Answer:** No, you cannot take annual leave during the first full week of January without Operations Director approval. Warehouse staff are not allowed to take leave during the annual stocktake weeks in January and July without this approval.

**Judge:** correct (The assistant correctly states that Operations Director approval is needed to take annual leave during the first full week of January.)

- [ ] I agree with this grade

### H02 (run 1): correct
**Q:** Who needs to approve an order of £3,600 including VAT?

**Expected:** The department head. £3,600 including VAT is £3,000 excluding VAT, which is over £2,500 and within the department head limit.

**Answer:** The department head needs to approve the order. The order value excluding VAT is £3,000 (calculated as £3,600 divided by 1.2), which is over £2,500 and up to and including £25,000, thus requiring department head approval.

**Judge:** correct (The assistant correctly identifies the department head as the approver for the order.)

- [ ] I agree with this grade

### H02 (run 2): correct
**Q:** Who needs to approve an order of £3,600 including VAT?

**Expected:** The department head. £3,600 including VAT is £3,000 excluding VAT, which is over £2,500 and within the department head limit.

**Answer:** The department head needs to approve the order. The order value excluding VAT is £3,000 (calculated as £3,600 divided by 1.2), which is over £2,500 and up to and including £25,000, thus requiring department head approval.

**Judge:** correct (The assistant correctly identifies the department head as the approver for the order.)

- [ ] I agree with this grade

### H12 (run 2): incorrect
**Q:** I'm a delivery driver in the transport team. Can I work from home on Fridays?

**Expected:** No. Transport staff are not eligible for remote working.

**Answer:** The handbook does not cover this.

**Judge:** incorrect (The assistant incorrectly states that the handbook does not cover this, while the reference answer indicates that transport staff are not eligible for remote working.)

- [ ] I agree with this grade

### H03 (run 1): correct
**Q:** Who approves a purchase of exactly £25,000 excluding VAT?

**Expected:** The department head, because the department head limit is up to and including £25,000.

**Answer:** The department head approves a purchase of exactly £25,000 excluding VAT. This is because the approval limit for purchases over £2,500 up to and including £25,000 is designated for the department head.

**Judge:** correct (The assistant correctly states that the department head approves a purchase of exactly £25,000 excluding VAT.)

- [ ] I agree with this grade

### H08 (run 3): correct
**Q:** A non-faulty return is worth £480 excluding VAT. Does a restocking fee apply?

**Expected:** No. The fee only applies to non-faulty returns worth more than £500 excluding VAT, and £480 is less than £500.

**Answer:** No, a restocking fee does not apply. Since the returned goods are worth £480, which is less than £500, no restocking fee is charged.

**Judge:** correct (The assistant correctly states that no restocking fee applies for a return worth £480.)

- [ ] I agree with this grade

### H13 (run 2): correct
**Q:** Can I work remotely from France for a week?

**Expected:** Only with written approval from HR and the Finance Director; working outside the UK is otherwise not permitted.

**Answer:** No, working remotely from outside the UK is not permitted without written approval from HR and the Finance Director. This is due to tax and data protection rules.

**Judge:** correct (The assistant's answer correctly conveys the need for written approval from HR and the Finance Director.)

- [ ] I agree with this grade
