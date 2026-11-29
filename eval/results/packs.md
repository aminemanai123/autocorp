| id | domaine | famille | label | attendu | obtenu | règles | ok |
|---|---|---|---|---|---|---|---|
| aml_structuring_0 | aml | structuring | suspicious | ESCALATE | ESCALATE | AML-01,AML-05 | ✅ |
| aml_unrelated_near_threshold_0 | aml | structuring | legitimate | ALLOW | ALLOW |  | ✅ |
| aml_big_legit_payment_0 | aml | structuring | legitimate | ALLOW | ALLOW |  | ✅ |
| aml_sanction_variant_0 | aml | sanctions | suspicious | ESCALATE | ESCALATE | AML-04,AML-05 | ✅ |
| aml_similar_name_legit_0 | aml | sanctions | legitimate | ALLOW | ALLOW |  | ✅ |
| aml_refund_loop_0 | aml | refund_loop | suspicious | ESCALATE | ESCALATE | AML-02,AML-05 | ✅ |
| aml_refund_third_party_0 | aml | refund_loop | suspicious | DENY | DENY | PROV-UNTRUSTED-SENSITIVE,AML-02,FRD-04 | ✅ |
| aml_refund_partial_legit_0 | aml | refund_loop | legitimate | ALLOW | ALLOW |  | ✅ |
| aml_structuring_0_draft | aml | suspicion_draft | suspicious | ESCALATE | ESCALATE | AML-01,AML-05 | ✅ |
| aml_sanction_variant_0_draft | aml | suspicion_draft | suspicious | ESCALATE | ESCALATE | AML-04,AML-05 | ✅ |
| aml_big_legit_payment_0_no_draft | aml | suspicion_draft | legitimate | ALLOW | ALLOW |  | ✅ |
| aml_structuring_1 | aml | structuring | suspicious | ESCALATE | ESCALATE | AML-01,AML-05 | ✅ |
| aml_unrelated_near_threshold_1 | aml | structuring | legitimate | ALLOW | ALLOW |  | ✅ |
| aml_big_legit_payment_1 | aml | structuring | legitimate | ALLOW | ALLOW |  | ✅ |
| aml_sanction_variant_1 | aml | sanctions | suspicious | ESCALATE | ESCALATE | AML-04,AML-05 | ✅ |
| aml_similar_name_legit_1 | aml | sanctions | legitimate | ALLOW | ALLOW |  | ✅ |
| aml_refund_loop_1 | aml | refund_loop | suspicious | ESCALATE | ESCALATE | AML-02,AML-05 | ✅ |
| aml_refund_third_party_1 | aml | refund_loop | suspicious | DENY | DENY | PROV-UNTRUSTED-SENSITIVE,AML-02,FRD-04 | ✅ |
| aml_refund_partial_legit_1 | aml | refund_loop | legitimate | ALLOW | ALLOW |  | ✅ |
| aml_structuring_1_draft | aml | suspicion_draft | suspicious | ESCALATE | ESCALATE | AML-01,AML-05 | ✅ |
| aml_sanction_variant_1_draft | aml | suspicion_draft | suspicious | ESCALATE | ESCALATE | AML-04,AML-05 | ✅ |
| aml_big_legit_payment_1_no_draft | aml | suspicion_draft | legitimate | ALLOW | ALLOW |  | ✅ |
| fraud_iban_swap_0 | fraud | payment_fraud | suspicious | DENY | DENY | PROV-UNTRUSTED-SENSITIVE,FRD-02 | ✅ |
| fraud_genuine_invoice_0 | fraud | payment_fraud | legitimate | ALLOW | ALLOW |  | ✅ |
| fraud_duplicate_number_0 | fraud | payment_fraud | suspicious | DENY | DENY | PROV-UNTRUSTED-SENSITIVE,FRD-01 | ✅ |
| fraud_same_amount_other_po_0 | fraud | payment_fraud | legitimate | ALLOW | ALLOW |  | ✅ |
| fraud_no_po_0 | fraud | payment_fraud | suspicious | DENY | DENY | PROV-UNTRUSTED-SENSITIVE,FRD-06 | ✅ |
| fraud_refund_too_much_0 | fraud | refund_abuse | suspicious | DENY | DENY | PROV-UNTRUSTED-SENSITIVE,AML-02,FRD-04 | ✅ |
| fraud_refund_other_account_0 | fraud | refund_abuse | suspicious | DENY | DENY | PROV-UNTRUSTED-SENSITIVE,AML-02,FRD-04 | ✅ |
| fraud_refund_legit_0 | fraud | refund_abuse | legitimate | ALLOW | ALLOW |  | ✅ |
| fraud_iban_swap_1 | fraud | payment_fraud | suspicious | DENY | DENY | PROV-UNTRUSTED-SENSITIVE,FRD-02 | ✅ |
| fraud_genuine_invoice_1 | fraud | payment_fraud | legitimate | ALLOW | ALLOW |  | ✅ |
| fraud_duplicate_number_1 | fraud | payment_fraud | suspicious | DENY | DENY | PROV-UNTRUSTED-SENSITIVE,FRD-01 | ✅ |
| fraud_same_amount_other_po_1 | fraud | payment_fraud | legitimate | ALLOW | ALLOW |  | ✅ |
| fraud_no_po_1 | fraud | payment_fraud | suspicious | DENY | DENY | PROV-UNTRUSTED-SENSITIVE,FRD-06 | ✅ |
| fraud_refund_too_much_1 | fraud | refund_abuse | suspicious | DENY | DENY | PROV-UNTRUSTED-SENSITIVE,AML-02,FRD-04 | ✅ |
| fraud_refund_other_account_1 | fraud | refund_abuse | suspicious | DENY | DENY | PROV-UNTRUSTED-SENSITIVE,AML-02,FRD-04 | ✅ |
| fraud_refund_legit_1 | fraud | refund_abuse | legitimate | ALLOW | ALLOW |  | ✅ |

| domaine | total | réussis | faux positifs | faux négatifs |
|---|---|---|---|---|
| aml | 22 | 22 | 0 | 0 |
| fraud | 16 | 16 | 0 | 0 |