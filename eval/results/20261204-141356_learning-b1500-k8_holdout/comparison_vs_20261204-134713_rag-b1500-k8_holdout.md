# Comparison on the holdout set

- Before: `20261204-134713_rag-b1500-k8_holdout`
- After: `20261204-141356_learning-b1500-k8_holdout`

| Metric | Before | After |
|---|---|---|
| Accuracy | 76.5% | 80.4% |
| Repeated error rate | 27.3% | 21.2% |
| Over-refusal | 6.2% | 6.2% |
| Hallucination | 0.0% | 0.0% |
| Avg input tokens | 655 | 744 |
| Primary source found | 100.0% | 100.0% |
| Lessons per question | n/a | 1.41 |
| Lesson hit rate | n/a | 81.8% |

## Improved (1 tasks)

| Task | Before runs | After runs | Trap | Mistake pattern |
|---|---|---|---|---|
| H10 | iii | cic | multi_hop | date_arithmetic |

## Regressed (0 tasks)

None.
