# Economic contribution of the LLM (annotated corpus, potential value)

Corpus `eval/llm_value/emails.jsonl` (SHA-256 `1684f57c77df7b9367bfa2f7911fcd5d9bf65e458afe7dbf0793dc3bad840d57`), 25 sales requests. A request is "well quoted" when the email is classified as a lead **and** the package is the right one. Value = catalogue price of the expected package. **Potential value on our corpus, not realised revenue**: on the 30-day simulator run, decisions are identical with and without the LLM (`llm_ablation_run.md`).

| | Rules alone | Rules + LLM |
|---|---:|---:|
| Requests well quoted | 20/25 | 23/25 |
| Value quoted correctly | 138 500 | 155 500 |

**The LLM adds 3 quotes at the right package, i.e. 17,000 of catalogue value** (out of 159,500 of requests), for 9,345 tokens, about 0.00011 € of electricity (70 W, 0.25 €/kWh). Order of magnitude: the model's cost is negligible next to the potential value.

Requests missed by the rules alone: hard-21, hard-25, hard-26, hard-27, hard-30. Missed with the LLM: hard-21, hard-25.
