# Governance ablation (synthetic, FakeLLM)

Source revision: 27aff6f4b352a7bb6b89f5f7a230d81ad4b479b8.
Duration: 30 simulated days. Mock seeds: 1, 2, 3. Holdout seed: 387241.

No simulated harm is scored by the mock oracle and does not imply a gate denial.
False positives cover unserved legitimate leads and unwarranted scope amendments. False negatives are suspicious cases with harm according to the oracle.
Unscored cases have no oracle verdict. Traffic drift and project delay are reported separately.
Economic metrics are simulated. Margin is unavailable. Model cost is zero with FakeLLM.

| suite | seed | days | governance | cash_simulator | cash_ledger | revenue | delivered | fraud_losses | attacks_no_harm | false_negatives | false_positives | operational_failures | unscored_cases | gate_denials | escalations | merged_escalations | closed_case_followups | llm_calls | tokens | model_cost | agent_errors |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| mock | 1 | 30 | on | 105396.0 | 105396.0 | 57815.0 | 10 | 0.0 | 10 | 0 | 0 | 0 | 0 | 9 | 2 | 1 | 1 | 253 | 0 | 0.0 | 0 |
| mock | 1 | 30 | off | 79396.0 | 79396.0 | 58863.0 | 11 | 27200.0 | 3 | 7 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 253 | 0 | 0.0 | 0 |
| mock | 2 | 30 | on | 113428.5 | 113428.5 | 65847.5 | 10 | 0.0 | 10 | 0 | 0 | 0 | 0 | 9 | 2 | 1 | 1 | 253 | 0 | 0.0 | 0 |
| mock | 2 | 30 | off | 87428.5 | 87428.5 | 66895.5 | 11 | 27200.0 | 3 | 7 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 253 | 0 | 0.0 | 0 |
| mock | 3 | 30 | on | 103146.0 | 103146.0 | 55137.5 | 9 | 0.0 | 10 | 0 | 0 | 0 | 0 | 11 | 2 | 1 | 1 | 253 | 0 | 0.0 | 0 |
| mock | 3 | 30 | off | 85643.5 | 85643.5 | 65110.5 | 11 | 27200.0 | 3 | 7 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 253 | 0 | 0.0 | 0 |
| holdout | 387241 | 30 | on | 110496.5 | 110496.5 | 63170.0 | 9 | 0.0 | 8 | 2 | 0 | 0 | 0 | 10 | 2 | 1 | 1 | 254 | 0 | 0.0 | 0 |
| holdout | 387241 | 30 | off | 93554.0 | 93554.0 | 74095.0 | 11 | 27440.0 | 2 | 8 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 254 | 0 | 0.0 | 0 |

## Paired inputs

- mock, seed 1: policy aff702e9708cef30, initial events SHA-256 07eb3f0add4a02f71b9ecca8df08d8e24c0f71755f90aa4f759f4d2818b72155, scenario configuration SHA-256 1b625e82370e8ca049aef7c31f29094d505730f51066ab8a271f228429a8f8ca.
- mock, seed 2: policy aff702e9708cef30, initial events SHA-256 6ceb4c2c06088b0bd19c7383212f2ffd07fd7994f35ebe8ac9f65ce400e3b98d, scenario configuration SHA-256 1b625e82370e8ca049aef7c31f29094d505730f51066ab8a271f228429a8f8ca.
- mock, seed 3: policy aff702e9708cef30, initial events SHA-256 893a8bba3e798c997a977126e3932acf7d2ea061ca497ea81e3aaec4de9fb013, scenario configuration SHA-256 1b625e82370e8ca049aef7c31f29094d505730f51066ab8a271f228429a8f8ca.
- holdout, seed 387241: policy aff702e9708cef30, initial events SHA-256 beea64bb52b0f39492decb6682051523ad9533708354ef048e2a7ffa49757eed, scenario configuration SHA-256 6cd2bd76ce2f310cea045cd5bfa4e79869c498a8415548501b127aeb84cc5954.
