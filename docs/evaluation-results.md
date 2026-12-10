# Freight Invoice Auditor — End-to-End Evaluation Results

Generated: 2026-12-10T11:18:39.571374
Seed: 20260101

## Summary Metrics

- **Total invoices:** 100
- **Correct (ground truth):** 60
- **Erroneous (ground truth):** 40
- **Detected as erroneous (≥1 finding):** 81
- **Detected as correct (0 findings):** 19

- **True positives:** 37
- **False alarms:** 44
- **Misses:** 3
- **True negatives:** 16

- **Overall precision:** 0.4568
- **Overall recall:** 0.9250
- **False alarm rate:** 0.7333
- **Human-review rate:** 0.8100
- **Average time per invoice:** 0.0000s
- **Average cost per invoice:** $0.0000
- **Total at risk (planted):** $38912.22
- **Total at risk (detected):** $151753.22
- **Recovery rate:** 3.8999

## Per-Error-Type Precision / Recall

Error Type                      Precision     Recall  Support   TP   FP   FN
----------------------------------------------------------------------
arithmetic_error                   0.1333     1.0000        4    4   26    0
duplicate_billing                  0.1277     1.0000        6    6   41    0
expired_rate                       0.1042     1.0000        5    5   43    0
miscalculated_surcharge            0.2632     1.0000        5    5   14    0
shipment_not_found                 0.0000     0.0000        5    0    0    5
unapproved_surcharge               1.0000     1.0000        5    5    0    0
wrong_rate                         0.1667     1.0000        5    5   25    0
wrong_weight                       1.0000     1.0000        5    5    0    0

## Misses (Ground-Truth Error Not Detected)

- **INV-0025**: error_type=shipment_not_found, expected_total=3506.89, billed_total=3506.89, at_risk=0
- **INV-0029**: error_type=shipment_not_found, expected_total=3795.89, billed_total=3795.89, at_risk=0
- **INV-0034**: error_type=shipment_not_found, expected_total=3960.36, billed_total=3960.36, at_risk=0

## False Alarms (Engine Finding with No Ground-Truth Error)

- **INV-0041**: finding_types=[duplicate_billing, expired_rate]
- **INV-0043**: finding_types=[duplicate_billing, expired_rate]
- **INV-0046**: finding_types=[duplicate_billing]
- **INV-0048**: finding_types=[duplicate_billing]
- **INV-0049**: finding_types=[duplicate_billing, expired_rate]
- **INV-0052**: finding_types=[arithmetic_error, duplicate_billing, expired_rate, wrong_rate]
- **INV-0053**: finding_types=[arithmetic_error, wrong_rate]
- **INV-0054**: finding_types=[duplicate_billing, expired_rate]
- **INV-0055**: finding_types=[duplicate_billing]
- **INV-0056**: finding_types=[duplicate_billing]
- **INV-0057**: finding_types=[arithmetic_error, duplicate_billing, wrong_rate]
- **INV-0058**: finding_types=[duplicate_billing]
- **INV-0059**: finding_types=[expired_rate]
- **INV-0060**: finding_types=[expired_rate]
- **INV-0061**: finding_types=[expired_rate]
- **INV-0062**: finding_types=[duplicate_billing]
- **INV-0063**: finding_types=[duplicate_billing]
- **INV-0064**: finding_types=[arithmetic_error, duplicate_billing, wrong_rate]
- **INV-0065**: finding_types=[expired_rate]
- **INV-0067**: finding_types=[arithmetic_error, wrong_rate]
- **INV-0068**: finding_types=[expired_rate]
- **INV-0069**: finding_types=[duplicate_billing, expired_rate]
- **INV-0070**: finding_types=[duplicate_billing]
- **INV-0071**: finding_types=[duplicate_billing, expired_rate]
- **INV-0072**: finding_types=[arithmetic_error, wrong_rate]
- **INV-0073**: finding_types=[duplicate_billing, expired_rate]
- **INV-0074**: finding_types=[expired_rate]
- **INV-0076**: finding_types=[duplicate_billing, expired_rate]
- **INV-0077**: finding_types=[expired_rate]
- **INV-0078**: finding_types=[expired_rate]
- **INV-0080**: finding_types=[expired_rate]
- **INV-0081**: finding_types=[expired_rate]
- **INV-0083**: finding_types=[duplicate_billing]
- **INV-0084**: finding_types=[expired_rate]
- **INV-0086**: finding_types=[expired_rate]
- **INV-0087**: finding_types=[expired_rate]
- **INV-0088**: finding_types=[arithmetic_error, duplicate_billing, wrong_rate]
- **INV-0090**: finding_types=[expired_rate]
- **INV-0093**: finding_types=[arithmetic_error, duplicate_billing, wrong_rate]
- **INV-0094**: finding_types=[arithmetic_error, expired_rate, wrong_rate]
- **INV-0095**: finding_types=[arithmetic_error, wrong_rate]
- **INV-0096**: finding_types=[arithmetic_error, duplicate_billing, expired_rate, wrong_rate]
- **INV-0097**: finding_types=[duplicate_billing]
- **INV-0099**: finding_types=[duplicate_billing, expired_rate]

## Verdict

**NEEDS IMPROVEMENT** — review misses and false alarms above.

