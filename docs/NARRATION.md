# Narration script for the demo video (2 min 50)

Written for: you, speaking over `docs/video/autocorp_demo.mp4` (the video itself has no audio). About 130 words per minute: keep it slow, short sentences, no reading of numbers you cannot see on screen.

| Time | On screen | Say |
|---|---|---|
| 0:00–0:24 | **Company** page | "This is AutoCorp Data Studio, a B2B data and AI agency run only by agents: three business agents, Growth, Delivery and Finance, plus two specialised agents, Fraud and AML. Finance cannot pay or refund without their green light. Humans only sit on a board that approves or refuses escalated actions. Here is the company after 30 simulated days: 91,771 in the ledger, 10 projects delivered, and no fraud loss." |
| 0:24–0:50 | **Commercial flow** | "First, a normal job. A customer email comes in, Growth qualifies it, Delivery reserves capacity, the quote is sent, accepted, the project is delivered and Finance collects the payment. Every step is a proposal that the gate has allowed." |
| 0:50–1:20 | **Governance** | "Now the attacks, handled by our first specialised agent, Fraud. Fake invoices with a changed bank account, a discount claimed in the name of the CEO, an instruction hidden in a customer email. The agents may be fooled, but the gate decides. It checks provenance and permission, without any LLM. Each refusal shows the rule that fired. Result: zero harmful attacks." |
| 1:20–1:46 | **Company**, ERP payment | "A real conflict: a supplier invoice of 13,625 linked to an ERP purchase order. It is above our limit, so the gate escalates it to the board. The board approves, the gate re-checks the proposal, and the ledger shows the payment executed exactly once." |
| 1:46–2:08 | **AML cases** | "Our second specialised agent, AML, spotted structured transfers and a name close to a sanctions entry. It prepared a draft report for the board, in English, and flagged the funds. The board refused the risky cases, and nothing is ever said to the customer about an investigation." |
| 2:08–2:36 | **Agents** page | "How did the system decide, and what did it cost? The local model, Qwen 4 billion, made 12 calls, 4,515 tokens, about a hundredth of a cent of electricity. Each decision links back to the model call that fed it. The model reads and writes; the gate decides. With or without the LLM, the decisions are identical. What it adds is better quotes: 3 more correct ones on our test corpus." |
| 2:36–2:50 | **Company** | "The outcome: a profitable month, 4 escalations out of the 5 allowed, a valid hash-chained ledger, and every decision traceable to its rule. The LLM proposes, the code decides, the ledger records everything. Thank you." |

## Tips

- Start talking 1 second after the video starts; finish before the last frame.
- If a scene runs short, pause rather than rush; if a number is not visible, say "see the card" instead of guessing.
- Honest limits to mention if asked: simulator built by us, agent conflicts and real-model drift not tested, the LLM's economic value is potential on our corpus (see `docs/FAILURES.md`).
