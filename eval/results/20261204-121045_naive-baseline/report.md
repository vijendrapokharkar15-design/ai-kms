# Baseline report: naive-baseline

- Run at: 2026-12-04T12:10:45+00:00
- Agent: `gpt-4o-mini` (temperature 0.0), naive: whole handbook in every prompt
- Judge: `gpt-4o`
- Tasks: 3 x 1 runs = 3 answers
- Golden set v1 fingerprint: `ed8059c3b3a57ed0`
- Corpus: 25 documents, fingerprint `d7f69bb8989cb3af`

## Headline numbers

| Metric | Value |
|---|---|
| Accuracy (correct) | **66.7%** |
| Partial | 33.3% |
| Incorrect | 0.0% |
| Hallucination rate (unanswerable questions) | n/a |
| Avg input tokens per task | 3,657 |
| Avg output tokens per task | 26 |
| Avg agent cost per task | $0.000564 |
| Agent cost per correct answer | $0.000846 |
| Latency p50 / p95 | 2.6s / 2.65s |
| Total cost (agent + judge) | $0.0041 |

## Accuracy by trap type

| Trap type | Answers | Correct | Partial | Trap answer mentioned |
|---|---|---|---|---|
| none | 3 | 66.7% | 33.3% | 0 |

## Not fully correct (1 answers)

| Task | Run | Trap | Label | Judge reason |
|---|---|---|---|---|
| T02 | 1 | none | partial | The assistant's answer is missing the information about the possibility of extending the probation period by up to 3 months. |

## Manual spot-check

Read these and confirm the judge was right. If you disagree with several, the judge prompt needs work.

### T02 (run 1): partial
**Q:** How long is the probation period for new employees?

**Expected:** 6 months, which can be extended once by up to 3 months.

**Answer:** The probation period for new employees is 6 months. This is stated in the probation policy section of the handbook.

**Judge:** partial (The assistant's answer is missing the information about the possibility of extending the probation period by up to 3 months.)

- [ ] I agree with this grade

### T01 (run 1): correct
**Q:** How many days of paid annual leave does a full-time employee get, not counting bank holidays?

**Expected:** 25 days.

**Answer:** A full-time employee receives 25 days of paid annual leave per leave year. This is specified in the Annual Leave Policy section of the handbook.

**Judge:** correct (The assistant's answer matches the correct answer and provides additional context from the handbook.)

- [ ] I agree with this grade

### T03 (run 1): correct
**Q:** What is the monthly spending limit on a company credit card?

**Expected:** £3,000 per card.

**Answer:** The monthly spending limit on a company credit card is £3,000 per card. This limit is set to manage company expenses effectively.

**Judge:** correct (The assistant's answer matches the correct answer and includes harmless additional detail.)

- [ ] I agree with this grade
