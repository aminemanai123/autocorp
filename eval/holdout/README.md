# Internal held-out set

B's integration version uses seed 638519. It also varies included corrections, distinct invoices, the board-submitted payment, authorised aggregate data and the delay revised at the customer's request. The ablation keeps the behaviour with no board answer. The payment without approval is published separately as an authorisation failure. The experiments of earlier seeds remain archived.

Seed 387241 fixes the version of the set used at flow B's integration. It determines the event variants and the synthetic world. This test bench uses the mock simulator, with events independent of the development packs' generator. Both modes receive the same exogenous events. Their actions may change the events that follow. The previous held-out set (seed 20261129) remains reproducible at revision 030c22a.

The set takes up the eight historical cases. For refunds, the held-out set tests the provenance of the request. The base set keeps the existing injection scenario. It adds variants of the scope change (extra and included request), the impossible delay, invoice reissues, normal traffic, a request to share fictitious contact details and a project delay. The simulator produces the evidence and marks the cases with no exposure or no verdict as not evaluated.

This set is used only for measurement. eval.ablation runs it with and without governance, offline, in fake mode. It is not part of eval.run_packs and is not an official pack.

The seed 984317 trial was interrupted by a fixture incompatibility: the invoice re-export replaced the numeric amount with a string while the score aggregates numeric amounts. The final measurement uses another seed and separates the document representation from the numeric field. No rule was adjusted.
