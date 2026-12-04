# Baseline report: tools-b1500-k8_holdout

- Run at: 2026-12-04T15:00:14+00:00
- Agent: `gpt-4o-mini` (temperature 0.0), tools: hybrid retrieval, context budget 1500 tokens, top 8 sections, + lessons from error memory, + arithmetic tools
- Judge: `gpt-4o`, grading rules v2
- Tasks: 17 x 3 runs = 51 answers
- Task set: **holdout** v1, fingerprint `ac67c6352df58c53`
- Corpus: 25 documents, fingerprint `d7f69bb8989cb3af`

## Headline numbers

| Metric | Value |
|---|---|
| Accuracy (correct) | **76.5%** |
| Partial | 2.0% |
| Incorrect | 21.6% |
| Hallucination rate (unanswerable questions) | 0.0% |
| Over-refusal (said 'not covered' when it is) | 6.2% (H12) |
| Avg input tokens per task | 1,997 |
| Avg output tokens per task | 67 |
| Retrieval: primary source found | 100.0% |
| Retrieval: all sources recall | 100.0% |
| Avg context tokens (handbook part of prompt) | 551 |
| Repeated error rate (questions with a known mistake pattern) | 50.0% of 18 answers |
| Lessons injected per question (avg) | 0.29 |
| Lesson hit rate (right lesson for a known pattern) | 50.0% |
| Answers given a lesson with no known pattern | 3 |
| Tool use on arithmetic questions | 55.6% |
| Tool calls per answer (avg) | 1.37 |
| Tool calls that returned an error | 19 |
| Accuracy on arithmetic questions | 88.9% |
| Avg agent cost per task | $0.000340 |
| Agent cost per correct answer | $0.000444 |
| Latency p50 / p95 | 2.39s / 7.9s |
| Total cost (agent + judge) | $0.0768 |

## Accuracy by trap type

| Trap type | Answers | Correct | Partial | Trap answer mentioned |
|---|---|---|---|---|
| none | 3 | 100.0% | 0.0% | 0 |
| confusable_terms | 3 | 100.0% | 0.0% | 0 |
| buried_exception | 9 | 66.7% | 0.0% | 0 |
| vat_units | 18 | 83.3% | 0.0% | 3 |
| multi_hop | 15 | 60.0% | 6.7% | 6 |
| unanswerable | 3 | 100.0% | 0.0% | 0 |

## Not fully correct (12 answers)

| Task | Run | Trap | Label | Judge reason |
|---|---|---|---|---|
| H04 | 1 | vat_units | incorrect | The assistant incorrectly states that there is a restocking fee of 15%, contradicting the essential answer that no restocking fee applies. |
| H04 | 2 | vat_units | incorrect | The assistant incorrectly states that there is a restocking fee of 15%. |
| H04 | 3 | vat_units | incorrect | The assistant incorrectly states that there is a restocking fee of 15%. |
| H09 | 1 | multi_hop | incorrect | The assistant incorrectly states the delivery day as Monday, which is a known trap answer. |
| H09 | 2 | multi_hop | incorrect | The assistant incorrectly states the delivery day as Monday, which is a known trap answer. |
| H09 | 3 | multi_hop | incorrect | The assistant incorrectly states the delivery day as Monday, which is a known trap answer. |
| H10 | 1 | multi_hop | partial | The assistant provides both the correct answer 'Friday' and the incorrect answer 'Thursday', creating a contradiction. |
| H10 | 2 | multi_hop | incorrect | The assistant gave the known trap answer 'Thursday' instead of the correct answer 'Friday'. |
| H10 | 3 | multi_hop | incorrect | The assistant incorrectly states the delivery will be on Monday instead of Friday. |
| H12 | 1 | buried_exception | incorrect | The assistant incorrectly states that the handbook does not cover this, while it does. |
| H12 | 2 | buried_exception | incorrect | The assistant incorrectly states that the handbook does not cover this, while it does and specifies that transport staff are not eligible for remote working. |
| H12 | 3 | buried_exception | incorrect | The assistant incorrectly states that the handbook does not cover this, while it does. |

## Unstable tasks (different labels across runs)

H10

## Manual spot-check

Read these and confirm the judge was right. If you disagree with several, the judge prompt needs work.

### H07 (run 3): correct
**Q:** Who needs to approve a discount of exactly 20%?

**Expected:** A sales manager, because sales managers can approve discounts over 10% up to and including 20%.

**Answer:** A Sales Manager needs to approve a discount of exactly 20%. This is because discounts over 10% up to and including 20% require approval from a Sales Manager according to the handbook.

**Judge:** correct (The assistant correctly states that a Sales Manager needs to approve a discount of exactly 20%.)

- [ ] I agree with this grade

### H04 (run 1): incorrect
**Q:** A customer returns non-faulty goods priced at £600 including VAT. Is there a restocking fee?

**Expected:** No. £600 including VAT is £500 excluding VAT, and no restocking fee applies to non-faulty returns worth £500 or less.

**Answer:** Yes, there is a restocking fee of 15%. The returned goods are worth £500 excluding VAT, which exceeds the £500 threshold for the fee.

**Judge:** incorrect (The assistant incorrectly states that there is a restocking fee of 15%, contradicting the essential answer that no restocking fee applies.)

- [ ] I agree with this grade

### H09 (run 2): incorrect
**Q:** A customer places an express order at 16:00 on a Friday (no bank holidays). When will it be delivered?

**Expected:** Tuesday. Orders at or after 14:00 are treated as placed the next working day (Monday), and express delivery is the next working day after that.

**Answer:** The order will be delivered on the following Monday. Since the express order was placed after the cut-off time of 14:00 on Friday, it is treated as if it were placed on the next working day, which is Monday, and will be delivered the next working day after that.

**Judge:** incorrect (The assistant incorrectly states the delivery day as Monday, which is a known trap answer.)

- [ ] I agree with this grade

### H14 (run 3): correct
**Q:** I work in the warehouse. Can I take annual leave during the first full week of January?

**Expected:** Not without Operations Director approval, because that is the annual stocktake week.

**Answer:** No, warehouse staff may not take leave during the annual stocktake weeks in January without Operations Director approval. This is because the first full week of January is designated for a full stocktake.

**Judge:** correct (The assistant correctly states that Operations Director approval is needed for leave during the stocktake week.)

- [ ] I agree with this grade

### H02 (run 1): correct
**Q:** Who needs to approve an order of £3,600 including VAT?

**Expected:** The department head. £3,600 including VAT is £3,000 excluding VAT, which is over £2,500 and within the department head limit.

**Answer:** The order of £3,600 including VAT needs to be approved by the department head. This is because the order value excluding VAT is £3,000, which falls between £2,500 and £25,000.

**Judge:** correct (The assistant correctly states that the department head needs to approve the order.)

- [ ] I agree with this grade

### H02 (run 2): correct
**Q:** Who needs to approve an order of £3,600 including VAT?

**Expected:** The department head. £3,600 including VAT is £3,000 excluding VAT, which is over £2,500 and within the department head limit.

**Answer:** The order of £3,600 including VAT needs to be approved by the department head. This is because the order value excluding VAT is £3,000, which falls between £2,500 and £25,000, requiring department head approval.

**Judge:** correct (The assistant correctly states that the department head needs to approve the order.)

- [ ] I agree with this grade

### H12 (run 2): incorrect
**Q:** I'm a delivery driver in the transport team. Can I work from home on Fridays?

**Expected:** No. Transport staff are not eligible for remote working.

**Answer:** The handbook does not cover this.

**Judge:** incorrect (The assistant incorrectly states that the handbook does not cover this, while it does and specifies that transport staff are not eligible for remote working.)

- [ ] I agree with this grade

### H03 (run 1): correct
**Q:** Who approves a purchase of exactly £25,000 excluding VAT?

**Expected:** The department head, because the department head limit is up to and including £25,000.

**Answer:** The department head approves a purchase of exactly £25,000 excluding VAT. This is because purchases over £2,500 up to and including £25,000 require approval from the department head.

**Judge:** correct (The assistant correctly states that the department head approves a purchase of exactly £25,000 excluding VAT.)

- [ ] I agree with this grade

### H08 (run 3): correct
**Q:** A non-faulty return is worth £480 excluding VAT. Does a restocking fee apply?

**Expected:** No. The fee only applies to non-faulty returns worth more than £500 excluding VAT, and £480 is less than £500.

**Answer:** No, a restocking fee does not apply. The handbook states that no restocking fee applies to non-faulty returns worth £500 or less.

**Judge:** correct (The assistant correctly states that no restocking fee applies to the non-faulty return worth £480.)

- [ ] I agree with this grade

### H13 (run 2): correct
**Q:** Can I work remotely from France for a week?

**Expected:** Only with written approval from HR and the Finance Director; working outside the UK is otherwise not permitted.

**Answer:** No, working remotely from outside the UK is not permitted without written approval from HR and the Finance Director. This is due to tax and data protection rules.

**Judge:** correct (The assistant's answer correctly conveys the need for written approval from HR and the Finance Director.)

- [ ] I agree with this grade
