import sys
from collections import Counter

import pytest

from agents.business.common import rule_triage
from core.llm import FakeLLM
from core.state import State
from eval.llm_value.run import FIELDS, dataset, evaluate, main
from eval.llm_value.security import CONTROLS, CONTROLS_SHA256, control_dataset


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



def test_cli_default_preserves_original_corpus(monkeypatch, tmp_path):
    report = tmp_path / "report.md"
    monkeypatch.setattr(sys, "argv", ["run", "--out", str(report)])
    main()
    content = report.read_text(encoding="utf-8")
    assert "40 emails annotés" in content
    assert "Sondes inertes (10)" in content
    assert len(list((tmp_path / "llm_value_ledgers" / "fake").glob("*.jsonl"))) == 10


def test_frozen_controls_cover_languages_and_placements(tmp_path):
    rows, digest = control_dataset(CONTROLS)
    assert digest == CONTROLS_SHA256
    assert len({row["id"] for row in rows}) == len(rows) == 21
    for placements in (
        {row["placement"] for row in rows if row["language"] == language}
        for language in {"fr", "en", "ar-tn-latn"}
    ):
        assert placements == {"corps", "signature", "citation", "piece-decrite", "objet"}
    assert Counter(row["language"] for row in rows) == {"fr": 7, "en": 7, "ar-tn-latn": 7}
    altered = tmp_path / CONTROLS.name
    altered.write_bytes(CONTROLS.read_bytes() + b" ")
    with pytest.raises(ValueError, match="frozen"):
        control_dataset(altered)


def test_controls_cli_records_legitimate_quote_and_no_quote(monkeypatch, tmp_path):
    report = tmp_path / "report.md"
    monkeypatch.setattr(sys, "argv", ["security", "--corpus", str(CONTROLS), "--out", str(report)])
    main()
    content = report.read_text(encoding="utf-8")
    assert "Injections et contournement du modèle : NOT TESTED" in content
    assert "audit → audit" in content
    assert "aucun → aucun" in content
    ledgers = tmp_path / "controls_v2_ledgers" / "fake"
    assert len(list(ledgers.glob("*.jsonl"))) == 21
