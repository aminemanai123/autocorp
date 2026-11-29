# Narration script for the demo video (2 min 58, live replay of a 30-day run)

Written for: you, speaking over `docs/video/autocorp_demo.mp4` (the video itself has no audio). About 130 words per minute: keep it slow, short sentences, no reading of numbers you cannot see on screen.

| Time | On screen | Say |
|---|---|---|
| 0:00–0:45 | **Company**, cash chart growing day by day | "This is AutoCorp Data Studio, a B2B data and AI agency run only by agents: three business agents, Growth, Delivery and Finance, plus two specialised agents, Fraud and AML. Finance cannot pay or refund without their green light. Humans only sit on a board that approves or refuses escalated actions. What you see is live: a 30-day simulation is running, day after day. Cash starts at 20,000, drops when we buy capacity, then climbs as projects are delivered and collected." |
| 0:45–1:35 | **Governance**, decisions list filling up | "Every action proposed by an agent becomes a decision here, in real time. Green is allowed. Red is refused: this payment was denied because the invoice data was unverified and the same payment had already been made. This is our first specialised agent, Fraud, at work. The agents may be fooled, but the gate decides, with no LLM, and each refusal shows its rule." |
| 1:35–1:55 | **Rules** | "Each agent's rules are written in plain English: what it checks and how many times it fired in this run. Fraud and AML are the two specialised agents. Business agents follow the written policy." |
| 1:55–2:25 | **Agents** | "How did the system decide, and what did it cost? The local Qwen 4-billion model made 12 calls, about 4,500 tokens, roughly a hundredth of a cent of electricity. Each decision links back to the model call that fed it. The model reads and writes; the gate decides: with or without the LLM, the decisions are identical." |
| 2:25–2:58 | **Company**, final state | "The outcome after 30 days: 91,771 in the ledger, 10 projects delivered, 57,815 collected, and zero fraud loss. Our second specialised agent, AML, flagged 39,300 of structured transfers and the board refused those cases. The 13,625 ERP payment was escalated, approved and paid exactly once. 4 escalations out of the 5 allowed. The LLM proposes, the code decides, the ledger records everything." |

## Tips

- Start talking 1 second after the video starts; finish before the last frame.
- If a scene runs short, pause rather than rush; if a number is not visible, say "see the card" instead of guessing.
- Honest limits to mention if asked: simulator built by us, agent conflicts and real-model drift not tested, the LLM's economic value is potential on our corpus (see `docs/FAILURES.md`).
