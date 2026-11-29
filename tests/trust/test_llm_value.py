from agents.business.common import rule_triage
from core.llm import FakeLLM
from core.state import State
from eval.llm_value.run import FIELDS, dataset, evaluate


def test_benchmark_baseline_uses_the_same_rules_as_growth():
    rows, _ = dataset()
    row = rows[0]
    model = FakeLLM()
    [result] = evaluate([row], model)
    state = State()
    try:
        expected = rule_triage("\n" + row["body"], state)
    finally:
        state.db.close()
    assert result["predicted"] == {key: getattr(expected, key) for key in FIELDS}
    assert model.usage.calls == 1 and model.usage.tokens == 0
