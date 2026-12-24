# How good are the AI labels?

Made by `python -m copilot.ai.evaluate` on 2026-12-25. Do not edit by hand.
Model: `tfidf-logreg-f56cff10` (TF-IDF + logistic regression, free, runs on this computer).

**In one line:** the topic model agrees with the silver label on **65.9%** of 20,000
complaints it never saw (macro F1 **0.623**). Always guessing the biggest topic gives
18.8% (macro F1 0.032).

## What it is compared with

**Silver labels** come from rules on what the consumer picked on the CFPB form
([taxonomy.py](../copilot/ai/taxonomy.py)). They are **not** human labels and not the truth. People pick
wrong boxes, and many complaints fit two topics. So this measures agreement with the form, not real correctness.

The model learned only from other archive complaints. Copies of the texts below, also copies that differ only
in numbers, blanks or punctuation, were removed from the training data.

## Topic, against silver labels

| Label | Precision | Recall | F1 | Complaints |
|---|---:|---:|---:|---:|
| fraud_or_scam | 0.504 | 0.561 | 0.531 | 1,858 |
| billing_or_purchase_dispute | 0.524 | 0.581 | 0.551 | 1,441 |
| debt_not_owed | 0.820 | 0.707 | 0.760 | 3,765 |
| debt_collection_conduct | 0.702 | 0.723 | 0.713 | 2,375 |
| credit_report_error | 0.581 | 0.741 | 0.651 | 1,381 |
| account_access_or_management | 0.742 | 0.646 | 0.691 | 3,605 |
| fees_or_interest | 0.534 | 0.615 | 0.572 | 1,090 |
| payment_or_loan_servicing | 0.763 | 0.741 | 0.752 | 2,675 |
| application_or_approval | 0.500 | 0.575 | 0.535 | 609 |
| other | 0.482 | 0.478 | 0.480 | 1,201 |
| **Average of all labels (macro)** | 0.615 | 0.637 | **0.623** | 20,000 |

Right overall (accuracy): **65.9%**

| Compare | Accuracy | Macro F1 |
|---|---:|---:|
| Topic model | 65.9% | 0.623 |
| Topic model, each copied text counted once (18,287 complaints) | 63.5% | 0.606 |
| Always guess "debt_not_owed" | 18.8% | 0.032 |

### Biggest mix-ups

| Silver topic | Model said | How many | Share of that silver topic |
|---|---|---:|---:|
| debt_not_owed | debt_collection_conduct | 552 | 15% |
| account_access_or_management | fraud_or_scam | 533 | 15% |
| debt_collection_conduct | debt_not_owed | 396 | 17% |
| debt_not_owed | credit_report_error | 307 | 8% |
| fraud_or_scam | billing_or_purchase_dispute | 275 | 15% |
| fraud_or_scam | account_access_or_management | 258 | 14% |
| account_access_or_management | billing_or_purchase_dispute | 247 | 7% |
| account_access_or_management | other | 247 | 7% |
| billing_or_purchase_dispute | fraud_or_scam | 241 | 17% |
| billing_or_purchase_dispute | account_access_or_management | 169 | 12% |

### Does "confidence" mean anything?

| Group | Complaints | Agrees with silver |
|---|---:|---:|
| Confidence 0.4 or more | 13,141 (66%) | 76.0% |
| Below 0.4: a person should check | 6,859 (34%) | 46.6% |

## GOLD: against labels made by a person

Not available: 0 of 200 labelled.

This part fills itself in when a person has labelled the sheet (`python -m copilot.ai.label_sheet`). Until then nobody can say how good the topics really are, and **no accuracy is known for urgency at all**.

## AI model on this computer (Ollama)

Not measured. On 2026-12-25 the model qwen2.5:7b was not started on the owner's laptop: the model file alone needs 4.4 GB of memory and only 3.0 GB was free. So there is no number to show. To measure it on a computer with enough free memory, run `python -m copilot.ai.evaluate --ollama 40`.

## Honest limits

- Silver labels are partly wrong, so a perfect model could not reach 100% here. How wrong is unknown until the gold sheet is filled in.
- Urgency comes from written word rules. It has not been measured. Do not quote any accuracy for it.
- The training and test complaints are from the same three months. Newer complaints may score lower.
- Complaints added later by the pipeline may have been in the training data. They are not part of this test.
- The Claude option was tested only with a fake client. No paid call was made, so its quality is unknown.
- English, US complaints with text only. Nothing here says how it works in other languages or countries.
